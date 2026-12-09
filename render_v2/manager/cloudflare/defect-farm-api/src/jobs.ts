import {
  HttpError,
  optionalNumber,
  optionalString,
  parseStoredRecord,
  requiredInteger,
  requiredString,
  requireRecord,
  safeIdentifier,
} from "./http";
import type {
  JobRow,
  JobStatus,
  JobSummary,
  JsonRecord,
  LeaseRequest,
  WorkerCapabilities,
  WorkerGpu,
  WorkerRequest,
} from "./types";

const NOW_SQL = "strftime('%Y-%m-%dT%H:%M:%fZ','now')";
const MAX_LIST_LIMIT = 100;
const MAX_WORKER_GPUS = 32;
const MAX_GPU_MODEL_LENGTH = 200;
const MAX_GPU_VRAM_MIB = 1024 * 1024;
const VRAM_PLUS_MIN_MIB = 20 * 1024;
const WORKER_STALE_AFTER_SECONDS = 180;

function requiresVramPlus(payload: JsonRecord | null): boolean {
  if (payload?.requires_vram_plus === true) {
    return true;
  }
  const overrides = payload?.graph_variable_overrides;
  if (overrides === null || typeof overrides !== "object" || Array.isArray(overrides)) {
    return false;
  }
  return Object.entries(overrides as JsonRecord).some(([name, value]) =>
    name.toLowerCase() === "vramplus" &&
    value !== null && typeof value === "object" && !Array.isArray(value) &&
    "enabled" in value && value.enabled === true &&
    "value" in value && value.value === true
  );
}

type JobSummaryRow = Pick<
  JobRow,
  | "id"
  | "batch_id"
  | "project"
  | "job_type"
  | "shot_name"
  | "render_version"
  | "status"
  | "priority"
  | "submitted_at"
  | "submitted_by"
  | "submitted_user"
  | "updated_at"
  | "attempt_count"
  | "worker_id"
  | "lease_expires_at"
  | "claimed_at"
  | "render_started_at"
  | "render_finished_at"
  | "progress"
  | "progress_details_json"
  | "resubmitted_from_job_id"
  | "revision"
>;

interface CreatedJob {
  created: boolean;
  row: JobRow;
}

interface ClaimedJob {
  row: JobRow;
  payload: JsonRecord;
}

interface ClaimJobResult {
  claimed: ClaimedJob | null;
  stopRequested: boolean;
}

interface NormalizedJob {
  payload: JsonRecord;
  payloadJson: string;
  id: string;
  batchId: string | null;
  project: string;
  jobType: string;
  shotName: string;
  renderVersion: number | null;
  priority: number;
  submittedAt: string;
  submittedBy: string | null;
  submittedUser: string | null;
  resubmittedFromJobId: string | null;
}

function parseLeaseSeconds(env: Env): number {
  const parsed = Number(env.LEASE_SECONDS);
  if (!Number.isInteger(parsed) || parsed < 60 || parsed > 3600) {
    throw new Error("LEASE_SECONDS must be an integer between 60 and 3600");
  }
  return parsed;
}

function normalizeJobPayload(input: JsonRecord): NormalizedJob {
  if (input.schema_version !== 1) {
    throw new HttpError(
      400,
      "unsupported_schema",
      "schema_version must currently be 1.",
    );
  }
  const id = safeIdentifier(requiredString(input, "job_id", 220), "job_id");
  const project = safeIdentifier(requiredString(input, "project", 100), "project");
  const jobType = requiredString(input, "job_type", 100);
  const shotName = requiredString(input, "shot_name", 220);
  const priority = requiredInteger(input, "priority", -1_000_000, 1_000_000);
  const submittedAt = requiredString(input, "submitted_utc", 50);
  if (!Number.isFinite(Date.parse(submittedAt))) {
    throw new HttpError(
      400,
      "invalid_field",
      "submitted_utc must be an ISO-8601 timestamp.",
    );
  }

  const rawRenderVersion = input.render_version;
  let renderVersion: number | null = null;
  if (rawRenderVersion !== undefined && rawRenderVersion !== null) {
    if (!Number.isInteger(rawRenderVersion) || (rawRenderVersion as number) < 0) {
      throw new HttpError(
        400,
        "invalid_field",
        "render_version must be a non-negative integer.",
      );
    }
    renderVersion = rawRenderVersion as number;
  }

  if (input.requires_vram_plus !== undefined && typeof input.requires_vram_plus !== "boolean") {
    throw new HttpError(400, "invalid_field", "requires_vram_plus must be a Boolean.");
  }
  const payload: JsonRecord = { ...input };
  if (requiresVramPlus(payload)) {
    payload.requires_vram_plus = true;
  }
  payload.status = "queued";
  payload.attempt = 0;
  payload.worker = null;
  payload.claimed_utc = null;
  payload.render_started_utc = null;
  payload.render_finished_utc = null;
  payload.result = null;
  payload.last_failure = null;
  payload.blacklisted_workers = [];
  if (payload.overwrite_existing_mp4 === undefined) {
    payload.overwrite_existing_mp4 = true;
  }
  if (payload.overwrite_existing_exr === undefined) {
    payload.overwrite_existing_exr = true;
  }

  return {
    payload,
    payloadJson: JSON.stringify(payload),
    id,
    batchId: optionalString(payload, "batch_id", 220),
    project,
    jobType,
    shotName,
    renderVersion,
    priority,
    submittedAt,
    submittedBy: optionalString(payload, "submitted_by", 220),
    submittedUser: optionalString(payload, "submitted_user", 220),
    resubmittedFromJobId: optionalString(
      payload,
      "resubmitted_from_job_id",
      220,
    ),
  };
}

function checkReplayVramPlus(required: boolean, row: JobRow): void {
  if (required !== requiresVramPlus(parseStoredRecord(row.payload_json))) {
    throw new HttpError(
      409,
      "vram_plus_replay_conflict",
      `Job ${row.id} already exists with a different VRAM+ requirement.`,
      { conflicting_job_id: row.id },
    );
  }
}

async function insertNormalizedJob(env: Env, job: NormalizedJob): Promise<CreatedJob> {
  function replay(row: JobRow): CreatedJob {
    checkReplayVramPlus(job.payload.requires_vram_plus === true, row);
    return { created: false, row };
  }

  const existingId = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?1")
    .bind(job.id)
    .first<JobRow>();
  if (existingId) {
    return replay(existingId);
  }

  const fingerprint =
    typeof job.payload.submission_fingerprint === "string"
      ? job.payload.submission_fingerprint.trim()
      : "";
  if (fingerprint) {
    const duplicate = await env.DB.prepare(
      `SELECT * FROM jobs
       WHERE status IN ('queued', 'rendering')
         AND json_extract(payload_json, '$.submission_fingerprint') = ?1
       ORDER BY submitted_at, id
       LIMIT 1`,
    )
      .bind(fingerprint)
      .first<JobRow>();
    if (duplicate) {
      // A retry may generate a new job_id after Unreal restarted. Treat the
      // identical active render payload as an idempotent replay so the editor
      // can safely remove its already-submitted MRQ row.
      return replay(duplicate);
    }
  }

  const relativeOutput =
    typeof job.payload.output_relative_directory === "string"
      ? job.payload.output_relative_directory.trim()
      : "";
  const outputFormat =
    typeof job.payload.output_file_name_format === "string"
      ? job.payload.output_file_name_format.trim()
      : "";
  const publisherSchemaVersion = Number(job.payload.publisher_schema_version ?? 0);
  const outputConflictEnabled =
    publisherSchemaVersion >= 4 && Boolean(relativeOutput || outputFormat);
  if (outputConflictEnabled) {
    const outputConflict = await env.DB.prepare(
      `SELECT id FROM jobs
       WHERE status IN ('queued', 'rendering')
         AND project = ?1 COLLATE NOCASE
         AND COALESCE(
           json_extract(payload_json, '$.output_relative_directory'), ''
         ) = ?2 COLLATE NOCASE
         AND COALESCE(
           json_extract(payload_json, '$.output_file_name_format'), ''
         ) = ?3 COLLATE NOCASE
       ORDER BY submitted_at, id
       LIMIT 1`,
    )
      .bind(job.project, relativeOutput, outputFormat)
      .first<{ id: string }>();
    if (outputConflict) {
      throw new HttpError(
        409,
        "active_output_conflict",
        `Active job ${outputConflict.id} already owns this render output target.`,
        { conflicting_job_id: outputConflict.id },
      );
    }
  }

  const insert = await env.DB.prepare(
    `INSERT INTO jobs (
       id, batch_id, project, job_type, shot_name, render_version,
       status, priority, submitted_at, submitted_by, submitted_user,
       updated_at, payload_json, resubmitted_from_job_id
     ) SELECT
       ?1, ?2, ?3, ?4, ?5, ?6,
       'queued', ?7, ?8, ?9, ?10,
       ${NOW_SQL}, ?11, ?12
     WHERE (
       ?13 = '' OR NOT EXISTS (
         SELECT 1 FROM jobs AS duplicate
         WHERE duplicate.status IN ('queued', 'rendering')
           AND json_extract(
             duplicate.payload_json, '$.submission_fingerprint'
           ) = ?13
       )
     )
       AND (
         ?14 = 0 OR NOT EXISTS (
           SELECT 1 FROM jobs AS output_owner
           WHERE output_owner.status IN ('queued', 'rendering')
             AND output_owner.project = ?3 COLLATE NOCASE
             AND COALESCE(
               json_extract(
                 output_owner.payload_json, '$.output_relative_directory'
               ), ''
             ) = ?15 COLLATE NOCASE
             AND COALESCE(
               json_extract(
                 output_owner.payload_json, '$.output_file_name_format'
               ), ''
             ) = ?16 COLLATE NOCASE
         )
       )
     ON CONFLICT(id) DO NOTHING`,
  )
    .bind(
      job.id,
      job.batchId,
      job.project,
      job.jobType,
      job.shotName,
      job.renderVersion,
      job.priority,
      job.submittedAt,
      job.submittedBy,
      job.submittedUser,
      job.payloadJson,
      job.resubmittedFromJobId,
      fingerprint,
      outputConflictEnabled ? 1 : 0,
      relativeOutput,
      outputFormat,
    )
    .run();

  const row = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?1")
    .bind(job.id)
    .first<JobRow>();
  if (!row) {
    if (fingerprint) {
      const duplicate = await env.DB.prepare(
        `SELECT * FROM jobs
         WHERE status IN ('queued', 'rendering')
           AND json_extract(payload_json, '$.submission_fingerprint') = ?1
         ORDER BY submitted_at, id
         LIMIT 1`,
      )
        .bind(fingerprint)
        .first<JobRow>();
      if (duplicate) {
        return replay(duplicate);
      }
    }
    if (outputConflictEnabled) {
      const outputConflict = await env.DB.prepare(
        `SELECT id FROM jobs
         WHERE status IN ('queued', 'rendering')
           AND project = ?1 COLLATE NOCASE
           AND COALESCE(
             json_extract(payload_json, '$.output_relative_directory'), ''
           ) = ?2 COLLATE NOCASE
           AND COALESCE(
             json_extract(payload_json, '$.output_file_name_format'), ''
           ) = ?3 COLLATE NOCASE
         ORDER BY submitted_at, id
         LIMIT 1`,
      )
        .bind(job.project, relativeOutput, outputFormat)
        .first<{ id: string }>();
      if (outputConflict) {
        throw new HttpError(
          409,
          "active_output_conflict",
          `Active job ${outputConflict.id} already owns this render output target.`,
          { conflicting_job_id: outputConflict.id },
        );
      }
    }
    throw new Error(`Job ${job.id} was not readable after submission`);
  }

  if (insert.meta.changes === 0) {
    return replay(row);
  }
  await env.DB.prepare(
    `INSERT INTO job_events (
       job_id, event_type, created_at, details_json
     ) VALUES (?1, 'submitted', ${NOW_SQL}, ?2)`,
  )
    .bind(job.id, JSON.stringify({ submitted_by: job.submittedBy }))
    .run();
  return { created: true, row };
}

export async function submitJob(
  env: Env,
  payload: JsonRecord,
): Promise<CreatedJob> {
  return insertNormalizedJob(env, normalizeJobPayload(payload));
}

