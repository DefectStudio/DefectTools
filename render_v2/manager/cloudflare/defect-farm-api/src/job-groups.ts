import { HttpError, requiredInteger, requiredString, safeIdentifier } from "./http";
import type { JsonRecord } from "./types";

const NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')";
const MAX_GROUP_JOBS = 5000;

interface GroupRow {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
  revision: number;
  creation_json: string;
  creation_nonce: string;
  deleted_at: string | null;
}

interface GroupMemberRow extends GroupRow {
  job_id: string | null;
}

function nameValue(data: JsonRecord): string {
  const name = requiredString(data, "name", 120);
  if (/[\u0000-\u001f\u007f]/.test(name)) {
    throw new HttpError(400, "invalid_field", "The group name cannot contain control characters.");
  }
  return name;
}

function jobIds(data: JsonRecord): string[] {
  const raw = data.job_ids;
  if (!Array.isArray(raw) || !raw.length || raw.length > MAX_GROUP_JOBS) {
    throw new HttpError(400, "invalid_field", `job_ids must contain between 1 and ${MAX_GROUP_JOBS} job IDs.`);
  }
  const ids = raw.map((value: unknown) => {
    if (typeof value !== "string" || !value.trim() || value.trim().length > 220) {
      throw new HttpError(400, "invalid_field", "Every job ID must be a non-empty string of at most 220 characters.");
    }
    return safeIdentifier(value.trim(), "job_id");
  });
  return [...new Set(ids)].sort();
}

function publicGroups(rows: GroupMemberRow[]): JsonRecord[] {
  const groups = new Map<string, JsonRecord>();
  for (const row of rows) {
    let group = groups.get(row.id);
    if (!group) {
      group = {
        group_id: row.id, name: row.name, created_utc: row.created_at,
        updated_utc: row.updated_at, revision: row.revision, job_ids: [],
      };
      groups.set(row.id, group);
    }
    if (row.job_id !== null) (group.job_ids as string[]).push(row.job_id);
  }
  return [...groups.values()];
}

async function readGroupRow(env: Env, id: string): Promise<GroupRow | null> {
  return env.DB.prepare("SELECT * FROM job_groups WHERE id = ?1").bind(id).first<GroupRow>();
}

async function readGroup(env: Env, id: string): Promise<JsonRecord> {
  const rows = await env.DB.prepare(`
    SELECT groups.*, members.job_id FROM job_groups AS groups
    LEFT JOIN job_group_members AS members ON members.group_id = groups.id
    WHERE groups.id = ?1 AND groups.deleted_at IS NULL
    ORDER BY members.job_id
  `).bind(id).all<GroupMemberRow>();
  const group = publicGroups(rows.results)[0];
  if (!group) throw new HttpError(404, "group_not_found", "This render job group no longer exists. Refresh the Manager.");
  return group;
}

export async function listJobGroups(env: Env): Promise<JsonRecord[]> {
  const rows = await env.DB.prepare(`
    SELECT groups.*, members.job_id FROM job_groups AS groups
    LEFT JOIN job_group_members AS members ON members.group_id = groups.id
    WHERE groups.deleted_at IS NULL
    ORDER BY groups.name COLLATE NOCASE, groups.id, members.job_id
  `).all<GroupMemberRow>();
  return publicGroups(rows.results);
}

