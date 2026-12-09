import { HttpError, optionalString, requiredInteger, requiredString, requireRecord, safeIdentifier } from "./http";
import { rerenderJob } from "./jobs";
import type { JsonRecord } from "./types";

const NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')";
const ACTIVE = "'pending','executing','submitted','rendering'";
const LEASE_SECONDS = 300;
const CATCHUP_MS = 2 * 60 * 60 * 1000;
export const PACIFIC_TIMEZONE = "America/Los_Angeles";
const pacificClock = new Intl.DateTimeFormat("en-CA", {
  timeZone: PACIFIC_TIMEZONE, year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
});
type Schedule = { id: string; group_id: string; group_name: string; group_job_count: number; enabled: number; draft: number; time_pst: string | null; weekdays_json: string; next_run_at: string | null; revision: number; created_at: string; updated_at: string; deleted_at: string | null; timezone: string };
type Run = { id: string; schedule_id: string; group_id: string; group_name: string; local_date: string; scheduled_for: string; status: string; source_job_count: number; created_at: string; started_at: string | null; submitted_at: string | null; rendered_at: string | null; finished_at: string | null; message: string | null; worker_id: string | null; lease_token: string | null; lease_expires_at: number | null };
type RunJob = { run_id: string; source_job_id: string; source_revision: number; project: string; request_id: string; plan_json: string | null; receipt_json: string | null; new_job_id: string | null; status: string; render_finished_at: string | null; message: string | null };

function identifier(data: JsonRecord, name: string): string { return safeIdentifier(requiredString(data, name, 128), name); }
function days(value: unknown): number[] {
  if (!Array.isArray(value) || !value.length || value.length > 7 || value.some(v => !Number.isInteger(v) || v < 0 || v > 6)) throw new HttpError(400, "invalid_weekdays", "Choose one or more weekdays, numbered Monday 0 through Sunday 6.");
  return [...new Set(value as number[])].sort((a, b) => a - b);
}
function time(value: unknown): string {
  if (typeof value !== "string" || !/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(value)) throw new HttpError(400, "invalid_time", "time must use 24-hour HH:MM in Pacific local time (PST/PDT).");
  return value;
}
type PacificParts = { year: number; month: number; day: number; hour: number; minute: number; second: number };
function pacificParts(instant: Date): PacificParts {
  const parts = pacificClock.formatToParts(instant);
  const part = (type: string): number => Number(parts.find(value => value.type === type)?.value);
  return { year: part("year"), month: part("month"), day: part("day"), hour: part("hour"), minute: part("minute"), second: part("second") };
}
function wallStamp(parts: PacificParts): number { return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second); }
export function pacificOffsetMinutes(instant: Date): number {
  return (wallStamp(pacificParts(instant)) - Math.floor(instant.getTime() / 1000) * 1000) / 60000;
}
export function pacificDate(instant: Date): string {
  const local = pacificParts(instant);
  return new Date(Date.UTC(local.year, local.month - 1, local.day)).toISOString().slice(0, 10);
}
// Resolve named-zone wall clocks independently of the host timezone. Repeated
// fall hours use their first occurrence; missing spring times move forward by
// the transition gap (02:30 becomes 03:30 on that date).
function pacificWallTime(day: Date, clock: string): number {
  const [hour, minute] = clock.split(":").map(Number);
  const wanted = Date.UTC(day.getUTCFullYear(), day.getUTCMonth(), day.getUTCDate(), hour, minute);
  const offsets = new Set([-36, -12, 0, 12, 36].map(hours => pacificOffsetMinutes(new Date(wanted + hours * 3600000))));
  const candidates = [...offsets].map(offset => wanted - offset * 60000).sort((a, b) => a - b);
  const exact = candidates.find(candidate => wallStamp(pacificParts(new Date(candidate))) === wanted);
  if (exact !== undefined) return exact;
  const shifted = candidates.filter(candidate => wallStamp(pacificParts(new Date(candidate))) > wanted)
    .sort((a, b) => wallStamp(pacificParts(new Date(a))) - wallStamp(pacificParts(new Date(b))));
  if (shifted[0] !== undefined) return shifted[0];
  throw new Error("Could not resolve Pacific schedule time");
}
export function nextPacificOccurrence(clock: string, weekdays: number[], after: Date): string {
  const local = pacificParts(after);
  for (let offset = 0; offset < 8; offset++) {
    const day = new Date(Date.UTC(local.year, local.month - 1, local.day + offset));
    if (!weekdays.includes((day.getUTCDay() + 6) % 7)) continue;
    const candidate = pacificWallTime(day, clock);
    if (candidate > after.getTime()) return new Date(candidate).toISOString();
  }
  throw new Error("Could not find next weekly schedule occurrence");
}
export function latestPacificOccurrence(clock: string, weekdays: number[], through: Date): string {
  const local = pacificParts(through);
  for (let offset = 0; offset < 8; offset++) {
    const day = new Date(Date.UTC(local.year, local.month - 1, local.day - offset));
    if (!weekdays.includes((day.getUTCDay() + 6) % 7)) continue;
    const candidate = pacificWallTime(day, clock);
    if (candidate <= through.getTime()) return new Date(candidate).toISOString();
  }
  throw new Error("Could not find latest weekly schedule occurrence");
}