async function blacklistForJob(env: Env, jobId: string): Promise<string[]> {
  const rows = await env.DB.prepare(
    "SELECT worker_id FROM job_blacklist WHERE job_id = ?1 ORDER BY created_at, worker_id",
  )
    .bind(jobId)
    .all<{ worker_id: string }>();
  return rows.results.map((row) => row.worker_id);
}

function runtimePayload(
  row: JobRow,
  blacklistedWorkers: string[],
): JsonRecord {
  const storedPayload = parseStoredRecord(row.payload_json);
  if (!storedPayload) {
    throw new Error(`Job ${row.id} has no stored payload`);
  }
  if (requiresVramPlus(storedPayload)) {
    storedPayload.requires_vram_plus = true;
  }
  return {
    ...storedPayload,
    job_id: row.id,
    batch_id: row.batch_id,
    project: row.project,
    job_type: row.job_type,
    shot_name: row.shot_name,
    render_version: row.render_version,
    status: row.status,
    priority: row.priority,
    submitted_utc: row.submitted_at,
    submitted_by: row.submitted_by,
    submitted_user: row.submitted_user,
    attempt: row.attempt_count,
    worker: row.worker_id,
    claimed_utc: row.claimed_at,
    render_started_utc: row.render_started_at,
    render_finished_utc: row.render_finished_at,
    result: parseStoredRecord(row.result_json),
    last_failure: parseStoredRecord(row.last_failure_json),
    blacklisted_workers: blacklistedWorkers,
    resubmitted_from_job_id: row.resubmitted_from_job_id,
    progress: row.progress,
    progress_details: parseStoredRecord(row.progress_details_json),
    revision: row.revision,
  };
}

function summaryFromRow(row: JobSummaryRow, blacklist: string[]): JobSummary {
  return {
    job_id: row.id,
    batch_id: row.batch_id,
    project: row.project,
    job_type: row.job_type,
    shot_name: row.shot_name,
    render_version: row.render_version,
    status: row.status,
    priority: row.priority,
    submitted_utc: row.submitted_at,
    submitted_by: row.submitted_by,
    submitted_user: row.submitted_user,
    updated_utc: row.updated_at,
    attempt: row.attempt_count,
    worker: row.worker_id,
    lease_expires_at: row.lease_expires_at,
    claimed_utc: row.claimed_at,
    render_started_utc: row.render_started_at,
    render_finished_utc: row.render_finished_at,
    progress: row.progress,
    progress_details: parseStoredRecord(row.progress_details_json),
    blacklisted_workers: blacklist,
    resubmitted_from_job_id: row.resubmitted_from_job_id,
    revision: row.revision,
  };
}

async function upsertWorker(
  env: Env,
  worker: WorkerRequest,
  status: "waiting" | "rendering" | "stopped",
  currentJobId: string | null,
  preserveMissingMetadata = false,
): Promise<boolean> {
  const row = await env.DB.prepare(
    `INSERT INTO workers (
       id, display_name, first_seen_at, last_seen_at, status,
       current_job_id, app_version, capabilities_json
     ) VALUES (?1, ?1, ${NOW_SQL}, ${NOW_SQL}, ?2, ?3, ?4, ?5)
     ON CONFLICT(id) DO UPDATE SET
       display_name = excluded.display_name,
       last_seen_at = excluded.last_seen_at,
       status = excluded.status,
       current_job_id = excluded.current_job_id,
       app_version = CASE WHEN ?6 THEN COALESCE(excluded.app_version, workers.app_version)
                          ELSE excluded.app_version END,
       capabilities_json = CASE WHEN ?6 THEN COALESCE(excluded.capabilities_json, workers.capabilities_json)
                                 ELSE excluded.capabilities_json END
     RETURNING stop_requested`,
  )
    .bind(
      worker.workerId,
      status,
      currentJobId,
      worker.appVersion,
      worker.capabilities ? JSON.stringify(worker.capabilities) : null,
      preserveMissingMetadata ? 1 : 0,
    )
    .first<{ stop_requested: number }>();
  return row?.stop_requested === 1;
}

function parseWorkerGpu(value: unknown, field: string): WorkerGpu {
  const gpu = requireRecord(value, field);
  const model = requiredString(gpu, "model", MAX_GPU_MODEL_LENGTH);
  if (/[\u0000-\u001f\u007f-\u009f]/.test(model)) {
    throw new HttpError(400, "invalid_field", "GPU model must not contain control characters.");
  }
  return { model, vram_mib: requiredInteger(gpu, "vram_mib", 1, MAX_GPU_VRAM_MIB) };
}

function parseWorkerCapabilities(value: unknown): WorkerCapabilities | null {
  if (value === undefined || value === null) {
    return null;
  }
  const capabilities = requireRecord(value, "capabilities");
  const result: WorkerCapabilities = { ...capabilities };
  const { gpus, render_adapter: renderAdapter } = capabilities;
  if (gpus !== undefined) {
    if (!Array.isArray(gpus) || gpus.length > MAX_WORKER_GPUS) {
      throw new HttpError(
        400,
        "invalid_field",
        `capabilities.gpus must be an array of at most ${MAX_WORKER_GPUS} GPUs.`,
      );
    }
    result.gpus = gpus.map((gpu, index) => parseWorkerGpu(gpu, `capabilities.gpus[${index}]`));
  }
  if (renderAdapter !== undefined) {
    result.render_adapter = renderAdapter === null
      ? null
      : parseWorkerGpu(renderAdapter, "capabilities.render_adapter");
  }
  return result;
}

export function parseWorkerRequest(data: JsonRecord): WorkerRequest {
  const workerId = safeIdentifier(
    requiredString(data, "worker_id", 128),
    "worker_id",
  );
  return {
    workerId,
    appVersion: optionalString(data, "app_version", 100),
    capabilities: parseWorkerCapabilities(data.capabilities),
  };
}

export function parseLeaseRequest(data: JsonRecord): LeaseRequest {
  return {
    ...parseWorkerRequest(data),
    leaseToken: safeIdentifier(
      requiredString(data, "lease_token", 128),
      "lease_token",
    ),
  };
}

