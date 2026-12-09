# Defect Farm Dispatcher

Cloudflare Worker and D1 control plane for Defect's remote Unreal render farm.
The complete render-job JSON, job state, worker leases, blacklists, worker
check-ins, and a bounded final log tail live in D1. Unreal projects and rendered
EXRs/MP4s remain on the existing Dropbox storage.

## Current data flow

1. Unreal submits each complete job JSON directly to the Worker API.
2. D1 is the sole authority for queue order, claims, leases, retries, and final
   state. No Dropbox control package is created.
3. A remote Render Worker claims the full payload over HTTPS and atomically
   materializes it into a private machine-local spool under
   `%LOCALAPPDATA%\DefectStudio\RenderFarm\CloudJobSpool`.
4. Unreal renders to the same worker-local Dropbox show path selected in the
   Render Worker GUI. Large EXRs and MP4s may sync independently without
   delaying job discovery or claims. At the end of each attempt, the worker
   best-effort copies only its small render logs into Dropbox
   `renderFarm/03_RenderComplete` or `renderFarm/04_RenderFailed`; their sync
   state never controls the D1 job.
5. The Farm Render Manager reads and controls jobs and workers through D1.

R2 output delivery is intentionally deferred. Dropbox remains the render-output
transport until that separate migration is approved.

## Local setup

1. Copy `.dev.vars.example` to `.dev.vars` and replace every token.
2. Run `npm install`.
3. Run `npm run types`.
4. Run `npm run migrate:local`.
5. Run `npm run dev`.

Never commit `.dev.vars`, `.env`, or production tokens.

## Next-version rerenders

Manager-only `POST /api/v1/jobs/{job_id}/rerender` accepts a stable
`request_id`, the completed source's `expected_revision`, and a new candidate
`job` payload. The Manager scans the local Dropbox output parent and existing
farm jobs before building the candidate. The API verifies that the saved
render settings and output series are preserved, then atomically inserts a
fresh queued job while reserving its version. The original completed job and
history remain unchanged. Workers retain their existing latest-project sync.

Versions belong to the project, portable output parent and versioned stem
(such as `EVO_000_0010_beauty`); separate render stems version independently.
Existing jobs in every state participate, including jobs submitted through
Unreal. A collision returns `409 render_version_conflict` with
`error.details.next_render_version`; rebuild the candidate using that version
and the same request ID. Lost responses replay the accepted job, including
after deletion of its source. Rerender provenance is stored in the payload as
`rerendered_from_job_id` and `rerender_request_id`, with no schema migration.

`GET /health` advertises `features.next_version_rerender: true`. Run
`npm run test:rerender` for the isolated Miniflare integration suite. Optional
`DEFECT_FARM_TEST_RUNTIME` selects a dependency installation outside the source
checkout; `DEFECT_FARM_TEST_CACHE` selects its scratch directory.

## Worker GPU telemetry

V2 workers can report `capabilities.gpus` on a claim as an array of
`{ "model": "NVIDIA GeForce RTX 4090", "vram_mib": 24564 }` objects.
The API accepts up to 32 GPUs, trims model names to a nonempty string of up to
200 characters without control characters, and accepts integer VRAM from 1
through 1048576 MiB. Other capability keys remain available. Clients can read
the array by decoding the worker's existing `capabilities_json` field from
`GET /api/v1/workers`.

A new claim check-in replaces the previous capability snapshot. Omitting the
GPU field means inventory was unreported, as on older workers. An explicit
empty array records an empty GPU report and clears previous GPU details. A
lease heartbeat that leaves out or sends null for the capability object or
app version preserves the corresponding value from the previous check-in.
GPU telemetry is informational and uses the existing D1 schema.

## VRAM+ job eligibility

Submit `requires_vram_plus: true` to require a render adapter with at least
20 GiB (20,480 MiB) of dedicated VRAM. An enabled Boolean `VRAMPlus` graph
override with `value: true` also sets the requirement. False or absent values
leave the job unrestricted when there is no enabled true override.