// Retain the internal export name for integrations built against 0.13.0.
export const nextPstOccurrence = nextPacificOccurrence;

export async function normalizePacificSchedules(env: Env, now = new Date()): Promise<void> {
  const legacy = await env.DB.prepare("SELECT * FROM group_schedules WHERE timezone = 'PST' AND deleted_at IS NULL").all<Schedule>();
  for (const row of legacy.results) {
    const next = row.enabled ? nextPacificOccurrence(row.time_pst as string, JSON.parse(row.weekdays_json) as number[], now) : null;
    // Convert once, protecting concurrent edits and cron snapshots. Historical
    // occurrences and active execution leases retain their original records.
    await env.DB.prepare(`UPDATE group_schedules SET timezone=?1,next_run_at=?2,revision=revision+1,updated_at=${NOW}
      WHERE id=?3 AND revision=?4 AND timezone=?5 AND next_run_at IS ?6 AND deleted_at IS NULL`)
      .bind(PACIFIC_TIMEZONE, next, row.id, row.revision, row.timezone, row.next_run_at).run();
  }
}

async function scheduleRow(env: Env, scheduleId: string): Promise<Schedule> {
  await normalizePacificSchedules(env);
  const row = await env.DB.prepare(`SELECT s.*, g.name AS group_name,
    (SELECT count(*) FROM job_group_members m WHERE m.group_id=s.group_id) AS group_job_count
    FROM group_schedules s JOIN job_groups g ON g.id=s.group_id
    WHERE s.id=?1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL`).bind(scheduleId).first<Schedule>();
  if (!row) throw new HttpError(404, "schedule_not_found", "This group schedule was removed or its group no longer exists.");
  return row;
}
async function scheduleDto(env: Env, row: Schedule): Promise<JsonRecord> {
  const last = await env.DB.prepare("SELECT status,message FROM schedule_runs WHERE schedule_id=?1 ORDER BY scheduled_for DESC LIMIT 1").bind(row.id).first<{ status: string; message: string | null }>();
  const dates = await env.DB.prepare("SELECT max(submitted_at) AS submitted,max(rendered_at) AS rendered FROM schedule_runs WHERE schedule_id=?1").bind(row.id).first<{ submitted: string | null; rendered: string | null }>();
  return { schedule_id: row.id, group_id: row.group_id, group_name: row.group_name, group_job_count: row.group_job_count,
    enabled: row.enabled === 1, draft: row.draft === 1, time: row.time_pst, weekdays: JSON.parse(row.weekdays_json), timezone: PACIFIC_TIMEZONE,
    utc_offset_minutes: pacificOffsetMinutes(row.next_run_at ? new Date(row.next_run_at) : new Date()),
    next_run_utc: row.next_run_at, revision: row.revision, created_utc: row.created_at, updated_utc: row.updated_at,
    last_submitted_utc: dates?.submitted ?? null, last_rendered_utc: dates?.rendered ?? null, last_run_status: last?.status ?? null, last_message: last?.message ?? null };
}
export async function listGroupSchedules(env: Env): Promise<JsonRecord[]> {
  await normalizePacificSchedules(env);
  await reconcileScheduleRuns(env);
  const result = await env.DB.prepare(`SELECT s.*,g.name AS group_name,
    (SELECT count(*) FROM job_group_members m WHERE m.group_id=s.group_id) AS group_job_count
    FROM group_schedules s JOIN job_groups g ON g.id=s.group_id
    WHERE s.deleted_at IS NULL AND g.deleted_at IS NULL ORDER BY g.name COLLATE NOCASE`).all<Schedule>();
  return Promise.all(result.results.map(row => scheduleDto(env, row)));
}
export async function enrollGroupSchedule(env: Env, data: JsonRecord): Promise<JsonRecord> {
  await normalizePacificSchedules(env);
  const groupId = identifier(data, "group_id");
  const id = crypto.randomUUID();
  const result = await env.DB.prepare(`INSERT INTO group_schedules(id,group_id,created_at,updated_at,timezone)
    SELECT ?1,id,${NOW},${NOW},'America/Los_Angeles' FROM job_groups WHERE id=?2 AND deleted_at IS NULL
    ON CONFLICT(group_id) DO UPDATE SET deleted_at=NULL,enabled=0,draft=1,time_pst=NULL,weekdays_json='[]',next_run_at=NULL,timezone='America/Los_Angeles',
      revision=group_schedules.revision+1,updated_at=${NOW} WHERE group_schedules.deleted_at IS NOT NULL`).bind(id, groupId).run();
  const row = await env.DB.prepare("SELECT id FROM group_schedules WHERE group_id=?1 AND deleted_at IS NULL").bind(groupId).first<{ id: string }>();
  if (!row) throw new HttpError(404, "group_not_found", "The render group no longer exists.");
  return { created: (result.meta.changes ?? 0) > 0, schedule: await scheduleDto(env, await scheduleRow(env, row.id)) };
}
export async function updateGroupSchedule(env: Env, id: string, data: JsonRecord): Promise<JsonRecord> {
  const row = await scheduleRow(env, id);
  const revision = requiredInteger(data, "expected_revision", 1, Number.MAX_SAFE_INTEGER);
  if (typeof data.enabled !== "boolean") throw new HttpError(400, "invalid_field", "enabled must be true or false.");
  const clock = data.time === undefined ? row.time_pst : time(data.time);
  const weekdays = data.weekdays === undefined ? JSON.parse(row.weekdays_json) as number[] : days(data.weekdays);
  if (data.enabled && (!clock || !weekdays.length)) throw new HttpError(400, "schedule_incomplete", "Choose a time and at least one weekday before submitting.");
  const next = data.enabled ? nextPacificOccurrence(clock as string, weekdays, new Date()) : null;
  const result = await env.DB.batch([
    env.DB.prepare(`UPDATE group_schedules SET enabled=?1,draft=CASE WHEN ?2 IS NULL THEN 1 ELSE 0 END,time_pst=?2,weekdays_json=?3,next_run_at=?4,revision=revision+1,updated_at=${NOW}
      WHERE id=?5 AND revision=?6 AND deleted_at IS NULL AND EXISTS(SELECT 1 FROM job_groups WHERE id=group_id AND deleted_at IS NULL)`)
      .bind(data.enabled ? 1 : 0, clock, JSON.stringify(weekdays), next, id, revision),
    env.DB.prepare(`UPDATE schedule_runs SET status='canceled',finished_at=${NOW},message='Schedule paused',lease_token=NULL,lease_expires_at=NULL
      WHERE schedule_id=?1 AND status IN ('pending','executing') AND EXISTS(SELECT 1 FROM group_schedules WHERE id=?1 AND revision=?2 AND enabled=0)`)
      .bind(id, revision + 1),
  ]);
  if (!(result[0]?.meta.changes)) throw new HttpError(409, "schedule_changed", "The schedule changed in another Manager. Refresh and try again.");
  return scheduleDto(env, await scheduleRow(env, id));
}
export async function deleteGroupSchedule(env: Env, id: string, data: JsonRecord): Promise<JsonRecord> {
  await normalizePacificSchedules(env);
  const revision = requiredInteger(data, "expected_revision", 1, Number.MAX_SAFE_INTEGER);
  const result = await env.DB.batch([
    env.DB.prepare(`UPDATE group_schedules SET deleted_at=${NOW},updated_at=${NOW},enabled=0,next_run_at=NULL,revision=revision+1 WHERE id=?1 AND revision=?2 AND deleted_at IS NULL`).bind(id, revision),
    env.DB.prepare(`UPDATE schedule_runs SET status='canceled',finished_at=${NOW},message='Schedule removed',lease_token=NULL,lease_expires_at=NULL
      WHERE schedule_id=?1 AND status IN ('pending','executing') AND EXISTS(SELECT 1 FROM group_schedules WHERE id=?1 AND deleted_at IS NOT NULL AND revision=?2)`).bind(id, revision + 1),
  ]);
  if (!(result[0]?.meta.changes)) {
    const old = await env.DB.prepare("SELECT deleted_at FROM group_schedules WHERE id=?1").bind(id).first<{ deleted_at: string | null }>();
    if (!old?.deleted_at) throw new HttpError(409, "schedule_changed", "The schedule changed in another Manager. Refresh and try again.");
  }
  return { deleted: Boolean(result[0]?.meta.changes) };
}

