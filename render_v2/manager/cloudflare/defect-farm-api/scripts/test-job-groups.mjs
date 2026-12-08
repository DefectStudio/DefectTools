import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { mkdir, readFile, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const cache = resolve(process.env.DEFECT_FARM_TEST_CACHE ?? "E:/AICache/RenderFarm-JobGroup-Tests/backend");
const runtime = process.env.DEFECT_FARM_TEST_RUNTIME;
const require = createRequire(runtime ? resolve(runtime, "package.json") : import.meta.url);
const { build } = require("esbuild");
const { Miniflare, convertV4MiniflareOptions } = require("miniflare");
const sourceRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
await mkdir(cache, { recursive: true });
process.chdir(cache);
const scriptPath = resolve(cache, "dispatcher.mjs");
await build({ entryPoints: [resolve(sourceRoot, "src/index.ts")], bundle: true, format: "esm", platform: "neutral", outfile: scriptPath });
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
  equal(Array.isArray(expected) ? expected.includes(response.status) : response.status,
    Array.isArray(expected) ? true : expected, `${method} ${path}: ${JSON.stringify(data)}`);
  return data;
}
const base = "/api/v1/job-groups";
const list = async () => (await request(base)).groups;
const get = async id => (await list()).find(group => group.group_id === id);
const create = (id, name, jobIds, expected = 201) => request(base,
  { method: "POST", body: { group_id: id, name, job_ids: jobIds }, expected });
const rename = (id, name, revision, expected = 200) => request(`${base}/${id}`,
  { method: "PUT", body: { name, expected_revision: revision }, expected });
const dissolve = (id, revision, expected = 200) => request(`${base}/${id}`,
  { method: "DELETE", body: { expected_revision: revision }, expected });
const remove = ids => request(`${base}/remove-jobs`, { method: "POST", body: { job_ids: ids } });