export async function createJobGroup(
  env: Env, data: JsonRecord,
): Promise<{ created: boolean; group: JsonRecord }> {
  const id = safeIdentifier(requiredString(data, "group_id", 128), "group_id");
  const name = nameValue(data);
  const ids = jobIds(data);
  const idsJson = JSON.stringify(ids);
  const creation = JSON.stringify({ name, job_ids: ids });
  async function replay(existing: GroupRow): Promise<{ created: boolean; group: JsonRecord }> {
    if (existing.deleted_at !== null) {
      throw new HttpError(409, "group_deleted", "This group was dissolved in another Manager. Refresh before grouping again.");
    }
    if (existing.creation_json !== creation) {
      throw new HttpError(409, "group_id_conflict", "This group ID already belongs to a different grouping request.");
    }
    // Replay returns the current folder. It never reclaims jobs moved later.
    return { created: false, group: await readGroup(env, id) };
  }
  const existing = await readGroupRow(env, id);
  if (existing) return replay(existing);
  const nonce = crypto.randomUUID();
  const results = await env.DB.batch([
    env.DB.prepare(`
      INSERT INTO job_groups (id, name, created_at, updated_at, creation_json, creation_nonce)
      SELECT ?1, ?2, ${NOW}, ${NOW}, ?3, ?4
      WHERE NOT EXISTS (
        SELECT 1 FROM json_each(?5) AS requested
        LEFT JOIN jobs ON jobs.id = requested.value WHERE jobs.id IS NULL
      ) ON CONFLICT(id) DO NOTHING
    `).bind(id, name, creation, nonce, idsJson),
    env.DB.prepare(`
      UPDATE job_groups SET revision = revision + 1, updated_at = ${NOW}
      WHERE id IN (SELECT group_id FROM job_group_members WHERE job_id IN (SELECT value FROM json_each(?1)))
        AND deleted_at IS NULL
        AND EXISTS (SELECT 1 FROM job_groups WHERE id = ?2 AND creation_nonce = ?3)
    `).bind(idsJson, id, nonce),
    env.DB.prepare(`
      INSERT INTO job_group_members (job_id, group_id, added_at)
      SELECT requested.value, ?1, ${NOW} FROM json_each(?2) AS requested
      WHERE EXISTS (SELECT 1 FROM job_groups WHERE id = ?1 AND creation_nonce = ?3)
      ON CONFLICT(job_id) DO UPDATE SET group_id = excluded.group_id, added_at = excluded.added_at
    `).bind(id, idsJson, nonce),
  ]);
  if ((results[0]?.meta.changes ?? 0) > 0) return { created: true, group: await readGroup(env, id) };
  const raced = await readGroupRow(env, id);
  if (raced) return replay(raced);
  const missing = await env.DB.prepare(`
    SELECT requested.value AS job_id FROM json_each(?1) AS requested
    LEFT JOIN jobs ON jobs.id = requested.value WHERE jobs.id IS NULL LIMIT 25
  `).bind(idsJson).all<{ job_id: string }>();
  throw new HttpError(409, "jobs_not_found", "Some selected render jobs no longer exist. Refresh before grouping them.",
    { missing_job_ids: missing.results.map(row => row.job_id) });
}

export async function renameJobGroup(env: Env, id: string, data: JsonRecord): Promise<JsonRecord> {
  const name = nameValue(data);
  const revision = requiredInteger(data, "expected_revision", 1, Number.MAX_SAFE_INTEGER);
  const changed = await env.DB.prepare(`
    UPDATE job_groups SET name = ?1, revision = revision + 1, updated_at = ${NOW}
    WHERE id = ?2 AND revision = ?3 AND deleted_at IS NULL RETURNING id
  `).bind(name, id, revision).first<{ id: string }>();
  if (changed) return readGroup(env, id);
  const current = await readGroupRow(env, id);
  if (!current || current.deleted_at !== null) {
    throw new HttpError(404, "group_not_found", "This render job group no longer exists. Refresh the Manager.");
  }
  if (current.revision === revision + 1 && current.name === name) return readGroup(env, id);
  throw new HttpError(409, "group_changed", "This group changed in another Manager. Refresh before renaming it.");
}

export async function dissolveJobGroup(
  env: Env, id: string, data: JsonRecord,
): Promise<{ deleted: boolean }> {
  const revision = requiredInteger(data, "expected_revision", 1, Number.MAX_SAFE_INTEGER);
  const results = await env.DB.batch([
    env.DB.prepare(`
      UPDATE job_groups SET deleted_at = ${NOW}, updated_at = ${NOW}, revision = revision + 1
      WHERE id = ?1 AND revision = ?2 AND deleted_at IS NULL
    `).bind(id, revision),
    env.DB.prepare(`
      DELETE FROM job_group_members WHERE group_id = ?1
        AND EXISTS (SELECT 1 FROM job_groups WHERE id = ?1 AND deleted_at IS NOT NULL)
    `).bind(id),
  ]);
  if ((results[0]?.meta.changes ?? 0) > 0) return { deleted: true };
  const current = await readGroupRow(env, id);
  if (!current || current.deleted_at !== null) return { deleted: false };
  throw new HttpError(409, "group_changed", "This group changed in another Manager. Refresh before dissolving it.");
}

export async function removeJobsFromGroups(env: Env, data: JsonRecord): Promise<{ removed_count: number }> {
  const idsJson = JSON.stringify(jobIds(data));
  const results = await env.DB.batch([
    env.DB.prepare(`
      UPDATE job_groups SET revision = revision + 1, updated_at = ${NOW}
      WHERE id IN (SELECT group_id FROM job_group_members WHERE job_id IN (SELECT value FROM json_each(?1)))
        AND deleted_at IS NULL
    `).bind(idsJson),
    env.DB.prepare("DELETE FROM job_group_members WHERE job_id IN (SELECT value FROM json_each(?1))").bind(idsJson),
  ]);
  return { removed_count: results[1]?.meta.changes ?? 0 };
}
