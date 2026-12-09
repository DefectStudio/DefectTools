CREATE TABLE group_schedules (
  id TEXT PRIMARY KEY,
  group_id TEXT NOT NULL UNIQUE,
  enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
  draft INTEGER NOT NULL DEFAULT 1 CHECK(draft IN (0,1)),
  time_pst TEXT,
  weekdays_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(weekdays_json)),
  utc_offset_minutes INTEGER NOT NULL DEFAULT -480 CHECK(utc_offset_minutes = -480),
  next_run_at TEXT,
  revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT
) STRICT;
CREATE INDEX group_schedules_due_idx ON group_schedules(enabled,next_run_at) WHERE deleted_at IS NULL;

CREATE TABLE schedule_runs (
  id TEXT PRIMARY KEY,
  schedule_id TEXT NOT NULL,
  group_id TEXT NOT NULL,
  group_name TEXT NOT NULL,
  local_date TEXT NOT NULL,
  scheduled_for TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('pending','executing','submitted','rendering','complete','failed','skipped','canceled')),
  source_job_count INTEGER NOT NULL DEFAULT 0,
  materialization_token TEXT NOT NULL,
  created_at TEXT NOT NULL,
  started_at TEXT,
  submitted_at TEXT,
  rendered_at TEXT,
  finished_at TEXT,
  message TEXT,
  worker_id TEXT,
  lease_token TEXT,
  lease_expires_at INTEGER,
  UNIQUE(schedule_id,local_date)
) STRICT;
CREATE INDEX schedule_runs_schedule_idx ON schedule_runs(schedule_id,scheduled_for DESC);
CREATE INDEX schedule_runs_claim_idx ON schedule_runs(status,lease_expires_at,scheduled_for);
CREATE UNIQUE INDEX schedule_runs_active_group_idx ON schedule_runs(group_id) WHERE status IN ('pending','executing','submitted','rendering');

CREATE TABLE schedule_run_jobs (
  run_id TEXT NOT NULL,
  source_job_id TEXT NOT NULL,
  source_revision INTEGER NOT NULL,
  project TEXT NOT NULL,
  request_id TEXT NOT NULL UNIQUE,
  plan_json TEXT CHECK(plan_json IS NULL OR json_valid(plan_json)),
  receipt_json TEXT CHECK(receipt_json IS NULL OR json_valid(receipt_json)),
  new_job_id TEXT UNIQUE,
  status TEXT NOT NULL DEFAULT 'pending',
  render_finished_at TEXT,
  message TEXT,
  PRIMARY KEY(run_id,source_job_id),
  FOREIGN KEY(run_id) REFERENCES schedule_runs(id) ON DELETE CASCADE
) STRICT;
CREATE INDEX schedule_run_jobs_child_idx ON schedule_run_jobs(new_job_id);

-- Keep each trigger on one physical line so the existing local migration readers
-- pass the complete CREATE TRIGGER statement to SQLite. History has no jobs FK:
-- tomorrow's successful replacement deletes today's source, never its history.
CREATE TRIGGER schedule_job_status_history AFTER UPDATE OF status, render_finished_at ON jobs BEGIN UPDATE schedule_run_jobs SET status = NEW.status, render_finished_at = NEW.render_finished_at, message = CASE WHEN NEW.status = 'failed' THEN NEW.last_failure_json ELSE NULL END WHERE new_job_id = NEW.id; END;
CREATE TRIGGER schedule_job_delete_history BEFORE DELETE ON jobs BEGIN UPDATE schedule_run_jobs SET status = CASE WHEN OLD.status = 'complete' THEN 'complete' ELSE 'canceled' END, render_finished_at = OLD.render_finished_at, message = CASE WHEN OLD.status = 'complete' THEN message ELSE 'Render job deleted before completion' END WHERE new_job_id = OLD.id; END;