export async function expireStaleLeases(env: Env): Promise<number> {
  const expiredLease = await env.DB.prepare(
    `SELECT 1 AS expired
     FROM jobs
     WHERE status = 'rendering'
       AND lease_expires_at IS NOT NULL
       AND lease_expires_at <= unixepoch()
     LIMIT 1`,
  ).first<{ expired: number }>();
  if (!expiredLease) {
    return 0;
  }

  const results = await env.DB.batch([
    env.DB.prepare(
      `UPDATE job_attempts
       SET status = 'lease_expired', finished_at = ${NOW_SQL},
           result_json = json_object(
             'status', 'failed',
             'reason', 'Worker lease expired before completion'
           )
       WHERE status = 'rendering'
         AND lease_token IN (
           SELECT lease_token FROM jobs
           WHERE status = 'rendering'
             AND lease_expires_at IS NOT NULL
             AND lease_expires_at <= unixepoch()
         )`,
    ),
    env.DB.prepare(
      `INSERT INTO job_blacklist (
         job_id, worker_id, reason, created_at, attempt_number
       )
       SELECT id, worker_id, 'Worker lease expired', ${NOW_SQL}, attempt_count
       FROM jobs
       WHERE status = 'rendering'
         AND worker_id IS NOT NULL
         AND lease_expires_at IS NOT NULL
         AND lease_expires_at <= unixepoch()
       ON CONFLICT(job_id, worker_id) DO UPDATE SET
         reason = excluded.reason,
         created_at = excluded.created_at,
         attempt_number = excluded.attempt_number`,
    ),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, worker_id, attempt_number, details_json
       )
       SELECT id, 'lease_expired', ${NOW_SQL}, worker_id, attempt_count,
              json_object('reason', 'Worker lease expired before completion')
       FROM jobs
       WHERE status = 'rendering'
         AND lease_expires_at IS NOT NULL
         AND lease_expires_at <= unixepoch()`,
    ),
    env.DB.prepare(
      `UPDATE workers
       SET status = 'offline', current_job_id = NULL
       WHERE current_job_id IN (
         SELECT id FROM jobs
         WHERE status = 'rendering'
           AND lease_expires_at IS NOT NULL
           AND lease_expires_at <= unixepoch()
       )`,
    ),
    env.DB.prepare(
      `UPDATE jobs
       SET status = 'queued', worker_id = NULL, lease_token = NULL,
           lease_expires_at = NULL, claimed_at = NULL,
           render_started_at = NULL, render_finished_at = NULL,
           progress = 0, progress_details_json = NULL,
           last_failure_json = json_object(
             'status', 'failed',
             'reason', 'Worker lease expired before completion'
           ),
           updated_at = ${NOW_SQL}, revision = revision + 1
       WHERE status = 'rendering'
         AND lease_expires_at IS NOT NULL
         AND lease_expires_at <= unixepoch()`,
    ),
  ]);
  return results[results.length - 1]?.meta.changes ?? 0;
}

export async function claimJob(
  env: Env,
  data: JsonRecord,
): Promise<ClaimJobResult> {
  const worker = parseWorkerRequest(data);
  const requestedProjects = data.eligible_project_ids;
  if (requestedProjects !== undefined && (!Array.isArray(requestedProjects) || requestedProjects.length > 128 ||
      requestedProjects.some(value => typeof value !== "string" || !value.trim() || value.length > 255))) {
    throw new HttpError(400, "invalid_projects", "eligible_project_ids must be an array of up to 128 nonempty project names");
  }
  const eligibleProjects = requestedProjects === undefined ? null : (requestedProjects as string[]).map(value => value.toLowerCase());
  const eligibleJson = eligibleProjects === null ? null : JSON.stringify(eligibleProjects);
  const adapterVramMib = worker.capabilities?.render_adapter?.vram_mib ?? 0;
  function checkExistingClaim(row: JobRow): void {
    const payload = parseStoredRecord(row.payload_json);
    const project = String(payload?.project_id || row.project).toLowerCase();
    if (eligibleProjects !== null && !eligibleProjects.includes(project)) {
      throw new HttpError(409, "active_project_unavailable", "Release the existing lease or restore its project registration before claiming another job");
    }
    if (adapterVramMib < VRAM_PLUS_MIN_MIB && requiresVramPlus(payload)) {
      throw new HttpError(
        409,
        "active_vram_plus_unavailable",
        `Release the existing lease or report a render adapter with at least ${VRAM_PLUS_MIN_MIB} MiB of VRAM.`,
      );
    }
  }
  const claimRequestId = safeIdentifier(
    requiredString(data, "claim_request_id", 128),
    "claim_request_id",
  );
  const leaseSeconds = parseLeaseSeconds(env);

  await expireStaleLeases(env);

  const priorClaim = await env.DB.prepare(
    `SELECT * FROM jobs
     WHERE lease_token = ?1 AND worker_id = ?2 AND status = 'rendering'`,
  )
    .bind(claimRequestId, worker.workerId)
    .first<JobRow>();
  if (priorClaim) {
    checkExistingClaim(priorClaim);
    return {
      claimed: {
        row: priorClaim,
        payload: runtimePayload(
          priorClaim,
          await blacklistForJob(env, priorClaim.id),
        ),
      },
      stopRequested: await workerStopRequested(env, worker.workerId),
    };
  }

  const activeWorkerClaim = await env.DB.prepare(
    `SELECT * FROM jobs
     WHERE worker_id = ?1 COLLATE NOCASE AND status = 'rendering'
     ORDER BY claimed_at, id
     LIMIT 1`,
  )
    .bind(worker.workerId)
    .first<JobRow>();
  if (activeWorkerClaim) {
    checkExistingClaim(activeWorkerClaim);
    return {
      claimed: {
        row: activeWorkerClaim,
        payload: runtimePayload(
          activeWorkerClaim,
          await blacklistForJob(env, activeWorkerClaim.id),
        ),
      },
      stopRequested: await workerStopRequested(env, worker.workerId),
    };
  }

  const stopRequested = await upsertWorker(env, worker, "waiting", null);
  if (stopRequested) {
    return { claimed: null, stopRequested };
  }

  const row = await env.DB.prepare(
    `UPDATE jobs
     SET status = 'rendering', worker_id = ?1, lease_token = ?2,
         lease_expires_at = unixepoch() + ?3,
         claimed_at = ${NOW_SQL}, render_started_at = ${NOW_SQL},
         render_finished_at = NULL, progress = 0, progress_details_json = NULL,
         attempt_count = attempt_count + 1,
         updated_at = ${NOW_SQL}, revision = revision + 1
     WHERE id = (
       SELECT candidate.id
       FROM jobs AS candidate
       WHERE candidate.status = 'queued'
         AND (?4 IS NULL OR lower(coalesce(nullif(json_extract(candidate.payload_json, '$.project_id'), ''), candidate.project)) IN (
           SELECT value FROM json_each(?4)
         ))
         AND CASE
           WHEN ?5 >= ${VRAM_PLUS_MIN_MIB} THEN 1
           WHEN json_type(candidate.payload_json, '$.requires_vram_plus') = 'true' THEN 0
           WHEN json_type(candidate.payload_json, '$.graph_variable_overrides') = 'object' THEN NOT EXISTS (
             SELECT 1
             FROM json_each(candidate.payload_json, '$.graph_variable_overrides') AS graph_override
             WHERE lower(graph_override.key) = 'vramplus'
               AND CASE WHEN graph_override.type = 'object' THEN
                 json_type(graph_override.value, '$.enabled') = 'true'
                 AND json_type(graph_override.value, '$.value') = 'true'
               ELSE 0 END
           )
           ELSE 1
         END
         AND NOT EXISTS (
           SELECT 1 FROM job_blacklist AS blocked
           WHERE blocked.job_id = candidate.id
             AND blocked.worker_id = ?1 COLLATE NOCASE
         )
         AND NOT EXISTS (
           SELECT 1 FROM job_attempts AS interrupted
           WHERE interrupted.job_id = candidate.id
             AND json_extract(interrupted.result_json, '$.cleanup_pending') = 1
             AND (
               json_type(interrupted.result_json, '$.claim_after_unix') IS NOT 'integer'
               OR json_extract(interrupted.result_json, '$.claim_after_unix') <= 0
               OR json_extract(interrupted.result_json, '$.claim_after_unix') > unixepoch()
             )
         )
         AND NOT EXISTS (
           SELECT 1 FROM jobs AS existing
           WHERE existing.lease_token = ?2
         )
       ORDER BY candidate.priority DESC,
                candidate.submitted_at ASC,
                candidate.id ASC
       LIMIT 1
     )
       AND status = 'queued'
     RETURNING *`,
  )
    .bind(worker.workerId, claimRequestId, leaseSeconds, eligibleJson, adapterVramMib)
    .first<JobRow>();

  if (!row) {
    return { claimed: null, stopRequested };
  }

  await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO job_attempts (
         job_id, attempt_number, worker_id, lease_token, status, claimed_at
       ) VALUES (?1, ?2, ?3, ?4, 'rendering', ${NOW_SQL})
       ON CONFLICT(lease_token) DO NOTHING`,
    ).bind(row.id, row.attempt_count, worker.workerId, claimRequestId),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, worker_id, attempt_number, details_json
       ) VALUES (
         ?1, 'claimed', ${NOW_SQL}, ?2, ?3,
         json_object('lease_token', ?4, 'lease_seconds', ?5)
       )`,
    ).bind(
      row.id,
      worker.workerId,
      row.attempt_count,
      claimRequestId,
      leaseSeconds,
    ),
    env.DB.prepare(
      `UPDATE workers
       SET status = 'rendering', current_job_id = ?1, last_seen_at = ${NOW_SQL}
       WHERE id = ?2`,
    ).bind(row.id, worker.workerId),
  ]);

  return {
    claimed: {
      row,
      payload: runtimePayload(row, await blacklistForJob(env, row.id)),
    },
    stopRequested,
  };
}

function parseProgressDetails(data: JsonRecord): string | null {
  if (data.progress_details === undefined || data.progress_details === null) {
    return null;
  }
  const input = requireRecord(data.progress_details, "progress_details");
  const details: JsonRecord = { schema_version: 1 };
  if (input.schema_version !== undefined && input.schema_version !== 1) {
    throw new HttpError(400, "invalid_progress_details", "Unknown render progress schema");
  }
  const phases = new Set(["startup", "warmup", "rendering", "finalizing", "complete"]);
  if (typeof input.phase !== "string" || !phases.has(input.phase)) {
    throw new HttpError(400, "invalid_progress_details", "Invalid render progress phase");
  }
  details.phase = input.phase;
  for (const field of [
    "current_frame", "total_frames", "sequence_frame", "segment_index", "output_frame_index",
    "output_sub_sample_index", "engine_warm_up_frame_index",
  ]) {
    if (input[field] === undefined) continue;
    const value = input[field];
    const minimum = field === "sequence_frame" ? -2147483648 : 0;
    if (typeof value !== "number" || !Number.isInteger(value) || value < minimum || value > 2147483647) {
      throw new HttpError(400, "invalid_progress_details", `Invalid ${field}`);
    }
    details[field] = value;
  }
  for (const field of ["last_progress_age_seconds", "elapsed_seconds"]) {
    if (input[field] === undefined) continue;
    const value = input[field];
    if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 315576000) {
      throw new HttpError(400, "invalid_progress_details", `Invalid ${field}`);
    }
    details[field] = value;
  }
  // Use the server's receipt time; never trust a worker clock for freshness.
  details.received_utc = new Date().toISOString();
  return JSON.stringify(details);
}

export async function heartbeatJob(
  env: Env,
  jobId: string,
  data: JsonRecord,
): Promise<JobRow> {
  const lease = parseLeaseRequest(data);
  const progress = optionalNumber(data, "progress", 0, 100);
  const progressDetails = parseProgressDetails(data);
  const leaseSeconds = parseLeaseSeconds(env);
  const row = await env.DB.prepare(
    `UPDATE jobs
     SET lease_expires_at = unixepoch() + ?1,
         progress = COALESCE(?2, progress),
         progress_details_json = COALESCE(?6, progress_details_json),
         updated_at = ${NOW_SQL}, revision = revision + 1
     WHERE id = ?3 AND status = 'rendering'
       AND worker_id = ?4 COLLATE NOCASE
       AND lease_token = ?5
     RETURNING *`,
  )
    .bind(leaseSeconds, progress, jobId, lease.workerId, lease.leaseToken, progressDetails)
    .first<JobRow>();
  if (!row) {
    await throwIfJobControlled(env, jobId, lease);
    throw new HttpError(
      409,
      "lease_lost",
      "The job is no longer owned by this worker lease.",
    );
  }
  await upsertWorker(env, lease, "rendering", jobId, true);
  return row;
}

export async function releaseJob(
  env: Env,
  jobId: string,
  data: JsonRecord,
): Promise<{ row: JobRow; payload: JsonRecord }> {
  const lease = parseLeaseRequest(data);
  const active = await findActiveLease(env, jobId, lease);
  if (!active) {
    await throwIfJobControlled(env, jobId, lease, data);
    const replay = await completedAttemptReplay(
      env,
      jobId,
      lease,
      "released",
      new Set<JobStatus>(["queued"]),
    );
    if (replay) {
      return replay;
    }
    throw new HttpError(
      409,
      "lease_lost",
      "The job is no longer owned by this worker lease.",
    );
  }
  const reason =
    optionalString(data, "reason", 10_000) ??
    "Worker released the job before rendering";
  const resultJson = JSON.stringify({
    schema_version: 1,
    status: "released",
    worker: lease.workerId,
    reason,
    released_utc: new Date().toISOString(),
  });
  const results = await env.DB.batch([
    env.DB.prepare(
      `UPDATE job_attempts
       SET status = 'released', finished_at = ${NOW_SQL}, result_json = ?1
       WHERE job_id = ?2 AND attempt_number = ?3
         AND lease_token = ?4 AND status = 'rendering'`,
    ).bind(resultJson, jobId, active.attempt_count, lease.leaseToken),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, worker_id, attempt_number, details_json
       )
       SELECT id, 'released', ${NOW_SQL}, worker_id, attempt_count, ?1
       FROM jobs
       WHERE id = ?2 AND status = 'rendering'
         AND worker_id = ?3 COLLATE NOCASE AND lease_token = ?4`,
    ).bind(resultJson, jobId, lease.workerId, lease.leaseToken),
    env.DB.prepare(
      `UPDATE workers
       SET status = 'waiting', current_job_id = NULL, last_seen_at = ${NOW_SQL}
       WHERE id = ?1 AND current_job_id = ?2
         AND EXISTS (
           SELECT 1 FROM jobs
           WHERE id = ?2 AND status = 'rendering'
             AND worker_id = ?1 COLLATE NOCASE AND lease_token = ?3
         )`,
    ).bind(lease.workerId, jobId, lease.leaseToken),
    env.DB.prepare(
      `UPDATE jobs
       SET status = 'queued', worker_id = NULL, lease_token = NULL,
           lease_expires_at = NULL, claimed_at = NULL,
           render_started_at = NULL, render_finished_at = NULL,
           progress = 0, progress_details_json = NULL, updated_at = ${NOW_SQL}, revision = revision + 1
       WHERE id = ?1 AND status = 'rendering'
         AND worker_id = ?2 COLLATE NOCASE AND lease_token = ?3`,
    ).bind(jobId, lease.workerId, lease.leaseToken),
  ]);
  if ((results[results.length - 1]?.meta.changes ?? 0) === 0) {
    await throwIfJobControlled(env, jobId, lease, data);
    throw new HttpError(409, "lease_lost", "The worker lease changed during release.");
  }
  const row = await getJobRow(env, jobId);
  return {
    row,
    payload: runtimePayload(row, await blacklistForJob(env, jobId)),
  };
}

function resultFromRequest(
  data: JsonRecord,
  lease: LeaseRequest,
  status: "complete" | "failed",
): JsonRecord {
  const resultValue = data.result;
  const suppliedResult =
    resultValue === undefined || resultValue === null
      ? {}
      : requireRecord(resultValue, "result");
  const reason = optionalString(data, "reason", 10_000);
  return {
    ...suppliedResult,
    schema_version: 1,
    status,
    worker: lease.workerId,
    reason: reason ?? suppliedResult.reason ?? "",
    render_finished_utc: new Date().toISOString(),
  };
}

async function findActiveLease(
  env: Env,
  jobId: string,
  lease: LeaseRequest,
): Promise<JobRow | null> {
  return env.DB.prepare(
    `SELECT * FROM jobs
     WHERE id = ?1 AND status = 'rendering'
       AND worker_id = ?2 COLLATE NOCASE
       AND lease_token = ?3`,
  )
    .bind(jobId, lease.workerId, lease.leaseToken)
    .first<JobRow>();
}

// A manager interruption belongs to one exact lease, even if the same job has
// since been claimed again. Never tell a worker to stop its whole listener.
async function throwIfJobControlled(
  env: Env,
  jobId: string,
  lease: LeaseRequest,
  terminalReport?: JsonRecord,
): Promise<void> {
  const interrupted = await env.DB.prepare(
    `SELECT result_json FROM job_attempts
     WHERE job_id = ?1 AND worker_id = ?2 COLLATE NOCASE
       AND lease_token = ?3 AND status = 'released'
       AND json_extract(result_json, '$.status') = 'interrupted'
     LIMIT 1`,
  ).bind(jobId, lease.workerId, lease.leaseToken).first<{ result_json: string }>();
  if (interrupted) {
    const result = parseStoredRecord(interrupted.result_json);
    // A heartbeat only discovers interruption. A terminal/release report is
    // sent after cleanup, except the explicit unsafe-process failure branch.
    // Acknowledge only this exact old token; never mutate a newer job attempt.
    if (terminalReport !== undefined) {
      const suppliedResult = terminalReport.result === undefined || terminalReport.result === null
        ? {} : requireRecord(terminalReport.result, "result");
      const processFlag = suppliedResult.process_still_running ?? terminalReport.process_still_running;
      if (processFlag === undefined || processFlag === false) {
        await env.DB.prepare(
          `UPDATE job_attempts
           SET result_json = json_set(result_json,
             '$.cleanup_pending', json('false'), '$.cleanup_confirmed_utc', ${NOW_SQL})
           WHERE job_id = ?1 AND worker_id = ?2 COLLATE NOCASE AND lease_token = ?3
             AND status = 'released'
             AND json_extract(result_json, '$.status') = 'interrupted'`,
        ).bind(jobId, lease.workerId, lease.leaseToken).run();
      }
    }
    throw new HttpError(
      409,
      "lease_lost",
      "The manager interrupted this job. Stop this render and continue listening.",
      { action: result?.action, request_id: result?.request_id, job_control_requested: true },
    );
  }
}