// Triggers persist the actual child result before jobs are changed/deleted.
// This aggregate never infers completion from queue submission.
export async function reconcileScheduleRuns(env: Env): Promise<void> {
  await env.DB.batch([
    env.DB.prepare(`UPDATE schedule_runs SET status='canceled',finished_at=${NOW},message='Group or schedule removed or paused',lease_token=NULL,lease_expires_at=NULL
      WHERE status IN ('pending','executing') AND NOT EXISTS(SELECT 1 FROM group_schedules s JOIN job_groups g ON g.id=s.group_id
      WHERE s.id=schedule_runs.schedule_id AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL)`),
    env.DB.prepare(`UPDATE schedule_runs SET
      status=CASE WHEN NOT EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id AND (j.new_job_id IS NULL OR j.status!='complete')) THEN 'complete'
        WHEN EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id AND j.status IN ('failed','canceled')) THEN 'failed'
        WHEN EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id AND j.status='rendering') THEN 'rendering' ELSE 'submitted' END,
      rendered_at=CASE WHEN NOT EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id AND (j.new_job_id IS NULL OR j.status!='complete'))
        THEN (SELECT max(render_finished_at) FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id) ELSE NULL END,
      finished_at=CASE WHEN NOT EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=schedule_runs.id AND (j.new_job_id IS NULL OR j.status NOT IN ('complete','failed','canceled')))
        THEN ${NOW} ELSE NULL END
      WHERE status IN ('submitted','rendering') AND source_job_count>0`),
  ]);
}

