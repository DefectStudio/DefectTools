import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { mkdir, readFile, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const cache = resolve(process.env.DEFECT_FARM_TEST_CACHE ?? "E:/AICache/RenderFarmManager-StaleWorkerRemoval/backend/tests");
const runtime = process.env.DEFECT_FARM_TEST_RUNTIME;
const require = createRequire(runtime ? resolve(runtime, "package.json") : import.meta.url);
const { build } = require("esbuild");
const { Miniflare, convertV4MiniflareOptions } = require("miniflare");
const source = resolve(dirname(fileURLToPath(import.meta.url)), "..");
await mkdir(cache, { recursive: true });
process.chdir(cache);
const scriptPath = resolve(cache, "dispatcher.mjs");
await build({ entryPoints: [resolve(source, "src/index.ts")], bundle: true, format: "esm", platform: "neutral", outfile: scriptPath });
const tokens = { submit: "test-submit", worker: "test-worker", manager: "test-manager", viewer: "test-viewer" };
const options = {
  modules: true, scriptPath, compatibilityDate: "2026-08-18",
  d1Databases: ["DB"], d1Persist: resolve(cache, `d1-${randomUUID()}`),
  bindings: {
    ENVIRONMENT: "v2-local", API_VERSION: "v1", LEASE_SECONDS: "300",
    SUBMIT_TOKEN: tokens.submit, WORKER_TOKEN: tokens.worker,
    MANAGER_TOKEN: tokens.manager, VIEWER_TOKEN: tokens.viewer,
  },
};
const farm = new Miniflare(convertV4MiniflareOptions ? convertV4MiniflareOptions(options) : options);
let assertions = 0;
function equal(actual, expected, message) { assert.deepEqual(actual, expected, message); assertions++; }
async function request(path, { role = "manager", method = "GET", body, expected = 200 } = {}) {
  const response = await farm.dispatchFetch(`https://farm.test${path}`, {
    method, headers: { Authorization: `Bearer ${tokens[role]}`, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  equal(response.status, expected, `${method} ${path}: ${JSON.stringify(data)}`);
  return data;
}
const workerBody = (worker, extra = {}) => ({ worker_id: worker, app_version: "worker-removal-test", ...extra });
const claim = (worker, project = "empty-project") => request("/api/v1/jobs/claim", {
  role: "worker", method: "POST", body: workerBody(worker, { claim_request_id: randomUUID(), eligible_project_ids: [project] }),
});
const remove = (worker, expectedLastSeenAt, extra = {}) => request(`/api/v1/workers/${encodeURIComponent(worker)}`, {
  method: "DELETE", body: { expected_last_seen_at: expectedLastSeenAt }, ...extra,
});
const submit = (id, project) => request("/api/v1/jobs", { role: "submit", method: "POST", expected: 201, body: {
  schema_version: 1, job_id: id, project, job_type: "unreal_mrq", shot_name: id,
  priority: 50, submitted_utc: new Date().toISOString(), output_directory: `D:/renders/${id}`,
} });

try {
  const db = await farm.getD1Database("DB");
  for (const name of (await readdir(resolve(source, "migrations"))).filter(name => name.endsWith(".sql")).sort()) {
    const sql = await readFile(resolve(source, "migrations", name), "utf8");
    for (const statement of sql.split(/;\s*(?:\r?\n|$)/).map(part => part.trim()).filter(Boolean)) {
      await db.prepare(statement).run();
    }
  }
  const lastSeen = async worker => (await db.prepare("SELECT last_seen_at FROM workers WHERE id = ?1 COLLATE NOCASE").bind(worker).first()).last_seen_at;
  const exists = async worker => Boolean(await db.prepare("SELECT 1 FROM workers WHERE id = ?1 COLLATE NOCASE").bind(worker).first());
  const age = async (worker, timestamp = "2000-01-01T00:00:00Z") => {
    await db.prepare("UPDATE workers SET last_seen_at = ?1 WHERE id = ?2 COLLATE NOCASE").bind(timestamp, worker).run();
    return timestamp;
  };
  const jobTables = async () => {
    const result = {};
    for (const table of ["jobs", "job_attempts", "job_events", "job_blacklist"]) {
      result[table] = (await db.prepare(`SELECT * FROM ${table} ORDER BY 1, 2`).all()).results;
    }
    return result;
  };

  equal((await request("/health")).features.stale_worker_removal, true);
  for (const role of ["viewer", "worker", "submit"]) {
    equal((await remove("GONE", "2000-01-01T00:00:00Z", { role, expected: 403 })).error.code, "forbidden");
  }
  equal((await request("/api/v1/workers/GONE", { method: "DELETE", body: {}, expected: 400 })).error.code, "invalid_field");
  equal((await remove("MISSING", "2000-01-01T00:00:00Z")).removed, false, "Missing rows are safe to retry");

  await submit("historical-job", "history-project");
  const historyClaim = await claim("GONE", "history-project");
  await request("/api/v1/jobs/historical-job/fail", { role: "worker", method: "POST", body: workerBody("GONE", {
    lease_token: historyClaim.lease_token, retryable: true, reason: "Historical render failure",
  }) });
  await claim("OTHER-ACTIVE");
  await request("/api/v1/workers/GONE/stop", { method: "POST", body: {} });
  const oldSeen = await age("GONE");
  const historyBefore = await jobTables();
  const removed = await remove("gone", oldSeen);
  equal(removed.worker_id, "GONE", "Worker IDs are case insensitive");
  equal(removed.removed, true);
  equal(await exists("GONE"), false);
  equal(await exists("OTHER-ACTIVE"), true, "Other worker discovery rows survive");
  equal(await jobTables(), historyBefore, "Removal leaves every job, attempt, event and blacklist intact");
  equal((await remove("GONE", oldSeen)).removed, false, "Lost-response retries succeed without changes");

  await claim("GONE");
  equal(await exists("GONE"), true, "Returning idle workers register normally");
  equal((await db.prepare("SELECT stop_requested FROM workers WHERE id = 'GONE'").first()).stop_requested, 0, "An old stop flag does not stop the returning registration");
  equal((await remove("GONE", oldSeen, { expected: 409 })).error.code, "worker_state_changed", "A stale menu snapshot cannot delete a new registration");
  equal((await remove("GONE", await lastSeen("GONE"), { expected: 409 })).error.code, "worker_not_stale", "Fresh workers are protected server side");
  await age("GONE", "2001-01-01T00:00:00Z");
  equal((await remove("GONE", oldSeen, { expected: 409 })).error.code, "worker_state_changed", "Changed check-ins are protected even when both snapshots are stale");

  await submit("active-job", "active-project");
  const active = await claim("ACTIVE-OWNER", "active-project");
  const activeSeen = await age("ACTIVE-OWNER");
  const activeBefore = await jobTables();
  equal((await remove("ACTIVE-OWNER", activeSeen, { expected: 409 })).error.code, "worker_has_active_job", "A stale table row cannot hide an unexpired render lease");
  equal(await jobTables(), activeBefore);
  equal(await exists("ACTIVE-OWNER"), true);
  await db.prepare("UPDATE jobs SET lease_expires_at = unixepoch() - 1 WHERE id = 'active-job'").run();
  const expiredBefore = await jobTables();
  equal((await remove("ACTIVE-OWNER", activeSeen)).removed, true, "Expired leases do not retain obsolete discovery rows");
  equal(await jobTables(), expiredBefore, "Removal does not expire or requeue jobs as a side effect");
  await request("/api/v1/jobs/active-job/heartbeat", { role: "worker", method: "POST", body: workerBody("ACTIVE-OWNER", { lease_token: active.lease_token }) });
  equal(await exists("ACTIVE-OWNER"), true, "A returning render heartbeat restores its discovery row");

  await claim("INVALID-TIMESTAMP");
  equal((await remove("INVALID-TIMESTAMP", await age("INVALID-TIMESTAMP", "invalid-timestamp"))).removed, true, "Unknown-age red rows can be removed");
  await claim("EMPTY-TIMESTAMP");
  equal((await remove("EMPTY-TIMESTAMP", await age("EMPTY-TIMESTAMP", ""))).removed, true, "An empty stored check-in is still removable");
  await claim("OFFLINE");
  await db.prepare("UPDATE workers SET status = 'offline' WHERE id = 'OFFLINE'").run();
  equal((await remove("OFFLINE", await lastSeen("OFFLINE"))).removed, true, "Explicit offline status follows the manager's stale definition");
  await claim("BOUNDARY");
  await db.prepare("UPDATE workers SET last_seen_at = strftime('%Y-%m-%dT%H:%M:%fZ','now','-179 seconds') WHERE id = 'BOUNDARY'").run();
  equal((await remove("BOUNDARY", await lastSeen("BOUNDARY"), { expected: 409 })).error.code, "worker_not_stale");
  await db.prepare("UPDATE workers SET last_seen_at = strftime('%Y-%m-%dT%H:%M:%fZ','now','-181 seconds') WHERE id = 'BOUNDARY'").run();
  equal((await remove("BOUNDARY", await lastSeen("BOUNDARY"))).removed, true);
  equal((await request("/api/v1/workers")).workers.some(worker => worker.id === "OTHER-ACTIVE"), true);
  console.log(`Worker removal integration passed (${assertions} assertions).`);
} finally {
  await farm.dispose();
}