async function completedAttemptReplay(
  env: Env,
  jobId: string,
  lease: LeaseRequest,
  attemptStatus: "complete" | "failed" | "released",
  validJobStatuses: ReadonlySet<JobStatus>,
): Promise<{ row: JobRow; payload: JsonRecord } | null> {
  const attempt = await env.DB.prepare(
    `SELECT 1 AS found FROM job_attempts
     WHERE job_id = ?1 AND worker_id = ?2 COLLATE NOCASE
       AND lease_token = ?3 AND status = ?4
     LIMIT 1`,
  )
    .bind(jobId, lease.workerId, lease.leaseToken, attemptStatus)
    .first<{ found: number }>();
  if (!attempt) {
    return null;
  }
  const row = await getJobRow(env, jobId);
  if (!validJobStatuses.has(row.status)) {
    return null;
  }
  return {
    row,
    payload: runtimePayload(row, await blacklistForJob(env, jobId)),
  };
}

export async function completeJob(
  env: Env,
  jobId: string,
  data: JsonRecord,
): Promise<{ row: JobRow; payload: JsonRecord }> {
  const lease = parseLeaseRequest(data);
  const active = await findActiveLease(env, jobId, lease);
  if (!active) {
    await throwIfJobControlled(env, jobId, lease, data);
    const replay = await completedAttemptReplay(
      env,
      jobId,
      lease,
      "complete",
      new Set<JobStatus>(["complete"]),
    );
    if (replay) {
      return replay;
    }
    throw new HttpError(
      409,
      "lease_lost",
      "The job is no longer owned by this worker lease.",
    );
  }
  const resultJson = JSON.stringify(resultFromRequest(data, lease, "complete"));
  const batchResults = await env.DB.batch([
    env.DB.prepare(
      `UPDATE job_attempts
       SET status = 'complete', finished_at = ${NOW_SQL}, result_json = ?1
       WHERE job_id = ?2 AND attempt_number = ?3
         AND lease_token = ?4 AND status = 'rendering'`,
    ).bind(resultJson, jobId, active.attempt_count, lease.leaseToken),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, worker_id, attempt_number, details_json
       )
       SELECT id, 'completed', ${NOW_SQL}, worker_id, attempt_count, ?1
       FROM jobs
       WHERE id = ?2 AND status = 'rendering'
         AND worker_id = ?3 COLLATE NOCASE AND lease_token = ?4`,
    ).bind(resultJson, jobId, lease.workerId, lease.leaseToken),
    env.DB.prepare(
      `UPDATE workers
       SET status = 'waiting', current_job_id = NULL, last_seen_at = ${NOW_SQL}
       WHERE id = ?1 AND current_job_id = ?2
         AND EXISTS (
           SELECT 1 FROM jobs
           WHERE id = ?2 AND status = 'rendering'
             AND worker_id = ?1 COLLATE NOCASE AND lease_token = ?3
         )`,
    ).bind(lease.workerId, jobId, lease.leaseToken),
    env.DB.prepare(
      `UPDATE jobs
       SET status = 'complete', result_json = ?1,
           render_finished_at = ${NOW_SQL}, progress = 100, progress_details_json = NULL,
           worker_id = NULL, lease_token = NULL, lease_expires_at = NULL,
           updated_at = ${NOW_SQL}, revision = revision + 1
       WHERE id = ?2 AND status = 'rendering'
         AND worker_id = ?3 COLLATE NOCASE AND lease_token = ?4
       RETURNING *`,
    ).bind(resultJson, jobId, lease.workerId, lease.leaseToken),
  ]);
  if ((batchResults[batchResults.length - 1]?.meta.changes ?? 0) === 0) {
    await throwIfJobControlled(env, jobId, lease, data);
    throw new HttpError(409, "lease_lost", "The worker lease changed during completion.");
  }
  const row = await getJobRow(env, jobId);
  return {
    row,
    payload: runtimePayload(row, await blacklistForJob(env, jobId)),
  };
}

export async function failJob(
  env: Env,
  jobId: string,
  data: JsonRecord,
): Promise<{ row: JobRow; payload: JsonRecord }> {
  const lease = parseLeaseRequest(data);
  const retryableValue = data.retryable;
  if (retryableValue !== undefined && typeof retryableValue !== "boolean") {
    throw new HttpError(400, "invalid_field", "retryable must be a boolean.");
  }
  const retryable = retryableValue !== false;
  const active = await findActiveLease(env, jobId, lease);
  if (!active) {
    await throwIfJobControlled(env, jobId, lease, data);
    const replay = await completedAttemptReplay(
      env,
      jobId,
      lease,
      "failed",
      new Set<JobStatus>(retryable ? ["queued"] : ["failed"]),
    );
    if (replay) {
      return replay;
    }
    throw new HttpError(
      409,
      "lease_lost",
      "The job is no longer owned by this worker lease.",
    );
  }
  const resultJson = JSON.stringify(resultFromRequest(data, lease, "failed"));
  const nextStatus: JobStatus = retryable ? "queued" : "failed";

  const statements: D1PreparedStatement[] = [
    env.DB.prepare(
      `UPDATE job_attempts
       SET status = 'failed', finished_at = ${NOW_SQL}, result_json = ?1
       WHERE job_id = ?2 AND attempt_number = ?3
         AND lease_token = ?4 AND status = 'rendering'`,
    ).bind(resultJson, jobId, active.attempt_count, lease.leaseToken),
  ];
  if (retryable) {
    statements.push(
      env.DB.prepare(
        `INSERT INTO job_blacklist (
           job_id, worker_id, reason, created_at, attempt_number
         )
         SELECT id, worker_id,
                COALESCE(json_extract(?1, '$.reason'), 'Render failed'),
                ${NOW_SQL}, attempt_count
         FROM jobs
         WHERE id = ?2 AND status = 'rendering'
           AND worker_id = ?3 COLLATE NOCASE AND lease_token = ?4
         ON CONFLICT(job_id, worker_id) DO UPDATE SET
           reason = excluded.reason,
           created_at = excluded.created_at,
           attempt_number = excluded.attempt_number`,
      ).bind(resultJson, jobId, lease.workerId, lease.leaseToken),
    );
  }
  statements.push(
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, worker_id, attempt_number, details_json
       )
       SELECT id, ?1, ${NOW_SQL}, worker_id, attempt_count, ?2
       FROM jobs
       WHERE id = ?3 AND status = 'rendering'
         AND worker_id = ?4 COLLATE NOCASE AND lease_token = ?5`,
    ).bind(
      retryable ? "failed_requeued" : "failed_terminal",
      resultJson,
      jobId,
      lease.workerId,
      lease.leaseToken,
    ),
    env.DB.prepare(
      `UPDATE workers
       SET status = 'waiting', current_job_id = NULL, last_seen_at = ${NOW_SQL}
       WHERE id = ?1 AND current_job_id = ?2
         AND EXISTS (
           SELECT 1 FROM jobs
           WHERE id = ?2 AND status = 'rendering'
             AND worker_id = ?1 COLLATE NOCASE AND lease_token = ?3
         )`,
    ).bind(lease.workerId, jobId, lease.leaseToken),
    env.DB.prepare(
      `UPDATE jobs
       SET status = ?1, last_failure_json = ?2,
           result_json = CASE WHEN ?1 = 'failed' THEN ?2 ELSE NULL END,
           render_finished_at = CASE
             WHEN ?1 = 'failed' THEN ${NOW_SQL} ELSE NULL END,
           claimed_at = CASE WHEN ?1 = 'queued' THEN NULL ELSE claimed_at END,
           render_started_at = CASE
             WHEN ?1 = 'queued' THEN NULL ELSE render_started_at END,
           progress = 0, progress_details_json = NULL, worker_id = NULL, lease_token = NULL,
           lease_expires_at = NULL, updated_at = ${NOW_SQL},
           revision = revision + 1
       WHERE id = ?3 AND status = 'rendering'
         AND worker_id = ?4 COLLATE NOCASE AND lease_token = ?5`,
    ).bind(nextStatus, resultJson, jobId, lease.workerId, lease.leaseToken),
  );

  const batchResults = await env.DB.batch(statements);
  if ((batchResults[batchResults.length - 1]?.meta.changes ?? 0) === 0) {
    await throwIfJobControlled(env, jobId, lease, data);
    throw new HttpError(409, "lease_lost", "The worker lease changed during failure handling.");
  }
  const row = await getJobRow(env, jobId);
  return {
    row,
    payload: runtimePayload(row, await blacklistForJob(env, jobId)),
  };
}

async function getJobRow(env: Env, jobId: string): Promise<JobRow> {
  const row = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?1")
    .bind(jobId)
    .first<JobRow>();
  if (!row) {
    throw new HttpError(404, "job_not_found", `Job ${jobId} was not found.`);
  }
  return row;
}

export async function getJob(
  env: Env,
  jobId: string,
): Promise<JsonRecord> {
  const row = await getJobRow(env, jobId);
  const [blacklist, attempts, events] = await Promise.all([
    blacklistForJob(env, jobId),
    env.DB.prepare(
      `SELECT attempt_number, worker_id, status, claimed_at, finished_at,
              result_json
       FROM job_attempts WHERE job_id = ?1 ORDER BY attempt_number DESC`,
    )
      .bind(jobId)
      .all<Record<string, unknown>>(),
    env.DB.prepare(
      `SELECT id, event_type, created_at, worker_id, attempt_number, details_json
       FROM job_events WHERE job_id = ?1 ORDER BY id DESC LIMIT 200`,
    )
      .bind(jobId)
      .all<Record<string, unknown>>(),
  ]);
  return {
    job: runtimePayload(row, blacklist),
    summary: summaryFromRow(row, blacklist),
    attempts: attempts.results,
    events: events.results,
  };
}

export async function deleteJob(
  env: Env,
  jobId: string,
): Promise<{ deleted: boolean }> {
  const existing = await env.DB.prepare(
    "SELECT status FROM jobs WHERE id = ?1",
  )
    .bind(jobId)
    .first<{ status: JobStatus }>();
  if (!existing) {
    return { deleted: false };
  }
  if (existing.status === "rendering") {
    throw new HttpError(
      409,
      "job_rendering",
      "A rendering job cannot be deleted.",
    );
  }

  const result = await env.DB.prepare(
    "DELETE FROM jobs WHERE id = ?1 AND status != 'rendering'",
  )
    .bind(jobId)
    .run();
  if ((result.meta.changes ?? 0) > 0) {
    return { deleted: true };
  }

  const remaining = await env.DB.prepare(
    "SELECT status FROM jobs WHERE id = ?1",
  )
    .bind(jobId)
    .first<{ status: JobStatus }>();
  if (!remaining) {
    return { deleted: false };
  }
  if (remaining.status === "rendering") {
    throw new HttpError(
      409,
      "job_rendering",
      "The job began rendering before it could be deleted.",
    );
  }
  throw new HttpError(
    409,
    "delete_race",
    "The job changed before it could be deleted.",
  );
}

const VALID_STATUSES = new Set<JobStatus>([
  "queued",
  "rendering",
  "complete",
  "failed",
  "canceled",
]);