A worker reports the adapter it will use in the current claim request:

```json
{
  "capabilities": {
    "render_adapter": { "model": "RTX 4090", "vram_mib": 24564 }
  }
}
```

The Dispatcher applies the requirement in the atomic job selection along with
project eligibility, blacklist and priority. Workers that omit the render
adapter or report it as null remain eligible for ordinary jobs. The
`capabilities.gpus` list continues to be informational.

Resubmission retains the policy. Replacement inherits it when the flag is
omitted. To remove the requirement in a replacement, send an explicit false
and clear any enabled true graph override. Submission replay requires the same
effective policy.

`GET /health` advertises support as `features.vram_plus_claims: true`. This
feature uses the existing D1 schema. Run `npm run test:vram-plus` against an
isolated local Dispatcher.

## Stop Job and Requeue Job

Manager-only `POST /api/v1/jobs/{job_id}/stop` and `/requeue` accept
`request_id` (a new UUID), `expected_attempt` and `expected_status` from the
selected job summary. Stop changes queued/rendering jobs to `canceled`.
Requeue accepts queued/rendering/failed/canceled jobs and returns the same job
ID and version to `queued`, clearing its entire worker blacklist and preserving
attempts, events and output files. Stop adds every currently active farm worker
to that job's blacklist: waiting/rendering workers seen within 180 seconds,
plus the current lease owner even if its check-in is stale. Other jobs are
untouched. Clearing the blacklist is atomic with the requeue state transition;
rejected or replayed requests cannot clear a later attempt's blacklist.

Both actions revoke the current job lease. The next heartbeat or final report
from that exact old lease gets `409 lease_lost` with
`error.details.job_control_requested: true`, `action` and `request_id`.
Workers stop the current render and continue listening; no worker stop flag
is set. Requeued jobs remain unavailable until every interrupted render has
confirmed cleanup with an exact old-token release/terminal report, or its saved
original lease deadline expires. Heartbeats and unsafe terminal reports with
`result.process_still_running: true` never acknowledge cleanup. This barrier
also applies when Stop is followed by Requeue; a missing/invalid deadline holds
until an exact cleanup acknowledgement arrives. Once cleanup is confirmed,
every worker is eligible again, including the original worker. A repeated
request ID replays its receipt without interrupting a newer attempt.
A changed attempt/status is rejected, while ordinary heartbeat
revision changes remain safe. No new database migration is required.
`GET /health` advertises `features.job_controls: true` and
`features.requeue_clears_blacklist: true`.

Run `npm run test:job-controls` for isolated Miniflare/D1 integration tests.
Set `DEFECT_FARM_TEST_CACHE` to a directory under `E:\AICache`; optionally set
`DEFECT_FARM_TEST_RUNTIME` to a separate dependency installation directory.
The suite bundles the current source, applies migrations to a private local
database, and never accesses production. If the locked Windows workerd binary
fails on startup, `MINIFLARE_WORKERD_PATH` can select a working compatible binary.

## Remove stale workers

Manager-only `DELETE /api/v1/workers/{worker_id}` accepts a JSON body containing
`expected_last_seen_at`, copied exactly from that worker's `last_seen_at` in
`GET /api/v1/workers`. This string may be empty when clearing a corrupt check-in.
The API atomically removes only a stale discovery row: an explicit `offline`
status, an invalid timestamp, or a check-in older than 180 seconds. A changed
check-in returns `409 worker_state_changed`; a fresh worker returns
`409 worker_not_stale`. A worker owning a rendering job with an unexpired or
missing lease deadline returns `409 worker_has_active_job`, even if its check-in
is stale. Refresh the list after any conflict.