export async function tickGroupSchedules(env: Env, now = new Date()): Promise<void> {
  await normalizePacificSchedules(env, now);
  await reconcileScheduleRuns(env);
  await env.DB.prepare(`UPDATE schedule_runs SET status='skipped',finished_at=?1,message='No available scheduling worker within two-hour catch-up window'
    WHERE status='pending' AND scheduled_for<?2`).bind(now.toISOString(), new Date(now.getTime() - CATCHUP_MS).toISOString()).run();
  const due = await env.DB.prepare(`SELECT s.*,g.name AS group_name,0 AS group_job_count FROM group_schedules s JOIN job_groups g ON g.id=s.group_id
    WHERE s.enabled=1 AND s.timezone='America/Los_Angeles' AND s.deleted_at IS NULL AND g.deleted_at IS NULL AND s.next_run_at<=?1 ORDER BY s.next_run_at LIMIT 100`).bind(now.toISOString()).all<Schedule>();
  for (const schedule of due.results) {
    const storedNext = schedule.next_run_at as string;
    // After an outage consider only the most recent due occurrence. This can
    // catch today's run within two hours without replaying earlier missed days.
    const latest = latestPacificOccurrence(schedule.time_pst as string, JSON.parse(schedule.weekdays_json) as number[], now);
    const scheduled = latest > storedNext ? latest : storedNext;
    const localDate = pacificDate(new Date(scheduled));
    const runId = `${schedule.id}_${localDate}`;
    const next = nextPacificOccurrence(schedule.time_pst as string, JSON.parse(schedule.weekdays_json) as number[], now);
    const expired = now.getTime() - Date.parse(scheduled) > CATCHUP_MS;
    const materializationToken = crypto.randomUUID();
    // Transactional guards snapshot exactly this occurrence and group. The
    // uniqueness constraints also protect two concurrent cron/claim calls.
    await env.DB.batch([
      env.DB.prepare(`INSERT INTO schedule_runs(id,schedule_id,group_id,group_name,local_date,scheduled_for,status,source_job_count,created_at,finished_at,message,materialization_token)
        SELECT ?1,s.id,s.group_id,g.name,?2,?3,
          CASE WHEN ?4=1 OR EXISTS(SELECT 1 FROM schedule_runs r WHERE r.group_id=s.group_id AND r.status IN (${ACTIVE}))
            OR NOT EXISTS(SELECT 1 FROM job_group_members m WHERE m.group_id=s.group_id)
            OR EXISTS(SELECT 1 FROM job_group_members m JOIN jobs j ON j.id=m.job_id WHERE m.group_id=s.group_id AND (j.status!='complete' OR j.job_type!='unreal_movie_render_graph'))
            THEN 'skipped' ELSE 'pending' END,
          (SELECT count(*) FROM job_group_members m WHERE m.group_id=s.group_id),?5,
          CASE WHEN ?4=1 THEN ?5 ELSE NULL END,
          CASE WHEN ?4=1 THEN 'Missed time outside two-hour catch-up window' ELSE NULL END,?8
        FROM group_schedules s JOIN job_groups g ON g.id=s.group_id
        WHERE s.id=?6 AND s.revision=?7 AND s.enabled=1 AND s.next_run_at=?9 AND s.deleted_at IS NULL AND g.deleted_at IS NULL
        ON CONFLICT(schedule_id,local_date) DO NOTHING`).bind(runId, localDate, scheduled, expired ? 1 : 0, now.toISOString(), schedule.id, schedule.revision, materializationToken, storedNext),
      env.DB.prepare(`UPDATE schedule_runs SET finished_at=?2,message=COALESCE(message,'Group is empty, busy, failed, or contains unsupported jobs') WHERE id=?1 AND status='skipped'`).bind(runId, now.toISOString()),
      env.DB.prepare(`INSERT INTO schedule_run_jobs(run_id,source_job_id,source_revision,project,request_id)
        SELECT r.id,j.id,j.revision,j.project,r.id || '_' || lower(hex(randomblob(16))) FROM schedule_runs r
        JOIN job_group_members m ON m.group_id=r.group_id JOIN jobs j ON j.id=m.job_id
        WHERE r.id=?1 AND r.status='pending' AND r.materialization_token=?2 ON CONFLICT(run_id,source_job_id) DO NOTHING`).bind(runId, materializationToken),
      env.DB.prepare(`UPDATE group_schedules SET next_run_at=?1 WHERE id=?2 AND revision=?3 AND next_run_at=?4`).bind(next, schedule.id, schedule.revision, storedNext),
    ]);
  }
}