export async function listJobs(
  env: Env,
  search: URLSearchParams,
): Promise<{ jobs: JobSummary[]; limit: number; offset: number }> {
  await expireStaleLeases(env);
  const limitValue = Number(search.get("limit") ?? "100");
  const offsetValue = Number(search.get("offset") ?? "0");
  const limit = Number.isInteger(limitValue)
    ? Math.max(1, Math.min(MAX_LIST_LIMIT, limitValue))
    : 100;
  const offset = Number.isInteger(offsetValue) ? Math.max(0, offsetValue) : 0;

  const clauses: string[] = [];
  const bindings: unknown[] = [];
  const status = search.get("status");
  if (status) {
    if (!VALID_STATUSES.has(status as JobStatus)) {
      throw new HttpError(400, "invalid_status", `Unsupported status: ${status}`);
    }
    bindings.push(status);
    clauses.push(`status = ?${bindings.length}`);
  }
  const project = search.get("project")?.trim();
  if (project) {
    bindings.push(project);
    clauses.push(`project = ?${bindings.length}`);
  }
  bindings.push(limit, offset);
  const where = clauses.length ? `WHERE ${clauses.join(" AND ")}` : "";
  const rows = await env.DB.prepare(
    `SELECT id, batch_id, project, job_type, shot_name, render_version,
            status, priority, submitted_at, submitted_by, submitted_user,
            updated_at, attempt_count, worker_id, lease_expires_at,
            claimed_at, render_started_at, render_finished_at, progress, progress_details_json,
            resubmitted_from_job_id, revision
     FROM jobs
     ${where}
     ORDER BY submitted_at DESC, id DESC
     LIMIT ?${bindings.length - 1} OFFSET ?${bindings.length}`,
  )
    .bind(...bindings)
    .all<JobSummaryRow>();

  const blacklistByJob = new Map<string, string[]>();
  if (rows.results.length > 0) {
    const placeholders = rows.results.map((_, index) => `?${index + 1}`).join(",");
    const blocked = await env.DB.prepare(
      `SELECT job_id, worker_id FROM job_blacklist
       WHERE job_id IN (${placeholders}) ORDER BY created_at, worker_id`,
    )
      .bind(...rows.results.map((row) => row.id))
      .all<{ job_id: string; worker_id: string }>();
    for (const entry of blocked.results) {
      const workers = blacklistByJob.get(entry.job_id) ?? [];
      workers.push(entry.worker_id);
      blacklistByJob.set(entry.job_id, workers);
    }
  }
  return {
    jobs: rows.results.map((row) =>
      summaryFromRow(row, blacklistByJob.get(row.id) ?? []),
    ),
    limit,
    offset,
  };
}