Success returns `200 { "ok": true, "worker_id": "...", "removed": true }`.
A missing row returns the same status with `removed: false`, so retries after
a lost response are harmless. No job, attempt, event, blacklist or output is
changed. Existing worker claim/heartbeat check-ins automatically register the
worker again if it returns; removal is not a ban or a worker stop request.
There is no database migration. `GET /health` advertises
`features.stale_worker_removal: true`.

Run `npm run test:worker-removal` for isolated Miniflare/D1 integration tests.
Use `DEFECT_FARM_TEST_CACHE` under `E:\AICache` and, if dependencies are installed
separately, set `DEFECT_FARM_TEST_RUNTIME` to that installation directory.

## Production deployment

For Render Worker V2 progress receipts, apply `0004_render_progress.sql` to
the **V2** database before deploying the updated V2 API. Use only the explicit
production configuration:

```powershell
npx wrangler d1 migrations apply defect-farm-v2-production --remote --config wrangler.production.jsonc
npx wrangler deploy --dry-run --config wrangler.production.jsonc --outdir E:\AICache\RenderWorker-Progress-20261101\api-dry-run
npx wrangler deploy --config wrangler.production.jsonc
```

This is an additive nullable column. Existing workers can continue sending only
`progress`; new workers send the latest render counters and phase in
`progress_details` once a minute. The server validates an allowlist, stamps
`received_utc`, and clears live details when the job finishes, is requeued, or
is claimed by a new attempt. `last_progress_age_seconds` measures actual render advancement
at check-in; neither lease renewal nor `updated_utc` indicates frame progress.
Current frame counters describe rendering position, not validated files on disk.
Old APIs ignore the additional heartbeat field and still accept the percentage;
the new API and migration are required to display frame/stage details.

The D1 binding is named `DB` and targets `defect-farm-v2-production` in that
production configuration. Keep `SUBMIT_TOKEN`, `WORKER_TOKEN`, `MANAGER_TOKEN`,
and `VIEWER_TOKEN` as encrypted Worker secrets. This rollout does not rotate
credentials or change V1 resources.

## Shared render job folders

Apply `0005_job_groups.sql` to **defect-farm-v2-production** using only
`wrangler.production.jsonc` before deploying service `0.11.0` or newer. This
additive migration creates organizational tables only; render job payloads,
status, leases, queue order and outputs are unaffected. Existing workers need
no change. `GET /health` advertises `features.job_groups: true`.

- `GET /api/v1/job-groups` returns `groups`, each containing `group_id`, `name`,
  `job_ids`, `revision`, `created_utc` and `updated_utc`. Managers, viewers and
  workers can read this shared organization.
- Manager-only `POST /api/v1/job-groups` accepts `group_id` (a new stable UUID),
  `name` (trimmed, 1–120 characters), and `job_ids` (1–5000 existing IDs).
  Each job belongs to at most one folder. Creating a folder moves its selected
  jobs from previous folders atomically and supports jobs from multiple projects.
  Any missing job rejects the entire operation. Repeat the same group ID and
  original request to recover a lost response without reclaiming jobs moved
  elsewhere in the meantime. Success returns `group`, `created`, and
  `idempotent_replay`.
- Manager-only `PUT /api/v1/job-groups/{group_id}` accepts `name` and
  `expected_revision` to rename a folder; stale edits return `409 group_changed`.
- Manager-only `POST /api/v1/job-groups/remove-jobs` accepts `job_ids` and returns
  `removed_count`. It removes folder memberships while preserving every job.
- Manager-only `DELETE /api/v1/job-groups/{group_id}` accepts
  `expected_revision` and dissolves that folder. It never deletes render jobs.
  A repeated delete succeeds with `deleted: false`. Dissolved group IDs are
  retained as internal tombstones so a delayed create retry cannot resurrect a
  folder that another Manager deliberately dissolved.

Membership edits advance affected group revisions. Expansion/collapse is a
local view preference; grouping and names are shared. Deleting an actual render
job automatically clears its folder membership through its foreign key.
Run `npm run test:job-groups` for the isolated Miniflare/D1 suite. Set
`DEFECT_FARM_TEST_CACHE` under `E:\AICache`, and optionally
`DEFECT_FARM_TEST_RUNTIME` to the separate dependency installation directory.