try {
  const db = await farm.getD1Database("DB");
  for (const migration of (await readdir(resolve(sourceRoot, "migrations"))).filter(name => name.endsWith(".sql")).sort()) {
    const sql = await readFile(resolve(sourceRoot, "migrations", migration), "utf8");
    for (const statement of sql.split(/;\s*(?:\r?\n|$)/).map(part => part.trim()).filter(Boolean)) await db.prepare(statement).run();
  }
  equal((await request("/health")).features.job_groups, true);
  for (const id of ["a", "b", "c", "d", "e", "f"]) {
    await request("/api/v1/jobs", { method: "POST", expected: 201, body: {
      schema_version: 1, job_id: id, project: id === "c" ? "other-show" : "pvplaunch",
      job_type: "unreal_movie_render_graph", shot_name: `SHOT_${id}`, render_version: 1,
      priority: 50, submitted_utc: "2026-12-08T00:00:00Z", outputs: { mp4: true, hero: true },
    } });
  }
  await db.prepare("UPDATE jobs SET status='rendering', worker_id='active-worker', lease_token='keep-this-lease', lease_expires_at=9999999999, attempt_count=2, progress=42, revision=7 WHERE id='a'").run();
  await db.prepare("UPDATE jobs SET status='complete', result_json='{\"success\":true}', progress=100 WHERE id='b'").run();
  const jobsBefore = (await db.prepare("SELECT * FROM jobs ORDER BY id").all()).results;
  equal(await list(), []);
  for (const role of ["viewer", "worker"]) equal((await request(base, { role })).groups, []);
  await request(base, { role: "submit", expected: 403 });
  for (const role of ["viewer", "worker", "submit"]) {
    await request(base, { role, method: "POST", body: { group_id: "forbidden", name: "No", job_ids: ["a"] }, expected: 403 });
  }
  await create("blank", " ", ["a"], 400);
  await create("long", "x".repeat(121), ["a"], 400);
  await create("control", "line\nbreak", ["a"], 400);
  await create("empty", "Empty", [], 400);
  await create("bad/id", "Invalid", ["a"], 400);
  const missing = await create("missing", "Missing jobs", ["a", "not-a-job"], 409);
  equal(missing.error.code, "jobs_not_found");
  equal(await list(), [], "A stale selection must not create a partial folder");

  const first = await create("first", " Nightly pass ", ["c", "a", "b", "a"]);
  equal(first.group.name, "Nightly pass");
  equal(first.group.job_ids, ["a", "b", "c"]);
  equal(first.group.revision, 1);
  equal((await request(base, { role: "viewer" })).groups[0], first.group, "Every Manager/viewer sees the shared folder");
  equal((await create("first", "Nightly pass", ["b", "c", "a"], 200)).idempotent_replay, true);
  await create("first", "Different name", ["a", "b", "c"], 409);
  await create("first", "Nightly pass", ["a"], 409);
  const beforeRejectedMove = await list();
  await create("missing-after-group", "Invalid regroup", ["a", "missing-job"], 409);
  equal(await list(), beforeRejectedMove, "A failed regroup cannot remove any existing membership");

  const second = await create("second", "Other folder", ["a", "d"]);
  equal(second.group.job_ids, ["a", "d"]);
  const firstAfterMove = await get("first");
  equal(firstAfterMove.job_ids, ["b", "c"]);
  equal(firstAfterMove.revision, first.group.revision + 1);
  const replay = await create("first", "Nightly pass", ["a", "b", "c"], 200);
  equal(replay.group.job_ids, ["b", "c"], "An HTTP retry must not reclaim jobs regrouped by another Manager");
  await rename("first", "Stale rename", first.group.revision, 409);
  const renamed = (await rename("first", "Renamed folder", firstAfterMove.revision)).group;
  equal(renamed.name, "Renamed folder");
  equal((await rename("first", "Renamed folder", firstAfterMove.revision)).group.revision, renamed.revision);
  equal((await create("first", "Nightly pass", ["a", "b", "c"], 200)).group.name, "Renamed folder");
  const racingNames = await Promise.all([
    rename("first", "Name A", renamed.revision, [200, 409]),
    rename("first", "Name B", renamed.revision, [200, 409]),
  ]);
  equal(racingNames.filter(result => result.ok).length, 1);
  equal(racingNames.filter(result => result.error?.code === "group_changed").length, 1);

  equal((await remove(["a", "b"])).removed_count, 2);
  equal((await get("first")).job_ids, ["c"]);
  equal((await get("second")).job_ids, ["d"]);
  const groupsAfterRemove = await list();
  equal((await remove(["a", "b"])).removed_count, 0);
  equal(await list(), groupsAfterRemove, "A repeated removal does not bump group revisions");
  await dissolve("first", 1, 409);
  equal((await dissolve("first", (await get("first")).revision)).deleted, true);
  equal(await get("first"), undefined);
  equal((await dissolve("first", 1)).idempotent_replay, true);
  equal((await create("first", "Nightly pass", ["a", "b", "c"], 409)).error.code, "group_deleted");

  const concurrentGroups = await Promise.all([
    create("race-a", "Concurrent A", ["e", "f"]), create("race-b", "Concurrent B", ["e", "f"]),
  ]);
  equal(concurrentGroups.filter(result => result.created).length, 2);
  const memberships = await db.prepare("SELECT job_id, COUNT(*) AS count FROM job_group_members GROUP BY job_id").all();
  equal(memberships.results.every(row => row.count === 1), true, "A job cannot belong to two folders");
  equal((await get("race-a")).job_ids.length + (await get("race-b")).job_ids.length, 2);
  const sameRequest = await Promise.all([
    create("same-operation", "One operation", ["e", "f"], [200, 201]),
    create("same-operation", "One operation", ["e", "f"], [200, 201]),
  ]);
  equal(sameRequest.filter(result => result.created).length, 1);
  equal((await get("same-operation")).job_ids, ["e", "f"]);
  equal((await db.prepare("SELECT * FROM jobs ORDER BY id").all()).results, jobsBefore,
    "Grouping/regrouping/renaming/dissolving must preserve all render data, live leases, and completion results");

  for (const method of ["PUT", "DELETE"]) for (const role of ["viewer", "worker", "submit"]) {
    await request(`${base}/second`, { method, role, body: { name: "No", expected_revision: 1 }, expected: 403 });
  }
  await request(`${base}/remove-jobs`, { method: "POST", role: "viewer", body: { job_ids: ["d"] }, expected: 403 });
  await rename("does-not-exist", "Missing", 1, 404);
  equal((await dissolve("does-not-exist", 1)).deleted, false);
  await request("/api/v1/jobs/d", { method: "DELETE" });
  equal((await get("second")).job_ids, [], "Deleted jobs leave no dangling memberships");
  equal((await db.prepare("SELECT COUNT(*) AS count FROM job_group_members WHERE job_id='d'").first()).count, 0);
  // JSON selections avoid D1's bound-parameter ceiling for larger artist selections.
  const bulkIds = Array.from({ length: 120 }, (_, index) => `bulk-${String(index).padStart(3, "0")}`);
  await db.batch(bulkIds.map(id => db.prepare(`
    INSERT INTO jobs (id, project, job_type, shot_name, status, priority, submitted_at, updated_at, payload_json)
    VALUES (?1, 'bulk-show', 'test', ?1, 'queued', 50, '2026-12-08T00:00:00Z', '2026-12-08T00:00:00Z', ?2)
  `).bind(id, JSON.stringify({ job_id: id }))));
  const bulk = await create("bulk-folder", "Large selection", bulkIds);
  equal(bulk.group.job_ids.length, 120);
  equal((await remove(bulkIds.slice(0, 60))).removed_count, 60);
  equal((await get("bulk-folder")).job_ids.length, 60);
  await dissolve("bulk-folder", (await get("bulk-folder")).revision);
  equal((await db.prepare("SELECT COUNT(*) AS count FROM jobs WHERE project='bulk-show'").first()).count, 120);
  console.log(`Shared job group API tests passed: ${assertions} assertions.`);
} finally {
  await farm.dispose();
}