export async function clearBlacklist(
  env: Env,
  jobId: string,
): Promise<{ cleared: number; row: JobRow }> {
  const row = await getJobRow(env, jobId);
  if (row.status === "rendering") {
    throw new HttpError(
      409,
      "job_rendering",
      "A blacklist cannot be cleared while the job is rendering.",
    );
  }
  const results = await env.DB.batch([
    env.DB.prepare("DELETE FROM job_blacklist WHERE job_id = ?1").bind(jobId),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, details_json
       ) VALUES (?1, 'blacklist_cleared', ${NOW_SQL}, json_object())`,
    ).bind(jobId),
    env.DB.prepare(
      `UPDATE jobs SET updated_at = ${NOW_SQL}, revision = revision + 1
       WHERE id = ?1`,
    ).bind(jobId),
  ]);
  return {
    cleared: results[0]?.meta.changes ?? 0,
    row: await getJobRow(env, jobId),
  };
}

function compactTimestamp(date: Date): string {
  return date.toISOString().replace(/[-:.]/g, "");
}

interface RenderVersionScope {
  directory: string;
  prefix: string;
}

const RERENDER_MUTABLE_FIELDS = new Set([
  "job_id", "batch_id", "render_version", "submitted_utc", "submitted_by", "submitted_user",
  "status", "attempt", "worker", "claimed_utc", "render_started_utc", "render_finished_utc",
  "result", "last_failure", "blacklisted_workers", "progress", "progress_details",
  "output_directory", "output_file_name_format", "mp4_file_name_format", "graph_variable_overrides",
  "mrq_snapshot", "submission_fingerprint", "sync_policy", "dispatcher_coordination", "refresh_sequence_playback_range",
  "revision", "updated_utc", "lease_token", "lease_expires_at", "stop_requested",
  "git_branch", "git_upstream", "git_commit_after_pull", "git_commit_before_pull",
  "git_pull_completed_utc", "git_pull_summary", "git_sync_status", "prepared_git_commit",
  "rendered_git_commit", "submitted_git_commit", "worker_output_directory", "worker_show_file_server_path",
  "worker_sync_policy", "worker_uproject", "worker_runtime_version", "worker_adapter", "worker_render_adapter",
  "resubmitted_from_job_id", "resubmitted_utc", "resubmitted_by", "resubmitted_user",
  "rerendered_from_job_id", "rerender_request_id", "rerendered_utc",
  "rerender_group_id", "rerender_replaced_source",
]);

function canonicalJson(value: unknown): string | undefined {
  function ordered(item: unknown): unknown {
    if (Array.isArray(item)) return item.map(ordered);
    if (item !== null && typeof item === "object") {
      return Object.fromEntries(Object.entries(item).sort(([a], [b]) => a.localeCompare(b))
        .map(([key, child]) => [key, ordered(child)]));
    }
    return item;
  }
  return JSON.stringify(ordered(value));
}

function validateRerenderSettings(source: JsonRecord, candidate: JsonRecord, scope: RenderVersionScope): void {
  function unchanged(field: string, expected: unknown, actual: unknown): void {
    if (canonicalJson(expected) !== canonicalJson(actual)) {
      throw new HttpError(400, "rerender_settings_changed", `A next-version rerender must preserve the saved ${field} setting.`);
    }
  }
  for (const [field, value] of Object.entries(source)) {
    if (!RERENDER_MUTABLE_FIELDS.has(field)) unchanged(field, value, candidate[field]);
  }
  if (candidate.sync_policy !== "latest" ||
      (candidate.refresh_sequence_playback_range !== undefined && candidate.refresh_sequence_playback_range !== true)) {
    throw new HttpError(400, "invalid_rerender", "Rerenders must use latest project content and a valid playback metadata refresh flag.");
  }
  unchanged("output directory", source.submitted_output_directory || source.output_directory, candidate.output_directory);
  const oldStem = `${scope.prefix}_v${String(source.render_version).padStart(3, "0")}`;
  const newStem = `${scope.prefix}_v${String(candidate.render_version).padStart(3, "0")}`;
  const expression = new RegExp(oldStem.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?=$|[./\\\\])", "gi");
  const replacements = new Map<string, [unknown, unknown]>();
  for (const [name, field] of [["filenameformat", "output_file_name_format"], ["mp4filenameformat", "mp4_file_name_format"]]) {
    const oldValue = source[field as string];
    const expected = typeof oldValue === "string" ? oldValue.replace(expression, () => newStem) : oldValue;
    unchanged(field as string, expected, candidate[field as string]);
    replacements.set(name as string, [oldValue, expected]);
  }
  const overrides = structuredClone(source.graph_variable_overrides);
  if (overrides !== null && typeof overrides === "object" && !Array.isArray(overrides)) {
    for (const [name, override] of Object.entries(overrides)) {
      const pair = replacements.get(name.toLowerCase());
      if (!pair || override === null || typeof override !== "object" || Array.isArray(override)) continue;
      const record = override as JsonRecord;
      for (const key of ["value", "serialized_value"]) if (record[key] === pair[0]) record[key] = pair[1];
    }
  }
  unchanged("graph variables", overrides, candidate.graph_variable_overrides);
  const snapshot = structuredClone(source.mrq_snapshot);
  function updateSnapshot(node: unknown): void {
    if (Array.isArray(node)) { node.forEach(updateSnapshot); return; }
    if (node === null || typeof node !== "object") return;
    const record = node as JsonRecord;
    const pair = replacements.get(String(record.name ?? "").toLowerCase());
    if (pair) for (const key of ["value", "serialized_value"]) if (record[key] === pair[0]) record[key] = pair[1];
    Object.values(record).forEach(updateSnapshot);
  }
  updateSnapshot(snapshot);
  unchanged("queue snapshot", snapshot, candidate.mrq_snapshot);
}

function renderVersionScope(payload: JsonRecord): RenderVersionScope {
  const directory = requiredString(payload, "output_relative_directory", 2000)
    .replaceAll("\\", "/").replace(/\/+$/, "");
  const outputs = requireRecord(payload.outputs, "outputs");
  const prefixes: string[] = [];
  for (const [output, field] of [["exr", "output_file_name_format"], ["mp4", "mp4_file_name_format"]] as const) {
    if (outputs[output] !== true) continue;
    const firstPart = requiredString(payload, field, 2000).replaceAll("\\", "/").split("/")[0] ?? "";
    const match = /^(.*)_v([0-9]{3,})$/i.exec(firstPart);
    if (!match?.[1] || Number(match[2]) !== payload.render_version) {
      throw new HttpError(400, "unsupported_render_output", "Rerender outputs must use the job's versioned output stem.");
    }
    prefixes.push(match[1]);
  }
  if (!prefixes.length || prefixes.some(prefix => prefix.toLowerCase() !== prefixes[0]?.toLowerCase())) {
    throw new HttpError(400, "unsupported_render_output", "Enabled rerender outputs must share one versioned output stem.");
  }
  return { directory, prefix: prefixes[0] as string };
}

// A version belongs to a physical output parent/stem, rather than a graph asset
// or a shot alone. This also recognizes jobs published before this endpoint.
const RERENDER_SCOPE_SQL = `
  version_owner.project = ?3 COLLATE NOCASE
  AND rtrim(replace(COALESCE(json_extract(version_owner.payload_json,
    '$.output_relative_directory'), ''), '\\', '/'), '/') = ?15 COLLATE NOCASE
  AND (
    (json_extract(version_owner.payload_json, '$.outputs.exr') = 1
     AND substr(replace(COALESCE(json_extract(version_owner.payload_json,
      '$.output_file_name_format'), ''), '\\', '/'), 1,
        instr(replace(COALESCE(json_extract(version_owner.payload_json,
          '$.output_file_name_format'), ''), '\\', '/'), '/') - 1)
          = (?16 || '_v' || printf('%03d', version_owner.render_version)) COLLATE NOCASE)
    OR
    (json_extract(version_owner.payload_json, '$.outputs.mp4') = 1
     AND replace(COALESCE(json_extract(version_owner.payload_json,
      '$.mp4_file_name_format'), ''), '\\', '/')
        = (?16 || '_v' || printf('%03d', version_owner.render_version)) COLLATE NOCASE)
  )`;

export async function rerenderJob(
  env: Env,
  sourceJobId: string,
  data: JsonRecord,
  schedule?: { runId: string; workerId: string; leaseToken: string },
): Promise<{ created: boolean; row: JobRow; payload: JsonRecord; sourceDeleted: boolean; groupId: string | null; groupMember: boolean }> {
  const requestId = safeIdentifier(requiredString(data, "request_id", 128), "request_id");
  const expectedRevision = requiredInteger(data, "expected_revision", 0, Number.MAX_SAFE_INTEGER);
  const rawGroupId = optionalString(data, "replace_source_group_id", 128);
  const groupId = rawGroupId === null ? null : safeIdentifier(rawGroupId, "replace_source_group_id");
  async function sourceMembershipIsCurrent(): Promise<boolean> {
    if (groupId === null) return true;
    return Boolean(await env.DB.prepare(`
      SELECT 1 AS ok FROM job_group_members AS member
      JOIN job_groups AS folder ON folder.id = member.group_id
      WHERE member.job_id = ?1 AND member.group_id = ?2 AND folder.deleted_at IS NULL
    `).bind(sourceJobId, groupId).first());
  }
  async function priorRequest(): Promise<JobRow | null> {
    const prior = await env.DB.prepare(
      "SELECT * FROM jobs WHERE json_extract(payload_json, '$.rerender_request_id') = ?1 LIMIT 1",
    ).bind(requestId).first<JobRow>();
    if (prior) {
      const stored = parseStoredRecord(prior.payload_json);
      if (stored?.rerendered_from_job_id !== sourceJobId ||
          (stored?.rerender_replaced_source === true) !== (groupId !== null) ||
          (stored?.rerender_group_id ?? null) !== groupId) {
        throw new HttpError(409, "request_id_conflict", "This rerender request ID belongs to a different source job, group, or operation.");
      }
    }
    return prior;
  }
  async function replay(row: JobRow) {
    const member = groupId === null ? false : Boolean(await env.DB.prepare(`
      SELECT 1 AS ok FROM job_group_members AS member
      JOIN job_groups AS folder ON folder.id = member.group_id
      WHERE member.job_id = ?1 AND member.group_id = ?2 AND folder.deleted_at IS NULL
    `).bind(row.id, groupId).first());
    return { created: false, row, payload: runtimePayload(row, await blacklistForJob(env, row.id)),
      sourceDeleted: groupId !== null, groupId, groupMember: member };
  }
  const prior = await priorRequest();
  if (prior) return replay(prior);
  const source = await getJobRow(env, sourceJobId);
  if (source.status !== "complete" || source.revision !== expectedRevision) {
    throw new HttpError(409, "job_state_changed", "The source job must still be complete and match the selected revision. Refresh and try again.");
  }
  if (source.job_type !== "unreal_movie_render_graph") {
    throw new HttpError(400, "unsupported_job_type", "Next-version rerender requires an Unreal Movie Render Graph job.");
  }
  if (!await sourceMembershipIsCurrent()) {
    throw new HttpError(409, "group_membership_changed", "The source job no longer belongs to this active group. Refresh before rendering it again.");
  }
  const sourcePayload = parseStoredRecord(source.payload_json);
  if (!sourcePayload) throw new Error(`Job ${sourceJobId} has no stored payload`);
  const scope = renderVersionScope(sourcePayload);
  const input = requireRecord(data.job, "job");
  const normalized = normalizeJobPayload({
    ...input,
    resubmitted_from_job_id: null,
    rerendered_from_job_id: sourceJobId,
    rerender_request_id: requestId,
    rerendered_utc: new Date().toISOString(),
    rerender_group_id: groupId,
    rerender_replaced_source: groupId !== null,
    progress: 0,
    progress_details: null,
  });
  const candidateScope = renderVersionScope(normalized.payload);
  if (normalized.id === sourceJobId || normalized.project !== source.project ||
      normalized.shotName !== source.shot_name || normalized.jobType !== source.job_type ||
      normalized.renderVersion === null || normalized.renderVersion <= (source.render_version ?? -1) ||
      candidateScope.directory.toLowerCase() !== scope.directory.toLowerCase() ||
      candidateScope.prefix.toLowerCase() !== scope.prefix.toLowerCase()) {
    throw new HttpError(400, "invalid_rerender", "A rerender must preserve the source project, shot, job type and output stem, with a new ID and higher version.");
  }
  validateRerenderSettings(sourcePayload, normalized.payload, scope);
  const fingerprint = optionalString(normalized.payload, "submission_fingerprint", 200) ?? "";
  const bindings = [
    normalized.id, normalized.batchId, normalized.project, normalized.jobType,
    normalized.shotName, normalized.renderVersion, normalized.priority,
    normalized.submittedAt, normalized.submittedBy, normalized.submittedUser,
    normalized.payloadJson, sourceJobId, expectedRevision, requestId,
    scope.directory, scope.prefix, fingerprint, groupId,
    ...(schedule ? [schedule.runId, schedule.workerId, schedule.leaseToken] : []),
  ];
  // This predicate runs in the same atomic batch as insertion, group swap,
  // receipt checkpoint, and old-source deletion. A stale executor cannot pass
  // an earlier HTTP check and then mutate jobs after losing its run lease.
  const scheduleGuard = schedule ? `AND EXISTS (
    SELECT 1 FROM schedule_runs sr JOIN group_schedules ss ON ss.id=sr.schedule_id JOIN job_groups sg ON sg.id=sr.group_id
    WHERE sr.id=?19 AND sr.worker_id=?20 AND sr.lease_token=?21 AND sr.lease_expires_at>unixepoch()
      AND sr.status='executing' AND sr.group_id=?18 AND ss.enabled=1 AND ss.deleted_at IS NULL AND sg.deleted_at IS NULL
      AND EXISTS(SELECT 1 FROM schedule_run_jobs sj WHERE sj.run_id=sr.id AND sj.source_job_id=?12
        AND sj.source_revision=?13 AND sj.request_id=?14 AND sj.plan_json IS NOT NULL)
      AND NOT EXISTS(SELECT 1 FROM schedule_run_jobs sj WHERE sj.run_id=sr.id AND sj.plan_json IS NULL)
  )` : "";
  // The version check and insertion are one SQLite statement. Two Managers
  // cannot both pass the check before either one's reservation is visible.
  const results = await env.DB.batch([
    env.DB.prepare(`
      INSERT INTO jobs (
        id, batch_id, project, job_type, shot_name, render_version,
        status, priority, submitted_at, submitted_by, submitted_user,
        updated_at, payload_json
      ) SELECT ?1, ?2, ?3, ?4, ?5, ?6, 'queued', ?7, ?8, ?9, ?10, ${NOW_SQL}, ?11
      FROM jobs AS source
      WHERE source.id = ?12 AND source.status = 'complete' AND source.revision = ?13
        ${scheduleGuard}
        AND (?18 IS NULL OR EXISTS (
          SELECT 1 FROM job_group_members AS member
          JOIN job_groups AS folder ON folder.id = member.group_id
          WHERE member.job_id = source.id AND member.group_id = ?18 AND folder.deleted_at IS NULL
        ))
        AND NOT EXISTS (SELECT 1 FROM jobs
          WHERE json_extract(payload_json, '$.rerender_request_id') = ?14)
        AND NOT EXISTS (SELECT 1 FROM jobs AS version_owner
          WHERE ${RERENDER_SCOPE_SQL} AND version_owner.render_version >= ?6)
        AND (?17 = '' OR NOT EXISTS (SELECT 1 FROM jobs
          WHERE status IN ('queued', 'rendering')
            AND json_extract(payload_json, '$.submission_fingerprint') = ?17))
      ON CONFLICT(id) DO NOTHING
    `).bind(...bindings),
    ...(groupId === null ? [] : [
      env.DB.prepare(`
        INSERT INTO job_group_members (job_id, group_id, added_at)
        SELECT ?1, ?2, ${NOW_SQL} FROM jobs AS child
        JOIN jobs AS source ON source.id = ?3
        JOIN job_group_members AS old_member ON old_member.job_id = source.id
        JOIN job_groups AS folder ON folder.id = old_member.group_id
        WHERE child.id = ?1 AND json_extract(child.payload_json, '$.rerender_request_id') = ?4
          AND source.status = 'complete' AND source.revision = ?5
          AND old_member.group_id = ?2 AND folder.deleted_at IS NULL
      `).bind(normalized.id, groupId, sourceJobId, requestId, expectedRevision),
      env.DB.prepare(`
        UPDATE job_groups SET revision = revision + 1, updated_at = ${NOW_SQL}
        WHERE id = ?1 AND deleted_at IS NULL
          AND EXISTS (SELECT 1 FROM job_group_members WHERE job_id = ?2 AND group_id = ?1)
          AND EXISTS (SELECT 1 FROM jobs AS source
            JOIN job_group_members AS member ON member.job_id = source.id
            WHERE source.id = ?3 AND source.status = 'complete' AND source.revision = ?4 AND member.group_id = ?1)
          AND EXISTS (SELECT 1 FROM jobs WHERE id = ?2
            AND json_extract(payload_json, '$.rerender_request_id') = ?5)
      `).bind(groupId, normalized.id, sourceJobId, expectedRevision, requestId),
      env.DB.prepare(`
        DELETE FROM jobs WHERE id = ?1 AND status = 'complete' AND revision = ?2
          AND EXISTS (SELECT 1 FROM job_group_members WHERE job_id = ?1 AND group_id = ?3)
          AND EXISTS (SELECT 1 FROM job_groups WHERE id = ?3 AND deleted_at IS NULL)
          AND EXISTS (SELECT 1 FROM jobs AS child
            JOIN job_group_members AS member ON member.job_id = child.id
            WHERE child.id = ?4 AND member.group_id = ?3
              AND json_extract(child.payload_json, '$.rerender_request_id') = ?5)
      `).bind(sourceJobId, expectedRevision, groupId, normalized.id, requestId),
      // A failed swap must roll back the child, membership, and source together.
      // CASE is lazy: malformed JSON deliberately aborts only an invalid result.
      env.DB.prepare(`
        SELECT CASE WHEN EXISTS (SELECT 1 FROM jobs WHERE id = ?1
          AND json_extract(payload_json, '$.rerender_request_id') = ?2)
          AND EXISTS (SELECT 1 FROM jobs WHERE id = ?3)
          THEN json('group rerender source was not removed') ELSE 1 END AS verified
      `).bind(normalized.id, requestId, sourceJobId),
    ]),
    ...(schedule ? [env.DB.prepare(`
      UPDATE schedule_run_jobs SET new_job_id=?1,status='queued',
        receipt_json=json_object('created',json('true'),'idempotent_replay',json('false'),
          'job',json((SELECT payload_json FROM jobs WHERE id=?1)),
          'source_deleted',json('true'),'group_id',?2,'group_member',json('true'))
      WHERE run_id=?3 AND source_job_id=?4 AND request_id=?5 AND receipt_json IS NULL
        AND EXISTS(SELECT 1 FROM jobs WHERE id=?1 AND json_extract(payload_json,'$.rerender_request_id')=?5)
        AND NOT EXISTS(SELECT 1 FROM jobs WHERE id=?4)
        AND EXISTS(SELECT 1 FROM schedule_runs sr JOIN group_schedules ss ON ss.id=sr.schedule_id JOIN job_groups sg ON sg.id=sr.group_id
          WHERE sr.id=?3 AND sr.worker_id=?6 AND sr.lease_token=?7 AND sr.lease_expires_at>unixepoch()
            AND sr.status='executing' AND sr.group_id=?2 AND ss.enabled=1 AND ss.deleted_at IS NULL AND sg.deleted_at IS NULL)
    `).bind(normalized.id, groupId, schedule.runId, sourceJobId, requestId, schedule.workerId, schedule.leaseToken),
    env.DB.prepare(`SELECT CASE WHEN EXISTS(SELECT 1 FROM jobs WHERE id=?1 AND json_extract(payload_json,'$.rerender_request_id')=?2)
      AND NOT EXISTS(SELECT 1 FROM schedule_run_jobs WHERE run_id=?3 AND source_job_id=?4 AND new_job_id=?1 AND receipt_json IS NOT NULL)
      THEN json('scheduled rerender receipt was not checkpointed') ELSE 1 END AS verified`)
      .bind(normalized.id, requestId, schedule.runId, sourceJobId)] : []),
    env.DB.prepare(`
      INSERT INTO job_events (job_id, event_type, created_at, details_json)
      SELECT ?1, 'rerender_submitted', ${NOW_SQL},
        json_object('rerendered_from_job_id', ?2, 'request_id', ?3)
      WHERE EXISTS (SELECT 1 FROM jobs WHERE id = ?1
        AND json_extract(payload_json, '$.rerender_request_id') = ?3)
        AND NOT EXISTS (SELECT 1 FROM job_events
          WHERE job_id = ?1 AND event_type = 'rerender_submitted')
    `).bind(normalized.id, sourceJobId, requestId),
  ]);
  if ((results[0]?.meta.changes ?? 0) > 0) {
    const row = await getJobRow(env, normalized.id);
    return { created: true, row, payload: runtimePayload(row, []),
      sourceDeleted: groupId !== null, groupId, groupMember: groupId !== null };
  }
  const raced = await priorRequest();
  if (raced) return replay(raced);
  if (schedule) {
    const live = await env.DB.prepare(`SELECT 1 AS ok FROM schedule_runs sr JOIN group_schedules ss ON ss.id=sr.schedule_id JOIN job_groups sg ON sg.id=sr.group_id
      WHERE sr.id=?1 AND sr.worker_id=?2 AND sr.lease_token=?3 AND sr.lease_expires_at>unixepoch()
        AND sr.status='executing' AND ss.enabled=1 AND ss.deleted_at IS NULL AND sg.deleted_at IS NULL`)
      .bind(schedule.runId, schedule.workerId, schedule.leaseToken).first();
    if (!live) throw new HttpError(409, "schedule_lease_lost", "This scheduled run lease expired, was replaced, or was canceled.");
    const incomplete = await env.DB.prepare("SELECT 1 AS missing FROM schedule_run_jobs WHERE run_id=?1 AND plan_json IS NULL LIMIT 1").bind(schedule.runId).first();
    if (incomplete) throw new HttpError(409, "schedule_plans_incomplete", "Save every source plan before submitting the first job.");
  }
  const currentSource = await getJobRow(env, sourceJobId);
  if (currentSource.status !== "complete" || currentSource.revision !== expectedRevision) {
    throw new HttpError(409, "job_state_changed", "The source job changed before the rerender could be submitted.");
  }
  if (!await sourceMembershipIsCurrent()) {
    throw new HttpError(409, "group_membership_changed", "The source job moved or its group was dissolved before submission. Refresh the group.");
  }
  const maximum = await env.DB.prepare(`
    SELECT MAX(version_owner.render_version) AS version FROM jobs AS version_owner
    WHERE ${RERENDER_SCOPE_SQL}
  `).bind(...bindings.slice(0, 16)).first<{ version: number | null }>();
  if (maximum?.version !== null && maximum?.version !== undefined && maximum.version >= normalized.renderVersion) {
    throw new HttpError(409, "render_version_conflict", "Another job already reserved this render version. Choose the next version.",
      { next_render_version: maximum.version + 1 });
  }
  throw new HttpError(409, "rerender_conflict", "The rerender ID or fingerprint is already in use. Refresh and try again.");
}

export async function resubmitJob(
  env: Env,
  sourceJobId: string,
  data: JsonRecord,
): Promise<{ created: boolean; row: JobRow; payload: JsonRecord }> {
  const requestId = safeIdentifier(
    requiredString(data, "request_id", 128),
    "request_id",
  );
  const prior = await env.DB.prepare(
    `SELECT * FROM jobs
     WHERE resubmit_request_id = ?1 AND resubmitted_from_job_id = ?2`,
  )
    .bind(requestId, sourceJobId)
    .first<JobRow>();
  if (prior) {
    return {
      created: false,
      row: prior,
      payload: runtimePayload(prior, await blacklistForJob(env, prior.id)),
    };
  }
  const source = await getJobRow(env, sourceJobId);
  if (source.status === "rendering") {
    throw new HttpError(
      409,
      "job_rendering",
      "A rendering job cannot be resubmitted.",
    );
  }
  const now = new Date();
  const suffix = requestId.replaceAll("-", "").slice(0, 10);
  const submittedAt = now.toISOString();
  const versionText = `v${String(source.render_version ?? 0).padStart(3, "0")}`;
  const newJobId = safeIdentifier(
    `${source.shot_name}_${versionText}_${compactTimestamp(now)}_${suffix}`,
    "generated job_id",
  );
  const submittedBy = optionalString(data, "submitted_by", 220) ?? "FARM-MANAGER";
  const submittedUser = optionalString(data, "submitted_user", 220) ?? "manager";
  const storedPayload = parseStoredRecord(source.payload_json);
  if (!storedPayload) {
    throw new Error(`Job ${sourceJobId} has no stored payload`);
  }
  const payload: JsonRecord = {
    ...storedPayload,
    job_id: newJobId,
    batch_id: `${source.project}_manager_resubmit_${compactTimestamp(now)}_${suffix}`,
    status: "queued",
    submitted_utc: submittedAt,
    submitted_by: submittedBy,
    submitted_user: submittedUser,
    resubmitted_from_job_id: sourceJobId,
    resubmitted_utc: submittedAt,
    resubmitted_by: submittedBy,
    resubmitted_user: submittedUser,
    attempt: 0,
    worker: null,
    claimed_utc: null,
    render_started_utc: null,
    render_finished_utc: null,
    result: null,
    last_failure: null,
    blacklisted_workers: [],
    overwrite_existing_mp4: true,
    overwrite_existing_exr: true,
  };
  const normalized = normalizeJobPayload(payload);

  const results = await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO jobs (
         id, batch_id, project, job_type, shot_name, render_version,
       status, priority, submitted_at, submitted_by, submitted_user,
         updated_at, payload_json, resubmitted_from_job_id,
         resubmit_request_id
       )
       SELECT ?1, ?2, ?3, ?4, ?5, ?6,
              'queued', ?7, ?8, ?9, ?10,
              ${NOW_SQL}, ?11, ?12, ?13
       FROM jobs AS source
       WHERE source.id = ?12 AND source.status != 'rendering'`,
    ).bind(
      normalized.id,
      normalized.batchId,
      normalized.project,
      normalized.jobType,
      normalized.shotName,
      normalized.renderVersion,
      normalized.priority,
      normalized.submittedAt,
      normalized.submittedBy,
      normalized.submittedUser,
      normalized.payloadJson,
      sourceJobId,
      requestId,
    ),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, details_json
       )
       SELECT ?1, 'resubmitted', ${NOW_SQL},
              json_object('resubmitted_from_job_id', ?2)
       WHERE EXISTS (SELECT 1 FROM jobs WHERE id = ?1)`,
    ).bind(newJobId, sourceJobId),
    env.DB.prepare(
      `UPDATE jobs
       SET status = 'canceled', updated_at = ${NOW_SQL}, revision = revision + 1
       WHERE id = ?1 AND status = 'queued'`,
    ).bind(sourceJobId),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, details_json
       )
       SELECT ?1, 'superseded', ${NOW_SQL}, json_object('replacement_job_id', ?2)
       WHERE EXISTS (SELECT 1 FROM jobs WHERE id = ?2)`,
    ).bind(sourceJobId, newJobId),
  ]);
  if ((results[0]?.meta.changes ?? 0) === 0) {
    throw new HttpError(
      409,
      "resubmit_race",
      "The source job began rendering before it could be resubmitted.",
    );
  }
  const row = await getJobRow(env, newJobId);
  return { created: true, row, payload: runtimePayload(row, []) };
}