## Replace grouped jobs with their next versions

Service `0.12.0` adds manager-only
`POST /api/v1/jobs/{source_job_id}/rerender-in-group`. It accepts the normal
rerender body (`request_id`, `expected_revision`, `job`) plus required
`replace_source_group_id`. The source must still be complete and a member of
that active folder. One D1 transaction creates the next-version queued job,
places it in that folder, advances the folder revision, and deletes the old
job record and its associated history. Render output files are untouched.
Any failed swap rolls back all of those database changes.

Success and idempotent replay return `source_deleted: true`, `group_id`,
`group_member`, and the accepted `job`. Replays find the accepted request before
looking up the deleted source and do not reset a live child lease or reapply
membership. If another Manager subsequently moves the new job, replay reports
`group_member: false` while retaining the accepted replacement receipt.

`GET /health` advertises `features.group_rerender_replace: true`. Require that
capability before group submission. The distinct route ensures an older API
returns 404 without queueing an incomplete replacement. Ordinary `/rerender`
retains the completed source and rejects a group replacement body. There is no
additional migration beyond the existing shared-folder migration. Run
`npm run test:group-rerender` for atomic swap, rollback, race and replay checks.

## Shared scheduled group rendering

Service `0.13.1` advertises `features.scheduled_groups: true`. Apply additive
`0006_group_schedules.sql` and `0007_pacific_schedule_timezone.sql` to the V2
database before deploying it. Both V2
Wrangler configurations register a once-per-minute cron. This deployment
creates no schedules and enables none automatically.

Schedules use **Pacific local time, America/Los_Angeles**, automatically
following PST (UTC-8) in winter and PDT (UTC-7) in summer. `time` is 24-hour `HH:MM` and
`weekdays` uses Monday `0` through Sunday `6`. Timestamps ending `_utc` are ISO
UTC strings; run `lease_expires_at` is Unix seconds. There is one schedule per
stable group ID. Renaming a folder keeps its schedule. Dissolving a folder
invalidates pending/executing work without deleting accepted render outputs.
The first API read or scheduler tick converts existing fixed-PST recurrences
once, retaining their chosen clock and weekdays and recalculating future UTC
dates. The revision increases once; existing run history and active leases are
preserved. The legacy `time_pst`/`utc_offset_minutes` database column names remain
for compatibility, while the explicit `timezone` marker controls recurrence.
If a chosen time falls in the missing spring hour it moves forward by the gap
for that date (02:30 becomes 03:30). Repeated fall times use the first occurrence
and still run at most once per Pacific date.

Manager API:

- `GET /api/v1/group-schedules` returns `schedules`; viewer also has read access.
  Fields are `schedule_id`, `group_id`, `group_name`, `group_job_count`,
  `enabled`, `draft`, `time`, `weekdays`, `timezone: "America/Los_Angeles"`,
  `utc_offset_minutes` (-480 or -420 at the next occurrence, or now if none),
  `next_run_utc`, `revision`, `created_utc`,
  `updated_utc`, `last_submitted_utc`, `last_rendered_utc`, `last_run_status`,
  and `last_message`.
- `POST /api/v1/group-schedules {group_id}` idempotently enrolls a disabled
  draft. Merely opening Schedule or adding a folder never starts rendering.
- `PUT /api/v1/group-schedules/{id}` accepts `{expected_revision, time,
  weekdays, enabled}`. Submit uses `enabled: true`; pause can omit time/days
  and send `enabled: false`. Stale Manager changes return `409 schedule_changed`.
- `DELETE /api/v1/group-schedules/{id} {expected_revision}` removes the
  schedule, preserves its history, and invalidates outstanding executor leases.
