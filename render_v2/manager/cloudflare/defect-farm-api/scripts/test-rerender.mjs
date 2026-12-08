import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { mkdir, readFile, readdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const cache = resolve(process.env.DEFECT_FARM_TEST_CACHE ?? "E:/AICache/RenderFarm-NextVersion-Tests/backend");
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
  equal(Array.isArray(expected) ? expected.includes(response.status) : response.status, Array.isArray(expected) ? true : expected,
    `${method} ${path}: ${JSON.stringify(data)}`);
  return data;
}
function job(id, version, extra = {}) {
  const stem = `EVO_000_0010_beauty_v${String(version).padStart(3, "0")}`;
  return {
    schema_version: 1, publisher_schema_version: 4, job_id: id, batch_id: "original-batch",
    job_type: "unreal_movie_render_graph", project: "pvplaunch", shot_name: "EVO_000_0010",
    render_version: version, priority: 50, submitted_utc: new Date().toISOString(),
    level: "/Game/Main.Main", sequence: "/Game/EVO_000_0010.EVO_000_0010",
    render_config: "/Game/MRG_beauty.MRG_beauty", config_mode: "graph",
    frame_start: 0, frame_end: 100, frame_count: 100, sync_policy: "latest",
    output_relative_directory: "sequences/EVO/EVO_000_0010/lite/unreal/_output",
    output_directory: "K:/Defect Dropbox/defect/pvplaunch/sequences/EVO/EVO_000_0010/lite/unreal/_output",
    output_file_name_format: `${stem}/${stem}.{frame_number}`, mp4_file_name_format: stem,
    outputs: { exr: false, mp4: true, hero: true },
    graph_variable_overrides: { ExrEnable: { enabled: true, value: false }, Mp4Enable: { enabled: true, value: true } },
    submission_fingerprint: `fingerprint-${id}`,
    ...extra,
  };
}
async function submit(payload) {
  return (await request("/api/v1/jobs", { method: "POST", body: payload, expected: 201 })).job;
}
const action = (source, payload, requestId = randomUUID(), extra = {}) => ({ request_id: requestId, expected_revision: source.revision, job: payload, ...extra });
const rerender = (sourceId, body, expected = 201, role = "manager") => request(`/api/v1/jobs/${sourceId}/rerender`, { method: "POST", body, expected, role });

