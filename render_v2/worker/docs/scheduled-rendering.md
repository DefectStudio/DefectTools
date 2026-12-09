# Scheduled group rendering companion

Worker V2 starts a small scheduling companion after **Start Worker** succeeds.
It runs in a separate Python process alongside normal queue claims and GPU
renders, so a long render cannot postpone another group's scheduled submission.
An ordinary stopped Worker does not run schedules. Keep at least one eligible
Worker listening; the Manager may be closed.

The complete consolidated Defect Tools checkout is required. The companion is
`../manager/tools/scheduled_render_agent.py`, with only Manager V2's `src` on its
Python path. Keeping the process separate avoids the two apps' shared Python
package name. The Worker log reports a missing companion or an unexpected exit.
The companion reads `worker_company_connection.json` explicitly, authenticates
as a Worker, and never loads Manager credentials.

Only projects explicitly registered on that Worker, with an available local
`.uproject` and matching `Dropbox root/<project>/RenderFarm` folder, are eligible.
The dispatcher requires one Worker to support every pending source in the group.
The companion scans output versions in that Worker's configured Dropbox root.
It does not update project Git checkouts, launch Unreal, or occupy a render slot.
The normal render Worker updates the project before rendering each queued job.

The dispatcher owns schedule times and durable run history. Times follow
**America/Los_Angeles**, switching automatically between **PST (UTC-8)** and
**PDT (UTC-7)** to preserve the chosen local clock time. Due runs use atomic expiring leases; the
companion renews its lease independently while preparing and submitting jobs.
Each original job receives a stable request ID. Every reusable source plan is
saved centrally before any replacement, with portable output-relative paths.
Each replacement atomically creates the next version, replaces membership in
the same group, deletes the old job record, and persists its receipt. Existing
render output files are preserved.

Manual/remote Stop, low-disk stops, closing, and self-updates stop the companion.
Idle source-update checks defer while a schedule batch is preparing/submitting;
they stop the companion before updating its source checkout.
Closing the parent pipe also stops it if the Worker exits unexpectedly. A lost
lease prevents further submissions. Interrupted network work can resume on
another eligible Worker from the central plans and receipts, even when a source
was deleted before its successful response reached the first machine. There
are bounded per-process retries; no local JSON file is the authority for a run.

Deterministic preflight failure queues no replacements. A failed partial batch
retains confirmed accepted jobs and leaves other originals in place. Future
occurrences skip groups whose current jobs are still queued/rendering/failed,
so they cannot silently overlap or repeatedly retry a failed render. Submission
time and actual render completion are separate events in central history.

Synthetic validation lives in Manager `tests/test_schedule_executor.py` and
Worker `tests/test_scheduled_render_agent.py`; neither contacts the hosted farm.