function storedResubmissionSource(row: JobRow): string | null {
  const payload = parseStoredRecord(row.payload_json);
  const value = payload?.resubmitted_from_job_id;
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

export async function replaceJob(
  env: Env,
  sourceJobId: string,
  replacementPayload: JsonRecord,
): Promise<{
  created: boolean;
  sourceDeleted: boolean;
  row: JobRow;
  payload: JsonRecord;
}> {
  let normalized = normalizeJobPayload(replacementPayload);
  if (normalized.id === sourceJobId) {
    throw new HttpError(
      400,
      "invalid_replacement",
      "The replacement job_id must differ from the source job_id.",
    );
  }
  if (normalized.resubmittedFromJobId !== sourceJobId) {
    throw new HttpError(
      400,
      "invalid_replacement",
      "resubmitted_from_job_id must match the source job_id in the URL.",
    );
  }

  const existing = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?1")
    .bind(normalized.id)
    .first<JobRow>();
  if (existing && storedResubmissionSource(existing) !== sourceJobId) {
    throw new HttpError(
      409,
      "replacement_conflict",
      `Job ${normalized.id} already exists and is not a replacement for ${sourceJobId}.`,
    );
  }
  const replacementPolicy = normalized.payload.requires_vram_plus;
  if (existing && typeof replacementPolicy === "boolean") {
    checkReplayVramPlus(replacementPolicy, existing);
  }

  const source = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?1")
    .bind(sourceJobId)
    .first<JobRow>();
  if (!source) {
    if (existing) {
      return {
        created: false,
        sourceDeleted: true,
        row: existing,
        payload: runtimePayload(
          existing,
          await blacklistForJob(env, existing.id),
        ),
      };
    }
    throw new HttpError(
      404,
      "job_not_found",
      `Job ${sourceJobId} was not found.`,
    );
  }
  if (source.status === "rendering") {
    throw new HttpError(
      409,
      "job_rendering",
      "A rendering job cannot be replaced or deleted.",
    );
  }
  // An omitted flag inherits the source policy. Explicit false is only
  // unrestricted when the replacement has no enabled VRAMPlus override.
  if (normalized.payload.requires_vram_plus === undefined &&
      requiresVramPlus(parseStoredRecord(source.payload_json))) {
    normalized = normalizeJobPayload({ ...replacementPayload, requires_vram_plus: true });
  }

  if (existing) {
    const deleted = await env.DB.prepare(
      `DELETE FROM jobs
       WHERE id = ?1 AND status != 'rendering'
         AND EXISTS (
           SELECT 1 FROM jobs AS replacement
           WHERE replacement.id = ?2
             AND json_extract(
               replacement.payload_json,
               '$.resubmitted_from_job_id'
             ) = ?1
         )`,
    )
      .bind(sourceJobId, existing.id)
      .run();
    if ((deleted.meta.changes ?? 0) === 0) {
      throw new HttpError(
        409,
        "replace_race",
        "The source job changed before it could be deleted.",
      );
    }
    const row = await getJobRow(env, existing.id);
    return {
      created: false,
      sourceDeleted: true,
      row,
      payload: runtimePayload(row, await blacklistForJob(env, row.id)),
    };
  }

  const results = await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO jobs (
         id, batch_id, project, job_type, shot_name, render_version,
         status, priority, submitted_at, submitted_by, submitted_user,
         updated_at, payload_json, resubmitted_from_job_id
       )
       SELECT ?1, ?2, ?3, ?4, ?5, ?6,
              'queued', ?7, ?8, ?9, ?10,
              ${NOW_SQL}, ?11, ?12
       FROM jobs AS source
       WHERE source.id = ?12 AND source.status != 'rendering'`,
    ).bind(
      normalized.id,
      normalized.batchId,
      normalized.project,
      normalized.jobType,
      normalized.shotName,
      normalized.renderVersion,
      normalized.priority,
      normalized.submittedAt,
      normalized.submittedBy,
      normalized.submittedUser,
      normalized.payloadJson,
      sourceJobId,
    ),
    env.DB.prepare(
      `INSERT INTO job_events (
         job_id, event_type, created_at, details_json
       )
       SELECT ?1, 'resubmitted_replacement', ${NOW_SQL},
              json_object('replaced_job_id', ?2)
       WHERE EXISTS (SELECT 1 FROM jobs WHERE id = ?1)`,
    ).bind(normalized.id, sourceJobId),
    env.DB.prepare(
      `DELETE FROM jobs
       WHERE id = ?1 AND status != 'rendering'
         AND EXISTS (
           SELECT 1 FROM jobs AS replacement
           WHERE replacement.id = ?2
             AND json_extract(
               replacement.payload_json,
               '$.resubmitted_from_job_id'
             ) = ?1
         )`,
    ).bind(sourceJobId, normalized.id),
  ]);
  if ((results[0]?.meta.changes ?? 0) === 0) {
    throw new HttpError(
      409,
      "replace_race",
      "The source job began rendering before it could be replaced.",
    );
  }
  if ((results[results.length - 1]?.meta.changes ?? 0) === 0) {
    throw new Error(
      `Replacement ${normalized.id} was created but source ${sourceJobId} was not deleted`,
    );
  }
  const row = await getJobRow(env, normalized.id);
  return {
    created: true,
    sourceDeleted: true,
    row,
    payload: runtimePayload(row, []),
  };
}

type JobControlAction = "stop" | "requeue";

export async function controlJob(
  env: Env,
  jobId: string,
  action: JobControlAction,
  data: JsonRecord,
): Promise<JsonRecord> {
  const requestId = safeIdentifier(requiredString(data, "request_id", 128), "request_id");
  const expectedAttempt = requiredInteger(data, "expected_attempt", 0, 2147483647);
  const expectedStatus = requiredString(data, "expected_status", 20);
  const allowedStatuses = action === "stop"
    ? new Set(["queued", "rendering"])
    : new Set(["queued", "rendering", "failed", "canceled"]);
  if (!allowedStatuses.has(expectedStatus)) {
    throw new HttpError(409, "job_not_controllable", `Cannot ${action} a ${expectedStatus} job.`);
  }

  async function replay(): Promise<JsonRecord | null> {
    const prior = await env.DB.prepare(
      `SELECT details_json FROM job_events
       WHERE job_id = ?1 AND event_type IN ('manager_stopped', 'manager_requeued')
         AND json_extract(details_json, '$.request_id') = ?2
       ORDER BY id DESC LIMIT 1`,
    ).bind(jobId, requestId).first<{ details_json: string }>();
    if (!prior) return null;
    const details = parseStoredRecord(prior.details_json);
    if (details?.action !== action || details?.expected_attempt !== expectedAttempt ||
        details?.expected_status !== expectedStatus) {
      throw new HttpError(409, "request_id_conflict", "This request_id was already used for a different job action.");
    }
    const detail = await getJob(env, jobId);
    return { ...detail, idempotent_replay: true };
  }

  const prior = await replay();
  if (prior) return prior;
  // Requeue is a new active owner of its existing output target. Preserve the
  // same duplicate-output protection used when a render is first submitted.
  function duplicateCondition(source: string): string {
    return `output_owner.id <> ${source}.id
      AND output_owner.status IN ('queued', 'rendering')
      AND (
        (COALESCE(json_extract(${source}.payload_json, '$.submission_fingerprint'), '') <> ''
          AND json_extract(output_owner.payload_json, '$.submission_fingerprint') =
              json_extract(${source}.payload_json, '$.submission_fingerprint'))
        OR (
          COALESCE(json_extract(${source}.payload_json, '$.publisher_schema_version'), 0) >= 4
          AND (COALESCE(json_extract(${source}.payload_json, '$.output_relative_directory'), '') <> ''
            OR COALESCE(json_extract(${source}.payload_json, '$.output_file_name_format'), '') <> '')
          AND output_owner.project = ${source}.project COLLATE NOCASE
          AND COALESCE(json_extract(output_owner.payload_json, '$.output_relative_directory'), '') =
              COALESCE(json_extract(${source}.payload_json, '$.output_relative_directory'), '') COLLATE NOCASE
          AND COALESCE(json_extract(output_owner.payload_json, '$.output_file_name_format'), '') =
              COALESCE(json_extract(${source}.payload_json, '$.output_file_name_format'), '') COLLATE NOCASE
        )
      )`;
  }
  const queueGuard = (source: string): string => action === "requeue"
    ? ` AND NOT EXISTS (SELECT 1 FROM jobs AS output_owner WHERE ${duplicateCondition(source)})`
    : "";
  // Heartbeats change revision without changing the attempt. Retry those races,
  // but refuse to operate on a different claim or terminal state than selected.
  for (let retry = 0; retry < 3; retry++) {
    const source = await getJobRow(env, jobId);
    if (source.attempt_count !== expectedAttempt || source.status !== expectedStatus) {
      const racedReplay = await replay();
      if (racedReplay) return racedReplay;
      throw new HttpError(409, "job_state_changed", "The job changed since it was selected. Refresh and try again.");
    }
    if (action === "requeue") {
      const conflict = await env.DB.prepare(
        `SELECT output_owner.id FROM jobs AS source, jobs AS output_owner
         WHERE source.id = ?1 AND ${duplicateCondition("source")} LIMIT 1`,
      ).bind(jobId).first<{ id: string }>();
      if (conflict) {
        throw new HttpError(409, "active_output_conflict",
          `Active job ${conflict.id} already owns this render output target.`,
          { conflicting_job_id: conflict.id });
      }
    }
    const reason = action === "stop" ? "Job stopped by manager" : "Job requeued by manager";
    const detailsJson = JSON.stringify({
      schema_version: 1, status: "interrupted", action, request_id: requestId,
      expected_attempt: expectedAttempt, expected_status: expectedStatus, reason,
      blacklist_cleared: action === "requeue",
      cleanup_pending: source.status === "rendering",
      claim_after_unix: source.lease_expires_at,
    });
    const nextStatus = action === "stop" ? "canceled" : "queued";
    const matches = `id = ?1 AND revision = ?2 AND attempt_count = ?3 AND status = ?4${queueGuard("jobs")}`;
    const results = await env.DB.batch([
      // Requeue makes every worker eligible again. Gate this deletion with the
      // same snapshot/output checks as the state transition, and replay receipts
      // before entering the batch so a retry cannot clear a newer blacklist.
      action === "requeue" ? env.DB.prepare(
        `DELETE FROM job_blacklist
         WHERE job_id = ?1 AND EXISTS (SELECT 1 FROM jobs WHERE ${matches})`,
      ).bind(jobId, source.revision, expectedAttempt, expectedStatus) : env.DB.prepare(
        // Stop snapshots the active farm, including a stale current lease owner.
        `INSERT INTO job_blacklist (job_id, worker_id, reason, created_at, attempt_number)
         SELECT source.id, active.worker_id, ?5, ${NOW_SQL}, source.attempt_count
         FROM jobs AS source
         CROSS JOIN (
           SELECT id AS worker_id FROM workers
           WHERE status IN ('waiting', 'rendering')
             AND unixepoch(last_seen_at) >= unixepoch() - 180
           UNION
           SELECT worker_id FROM jobs WHERE id = ?1 AND worker_id IS NOT NULL
         ) AS active
         WHERE source.id = ?1 AND source.revision = ?2
           AND source.attempt_count = ?3 AND source.status = ?4
           ${queueGuard("source")}
         ON CONFLICT(job_id, worker_id) DO UPDATE SET
           reason = excluded.reason, created_at = excluded.created_at,
           attempt_number = excluded.attempt_number`,
      ).bind(jobId, source.revision, expectedAttempt, expectedStatus, reason),
      env.DB.prepare(
        // Claim creates its audit attempt after the atomic lease UPDATE. Upsert
        // here also protects the gap before that later INSERT has completed.
        `INSERT INTO job_attempts
           (job_id, attempt_number, worker_id, lease_token, status, claimed_at, finished_at, result_json)
         SELECT id, attempt_count, worker_id, lease_token, 'released',
                COALESCE(claimed_at, ${NOW_SQL}), ${NOW_SQL}, ?5
         FROM jobs WHERE ${matches} AND status = 'rendering'
           AND worker_id IS NOT NULL AND lease_token IS NOT NULL
         ON CONFLICT(lease_token) DO UPDATE SET
           status = 'released', finished_at = excluded.finished_at, result_json = excluded.result_json
         WHERE job_attempts.status = 'rendering'`,
      ).bind(jobId, source.revision, expectedAttempt, expectedStatus, detailsJson),
      env.DB.prepare(
        `INSERT INTO job_events
           (job_id, event_type, created_at, worker_id, attempt_number, details_json)
         SELECT id, ?5, ${NOW_SQL}, worker_id, attempt_count, ?6
         FROM jobs WHERE ${matches}`,
      ).bind(jobId, source.revision, expectedAttempt, expectedStatus,
        action === "stop" ? "manager_stopped" : "manager_requeued", detailsJson),
      env.DB.prepare(
        `UPDATE jobs
         SET status = ?5, worker_id = NULL, lease_token = NULL, lease_expires_at = NULL,
             claimed_at = CASE WHEN ?5 = 'queued' THEN NULL ELSE claimed_at END,
             render_started_at = CASE WHEN ?5 = 'queued' THEN NULL ELSE render_started_at END,
             render_finished_at = CASE WHEN ?5 = 'canceled' THEN ${NOW_SQL} ELSE NULL END,
             progress = 0, progress_details_json = NULL, result_json = NULL,
             updated_at = ${NOW_SQL}, revision = revision + 1
         WHERE ${matches}`,
      ).bind(jobId, source.revision, expectedAttempt, expectedStatus, nextStatus),
    ]);
    if ((results[results.length - 1]?.meta.changes ?? 0) > 0) {
      return { ...(await getJob(env, jobId)), idempotent_replay: false };
    }
    const racedReplay = await replay();
    if (racedReplay) return racedReplay;
  }
  throw new HttpError(409, "job_state_changed", "The job changed while applying the action. Refresh and try again.");
}

export async function workerStopRequested(
  env: Env,
  workerId: string,
): Promise<boolean> {
  const row = await env.DB.prepare(
    "SELECT stop_requested FROM workers WHERE id = ?1 COLLATE NOCASE",
  )
    .bind(workerId)
    .first<{ stop_requested: number }>();
  return row?.stop_requested === 1;
}

export async function listWorkers(env: Env): Promise<JsonRecord[]> {
  const rows = await env.DB.prepare(
    `SELECT id, display_name, first_seen_at, last_seen_at,
            CASE
              WHEN unixepoch(last_seen_at) < unixepoch() - ${WORKER_STALE_AFTER_SECONDS} THEN 'offline'
              ELSE status
            END AS status,
            current_job_id, stop_requested, stop_requested_at,
            app_version, capabilities_json
     FROM workers
     ORDER BY last_seen_at DESC, id COLLATE NOCASE`,
  ).all<Record<string, unknown>>();
  return rows.results;
}

export async function deleteStaleWorker(
  env: Env,
  workerId: string,
  data: JsonRecord,
): Promise<JsonRecord> {
  const expectedLastSeenAt = data.expected_last_seen_at;
  if (typeof expectedLastSeenAt !== "string" || expectedLastSeenAt.length > 100) {
    throw new HttpError(400, "invalid_field", "expected_last_seen_at must be the worker's last_seen_at string (at most 100 characters).");
  }
  // Recheck freshness and ownership in the DELETE itself: a heartbeat or claim
  // arriving after the manager's last refresh must protect the returning worker.
  // Only its discovery row is removed; job history and blacklists stay intact.
  const removed = await env.DB.prepare(
    `DELETE FROM workers
     WHERE id = ?1 COLLATE NOCASE
       AND last_seen_at = ?2
       AND (status = 'offline' OR unixepoch(last_seen_at) IS NULL
            OR unixepoch(last_seen_at) < unixepoch() - ${WORKER_STALE_AFTER_SECONDS})
       AND NOT EXISTS (
         SELECT 1 FROM jobs
         WHERE worker_id = workers.id COLLATE NOCASE AND status = 'rendering'
           AND (lease_expires_at IS NULL OR lease_expires_at > unixepoch())
       )
     RETURNING id`,
  ).bind(workerId, expectedLastSeenAt).first<{ id: string }>();
  if (removed) {
    return { worker_id: removed.id, removed: true };
  }

  const current = await env.DB.prepare(
    `SELECT last_seen_at,
            (status = 'offline' OR unixepoch(last_seen_at) IS NULL
             OR unixepoch(last_seen_at) < unixepoch() - ${WORKER_STALE_AFTER_SECONDS}) AS stale,
            EXISTS (
              SELECT 1 FROM jobs
              WHERE worker_id = workers.id COLLATE NOCASE AND status = 'rendering'
                AND (lease_expires_at IS NULL OR lease_expires_at > unixepoch())
            ) AS active_job
     FROM workers WHERE id = ?1 COLLATE NOCASE`,
  ).bind(workerId).first<{ last_seen_at: string; stale: number; active_job: number }>();
  if (!current) {
    return { worker_id: workerId, removed: false };
  }
  if (current.last_seen_at !== expectedLastSeenAt) {
    throw new HttpError(409, "worker_state_changed", "The worker checked in since the last refresh. Refresh the worker list and try again.");
  }
  if (!current.stale) {
    throw new HttpError(409, "worker_not_stale", "Only stale workers can be removed from the list.");
  }
  if (current.active_job) {
    throw new HttpError(409, "worker_has_active_job", "The worker still owns an active render lease. Wait for the lease to expire before removing it.");
  }
  throw new HttpError(409, "worker_state_changed", "The worker changed while removing it. Refresh the worker list and try again.");
}

export async function requestWorkerStop(
  env: Env,
  workerId: string,
): Promise<JsonRecord> {
  const result = await env.DB.prepare(
    `UPDATE workers
     SET stop_requested = 1, stop_requested_at = ${NOW_SQL}
     WHERE id = ?1 COLLATE NOCASE
     RETURNING id, stop_requested, stop_requested_at`,
  )
    .bind(workerId)
    .first<Record<string, unknown>>();
  if (!result) {
    throw new HttpError(404, "worker_not_found", `Worker ${workerId} was not found.`);
  }
  return result;
}

export async function acknowledgeWorkerStop(
  env: Env,
  workerId: string,
): Promise<JsonRecord> {
  const result = await env.DB.prepare(
    `UPDATE workers
     SET stop_requested = 0, stop_requested_at = NULL,
         status = 'stopped', current_job_id = NULL, last_seen_at = ${NOW_SQL}
     WHERE id = ?1 COLLATE NOCASE
     RETURNING id, status, stop_requested`,
  )
    .bind(workerId)
    .first<Record<string, unknown>>();
  if (!result) {
    throw new HttpError(404, "worker_not_found", `Worker ${workerId} was not found.`);
  }
  return result;
}