try {
  const db = await farm.getD1Database("DB");
  for (const migration of (await readdir(resolve(sourceRoot, "migrations"))).filter(name => name.endsWith(".sql")).sort()) {
    const sql = await readFile(resolve(sourceRoot, "migrations", migration), "utf8");
    for (const statement of sql.split(/;\s*(?:\r?\n|$)/).map(part => part.trim()).filter(Boolean)) await db.prepare(statement).run();
  }
  equal((await request("/health")).features.next_version_rerender, true);
  await submit(job("source", 15));
  await db.prepare("UPDATE jobs SET status = 'complete', progress = 100, render_finished_at = '2026-12-07T00:00:00Z', result_json = '{\"success\":true}' WHERE id = 'source'").run();
  const source = (await request("/api/v1/jobs/source")).job;
  const sourceBefore = await request("/api/v1/jobs/source");
  const firstBody = action(source, job("rerender-16", 16));
  const first = await rerender("source", firstBody);
  equal(first.job.render_version, 16);
  equal(first.job.status, "queued");
  equal(first.job.attempt, 0);
  equal(first.job.worker, null);
  equal(first.job.progress, 0);
  equal(first.job.result, null);
  equal(first.job.rerendered_from_job_id, "source");
  equal(first.job.rerender_request_id, firstBody.request_id);
  equal(first.job.render_config, source.render_config);
  equal(first.job.outputs, source.outputs);
  equal(first.job.sync_policy, "latest");
  equal(await request("/api/v1/jobs/source"), sourceBefore, "Submitting a rerender cannot alter the completed source or its history");
  equal((await rerender("source", firstBody, 200)).job.job_id, "rerender-16");
  equal((await rerender("source", firstBody, 200)).idempotent_replay, true);
  equal((await request("/api/v1/jobs/rerender-16")).events.filter(event => event.event_type === "rerender_submitted").length, 1);
  const conflict = await rerender("source", action(source, job("collision-16", 16)), 409);
  equal(conflict.error.code, "render_version_conflict");
  equal(conflict.error.details.next_render_version, 17);
  const race = await Promise.all(["race-a", "race-b"].map(id => rerender("source", action(source, job(id, 17)), [201, 409])));
  equal(race.filter(result => result.created).length, 1, "Two Managers cannot reserve the same output version");
  equal(race.filter(result => result.error?.code === "render_version_conflict").length, 1);
  equal((await db.prepare("SELECT count(*) AS count FROM jobs WHERE render_version = 17").first()).count, 1);
  const repeated = action(source, job("same-operation", 18));
  const duplicateRace = await Promise.all([rerender("source", repeated, [201, 200]), rerender("source", repeated, [201, 200])]);
  equal(duplicateRace.filter(result => result.created).length, 1);
  equal(duplicateRace.filter(result => result.idempotent_replay).length, 1);

  // Existing ordinary Unreal jobs participate in reservation, even completed
  // jobs whose Dropbox outputs have not arrived on this Manager yet.
  await submit(job("ordinary-22", 22));
  await db.prepare("UPDATE jobs SET status = 'complete' WHERE id = 'ordinary-22'").run();
  const existing = await rerender("source", action(source, job("late-19", 19)), 409);
  equal(existing.error.details.next_render_version, 23);
  await rerender("source", action(source, job("accepted-23", 23)));
  const otherStem = job("other-stem-source", 1, {
    output_file_name_format: "EVO_000_0010_depth_v001/EVO_000_0010_depth_v001.{frame_number}",
    mp4_file_name_format: "EVO_000_0010_depth_v001", render_config: "/Game/MRG_depth.MRG_depth",
  });
  await submit(otherStem);
  await db.prepare("UPDATE jobs SET status = 'complete' WHERE id = 'other-stem-source'").run();
  const depthSource = (await request("/api/v1/jobs/other-stem-source")).job;
  const depth = await rerender("other-stem-source", action(depthSource, { ...otherStem, job_id: "depth-v2", render_version: 2,
    output_file_name_format: "EVO_000_0010_depth_v002/EVO_000_0010_depth_v002.{frame_number}",
    mp4_file_name_format: "EVO_000_0010_depth_v002", submission_fingerprint: "depth-v2" }));
  equal(depth.job.render_version, 2, "Different render stems version independently");

  for (const role of ["worker", "submit", "viewer"]) await rerender("source", action(source, job(`forbidden-${role}`, 24)), 403, role);
  equal((await rerender("rerender-16", action(first.job, job("queued-source", 24)), 409)).error.code, "job_state_changed");
  equal((await rerender("source", action(source, job("stale-source", 24), randomUUID(), { expected_revision: source.revision + 1 }), 409)).error.code, "job_state_changed");
  equal((await rerender("source", action(source, job("lower-version", 14)), 400)).error.code, "invalid_rerender");
  await rerender("source", action(source, job("wrong-shot", 24, { shot_name: "OTHER" })), 400);
  await rerender("source", action(source, job("wrong-output", 24, { mp4_file_name_format: "OTHER_beauty_v024" })), 400);
  await rerender("source", action(source, job("wrong-version", 24, { mp4_file_name_format: "EVO_000_0010_beauty_v015" })), 400);
  equal((await rerender("source", action(source, job("changed-settings", 24, { render_config: "/Game/WRONG.WRONG" })), 400)).error.code, "rerender_settings_changed");
  equal((await rerender("source", action(source, job("changed-variables", 24, { graph_variable_overrides: { ExrEnable: { enabled: true, value: true } } })), 400)).error.code, "rerender_settings_changed");
  await rerender("source", action(source, job("invalid-refresh", 24, { refresh_sequence_playback_range: false })), 400);
  const metadataRefresh = await rerender("source", action(source, job("metadata-refresh", 24, { refresh_sequence_playback_range: true })));
  equal(metadataRefresh.job.refresh_sequence_playback_range, true);
  await rerender("source", { request_id: randomUUID(), job: job("missing-revision", 24) }, 400);
  await rerender("missing-source", action(source, job("missing-source-job", 24)), 404);
  const crossed = await rerender("other-stem-source", action(depthSource, job("wrong-request-owner", 24), firstBody.request_id), 409);
  equal(crossed.error.code, "request_id_conflict");

  await request("/api/v1/jobs/source", { method: "DELETE" });
  equal((await rerender("source", firstBody, 200)).job.job_id, "rerender-16", "Lost responses replay after source deletion");
  console.log(JSON.stringify({ ok: true, assertions, cache }));
} finally {
  await farm.dispose();
}