- `GET /api/v1/group-schedules/{id}/runs?limit=50` returns newest first,
  maximum 100. Run fields include `run_id`, `schedule_id`, `group_id`,
  `group_name`, `status`, `scheduled_for_utc`, `started_utc`, `submitted_utc`,
  `rendered_utc`, `finished_utc`, `message`, source/submitted/completed/failed
  job counts, and `jobs` with source ID, project, request ID, new ID, status,
  actual `render_finished_utc` and message.

The cron materializes at most the latest due occurrence after an outage and
uses a unique schedule/Pacific-date key. Unstarted work has a two-hour catch-up
window. Older work is skipped; missed days do not form a queue avalanche.
Empty groups, active groups, failed/canceled shots and unsupported job types
are skipped as a whole. A partial executor crash resumes its same occurrence
rather than allocating another group run. Manual rerender routes keep their
existing behavior, and source revision/membership guards protect concurrent
manual changes.

Workers already have Dropbox filesystem access, so a separate worker helper
executes the version scan with its existing worker token. No Manager token is
sent to a worker. Worker-only scoped API:

1. `POST /api/v1/schedule-runs/claim {worker_id, projects}` atomically claims
   one pending or expired execution lease, only when all remaining source
   projects are configured on that worker. It returns `run_available` and
   `run`, with a 300-second `lease_token`/`lease_expires_at` and `source_jobs`.
   Each source has `source_job_id`, `source_revision`, `project`, stable
   `request_id`, nullable durable `plan`, and nullable accepted `receipt`.
2. `POST /schedule-runs/{run}/heartbeat {worker_id, lease_token}` renews a
   live lease. `GET /schedule-runs/{run}?worker_id=...&lease_token=...` reloads
   the same plan/receipt state. All paths have the `/api/v1` prefix.
3. `POST /schedule-runs/{run}/plans {worker_id, lease_token, source_job_id,
   plan}` stores one immutable plan. Its source ID, revision and request ID
   must match the occurrence. Plans use relative Dropbox paths, not a
   machine's absolute drive mapping. Save every source plan before the first
   submission; the server enforces this barrier. Each source is its own row.
4. `POST /schedule-runs/{run}/jobs/{source}/rerender` accepts the ordinary
   rerender body plus `replace_source_group_id`, `worker_id` and `lease_token`.
   It checks the occurrence's source/revision/request ID and, inside the same
   D1 transaction, validates its live lease, creates the next-version job,
   swaps group membership, deletes the old completed source, and checkpoints
   the receipt. A failed receipt/swap rolls back the entire operation. A retry
   returns the accepted receipt without resetting a rendering child's lease.
5. `POST /schedule-runs/{run}/finish {worker_id, lease_token, outcome,
   message?}` accepts `submitted` only after all receipts exist. Deterministic
   preflight failures can finish `failed` or `skipped`. Transient failures
   should leave the lease to expire so another worker resumes durable state.
   Lost/replaced/paused leases return `409 schedule_lease_lost`.

Run states are `pending`, `executing`, `submitted`, `rendering`, `complete`,
`failed`, `skipped`, and `canceled`. Submission time records queue acceptance.
Actual rendered time is populated only when every accepted shot is complete,
using the latest real `jobs.render_finished_at`. Narrow database triggers save
those statuses/times in schedule history before jobs are changed or deleted;
tomorrow's replacement cannot erase today's rendered date.

Run `npm run test:schedules` for isolated Miniflare/D1 tests covering Pacific
summer/winter and both DST transitions, migration idempotence and lease
preservation, Manager revisions/drafts, concurrent claims, project scope,
all-plan preflight, lost-response replay, alternate-worker lease recovery,
active-child lease preservation, pause/remove cancellation, completion history
after source deletion, busy groups and bounded offline catch-up. Set
`DEFECT_FARM_TEST_CACHE` under `E:\AICache` and, for external dependencies,
`DEFECT_FARM_TEST_RUNTIME` to that dependency installation.
