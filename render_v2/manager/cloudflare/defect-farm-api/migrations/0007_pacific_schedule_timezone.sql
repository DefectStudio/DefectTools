-- Legacy column names remain compatible with existing source. The marker lets
-- the API recalculate future recurrence once while retaining run history.
ALTER TABLE group_schedules ADD COLUMN timezone TEXT NOT NULL DEFAULT 'PST';