function credentials(data: JsonRecord): { workerId: string; token: string } { return { workerId: identifier(data, "worker_id"), token: identifier(data, "lease_token") }; }
export async function authorizedScheduleRun(env: Env, runId: string, data: JsonRecord): Promise<Run> {
  const auth = credentials(data);
  const run = await env.DB.prepare(`SELECT r.* FROM schedule_runs r JOIN group_schedules s ON s.id=r.schedule_id JOIN job_groups g ON g.id=r.group_id
    WHERE r.id=?1 AND r.worker_id=?2 AND r.lease_token=?3 AND r.lease_expires_at>unixepoch() AND r.status='executing'
      AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL`).bind(runId, auth.workerId, auth.token).first<Run>();
  if (!run) throw new HttpError(409, "schedule_lease_lost", "This scheduled run lease expired, was replaced, or was canceled.");
  return run;
}
async function runJobs(env: Env, runId: string): Promise<RunJob[]> { return (await env.DB.prepare("SELECT * FROM schedule_run_jobs WHERE run_id=?1 ORDER BY source_job_id").bind(runId).all<RunJob>()).results; }
async function runDto(env: Env, run: Run, worker = false): Promise<JsonRecord> {
  const rows = await runJobs(env, run.id);
  const dto: JsonRecord = { run_id: run.id, schedule_id: run.schedule_id, group_id: run.group_id, group_name: run.group_name, status: run.status,
    scheduled_for_utc: run.scheduled_for, started_utc: run.started_at, submitted_utc: run.submitted_at, rendered_utc: run.rendered_at, finished_utc: run.finished_at, message: run.message,
    source_job_count: run.source_job_count, submitted_job_count: rows.filter(j => j.new_job_id).length, completed_job_count: rows.filter(j => j.status === "complete").length,
    failed_job_count: rows.filter(j => ["failed", "canceled"].includes(j.status)).length,
    jobs: rows.map(j => ({ source_job_id: j.source_job_id, project: j.project, request_id: j.request_id, new_job_id: j.new_job_id, status: j.status, render_finished_utc: j.render_finished_at, message: j.message })) };
  if (worker) {
    dto.lease_token = run.lease_token; dto.lease_expires_at = run.lease_expires_at;
    dto.source_jobs = rows.map(j => ({ source_job_id: j.source_job_id, source_revision: j.source_revision, project: j.project, request_id: j.request_id,
      plan: j.plan_json ? JSON.parse(j.plan_json) : null, receipt: j.receipt_json ? JSON.parse(j.receipt_json) : null }));
  }
  return dto;
}
export async function listScheduleRuns(env: Env, scheduleId: string, limit = 50): Promise<JsonRecord[]> {
  await reconcileScheduleRuns(env);
  const rows = await env.DB.prepare("SELECT * FROM schedule_runs WHERE schedule_id=?1 ORDER BY scheduled_for DESC LIMIT ?2").bind(scheduleId, Math.min(Math.max(limit, 1), 100)).all<Run>();
  return Promise.all(rows.results.map(row => runDto(env, row)));
}
export async function getScheduleRun(env: Env, runId: string, data: JsonRecord): Promise<JsonRecord> { return runDto(env, await authorizedScheduleRun(env, runId, data), true); }
export async function claimScheduleRun(env: Env, data: JsonRecord): Promise<JsonRecord> {
  const workerId = identifier(data, "worker_id");
  if (!Array.isArray(data.projects) || !data.projects.length || data.projects.length > 100 || data.projects.some(p => typeof p !== "string" || !p.trim() || p.length > 128)) throw new HttpError(400, "invalid_projects", "projects must list this worker's configured project keys.");
  const projects = JSON.stringify(data.projects.map(p => String(p).toLowerCase()));
  await tickGroupSchedules(env);
  const token = crypto.randomUUID();
  const row = await env.DB.prepare(`UPDATE schedule_runs SET status='executing',worker_id=?1,lease_token=?2,lease_expires_at=unixepoch()+${LEASE_SECONDS},started_at=COALESCE(started_at,${NOW})
    WHERE id=(SELECT r.id FROM schedule_runs r JOIN group_schedules s ON s.id=r.schedule_id JOIN job_groups g ON g.id=r.group_id
      WHERE (r.status='pending' OR (r.status='executing' AND r.lease_expires_at<=unixepoch()))
      AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL
      AND EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=r.id)
      AND NOT EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=r.id AND j.receipt_json IS NULL AND lower(j.project) NOT IN(SELECT value FROM json_each(?3)))
      ORDER BY r.scheduled_for LIMIT 1) RETURNING *`).bind(workerId, token, projects).first<Run>();
  return { run_available: Boolean(row), run: row ? await runDto(env, row, true) : null };
}
export async function heartbeatScheduleRun(env: Env, runId: string, data: JsonRecord): Promise<JsonRecord> {
  const auth = credentials(data);
  await authorizedScheduleRun(env, runId, data);
  const row = await env.DB.prepare(`UPDATE schedule_runs SET lease_expires_at=unixepoch()+${LEASE_SECONDS} WHERE id=?1 AND worker_id=?2 AND lease_token=?3 AND lease_expires_at>unixepoch()
    AND status='executing' AND EXISTS(SELECT 1 FROM group_schedules s JOIN job_groups g ON g.id=s.group_id WHERE s.id=schedule_id AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL) RETURNING lease_expires_at`).bind(runId, auth.workerId, auth.token).first<{ lease_expires_at: number }>();
  if (!row) throw new HttpError(409, "schedule_lease_lost", "Scheduled run lease lost.");
  return row;
}
export async function saveSchedulePlan(env: Env, runId: string, data: JsonRecord): Promise<JsonRecord> {
  await authorizedScheduleRun(env, runId, data);
  const auth = credentials(data), sourceId = identifier(data, "source_job_id");
  const plan = requireRecord(data.plan, "plan");
  const planJson = JSON.stringify(plan);
  if (planJson.length > 1700000) throw new HttpError(413, "plan_too_large", "This saved render plan exceeds the per-job limit.");
  const source = await env.DB.prepare("SELECT * FROM schedule_run_jobs WHERE run_id=?1 AND source_job_id=?2").bind(runId, sourceId).first<RunJob>();
  if (!source || plan.source_job_id !== sourceId || plan.source_revision !== source.source_revision || plan.request_id !== source.request_id) throw new HttpError(409, "schedule_plan_mismatch", "The saved plan must match the occurrence's source, revision, and request ID.");
  requireRecord(plan.source_data, "plan.source_data");
  if (source.plan_json) return { plan: JSON.parse(source.plan_json) };
  const result = await env.DB.prepare(`UPDATE schedule_run_jobs SET plan_json=?1 WHERE run_id=?2 AND source_job_id=?3 AND plan_json IS NULL
    AND EXISTS(SELECT 1 FROM schedule_runs r JOIN group_schedules s ON s.id=r.schedule_id JOIN job_groups g ON g.id=r.group_id
      WHERE r.id=?2 AND r.worker_id=?4 AND r.lease_token=?5 AND r.lease_expires_at>unixepoch() AND r.status='executing' AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL)`).bind(planJson, runId, sourceId, auth.workerId, auth.token).run();
  if (!result.meta.changes) { await authorizedScheduleRun(env, runId, data); }
  const saved = await env.DB.prepare("SELECT plan_json FROM schedule_run_jobs WHERE run_id=?1 AND source_job_id=?2").bind(runId, sourceId).first<{ plan_json: string }>();
  return { plan: JSON.parse(saved?.plan_json ?? planJson) };
}
export async function rerenderScheduleJob(env: Env, runId: string, sourceId: string, data: JsonRecord): Promise<JsonRecord> {
  const run = await authorizedScheduleRun(env, runId, data);
  const auth = credentials(data);
  const source = await env.DB.prepare("SELECT * FROM schedule_run_jobs WHERE run_id=?1 AND source_job_id=?2").bind(runId, sourceId).first<RunJob>();
  if (!source || data.request_id !== source.request_id || data.expected_revision !== source.source_revision || data.replace_source_group_id !== run.group_id) throw new HttpError(409, "schedule_plan_mismatch", "This request does not match the scheduled source plan.");
  if (source.receipt_json) return { ...JSON.parse(source.receipt_json) as JsonRecord, created: false, idempotent_replay: true };
  const result = await rerenderJob(env, sourceId, data, { runId, workerId: auth.workerId, leaseToken: auth.token });
  return { created: result.created, idempotent_replay: !result.created, job: result.payload, source_deleted: result.sourceDeleted, group_id: result.groupId, group_member: result.groupMember };
}
export async function finishScheduleRun(env: Env, runId: string, data: JsonRecord): Promise<JsonRecord> {
  await authorizedScheduleRun(env, runId, data);
  const auth = credentials(data);
  const outcome = requiredString(data, "outcome", 20);
  if (!["submitted", "failed", "skipped"].includes(outcome)) throw new HttpError(400, "invalid_outcome", "outcome must be submitted, failed, or skipped.");
  const message = optionalString(data, "message", 2000);
  const row = await env.DB.prepare(`UPDATE schedule_runs SET status=?1,message=?2,
    submitted_at=CASE WHEN ?1='submitted' THEN ${NOW} ELSE submitted_at END,
    finished_at=CASE WHEN ?1='submitted' THEN NULL ELSE ${NOW} END,lease_token=NULL,lease_expires_at=NULL
    WHERE id=?3 AND worker_id=?4 AND lease_token=?5 AND lease_expires_at>unixepoch() AND status='executing'
      AND (?1!='submitted' OR NOT EXISTS(SELECT 1 FROM schedule_run_jobs j WHERE j.run_id=?3 AND j.receipt_json IS NULL))
      AND EXISTS(SELECT 1 FROM group_schedules s JOIN job_groups g ON g.id=s.group_id WHERE s.id=schedule_id AND s.enabled=1 AND s.deleted_at IS NULL AND g.deleted_at IS NULL)
    RETURNING *`).bind(outcome, message, runId, auth.workerId, auth.token).first<Run>();
  if (!row) { await authorizedScheduleRun(env, runId, data); throw new HttpError(409, "schedule_incomplete", "All source jobs need accepted receipts before marking the group submitted."); }
  await reconcileScheduleRuns(env);
  const fresh = await env.DB.prepare("SELECT * FROM schedule_runs WHERE id=?1").bind(runId).first<Run>();
  return runDto(env, fresh ?? row);
}
