CREATE TABLE job_groups (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    creation_json TEXT NOT NULL CHECK (json_valid(creation_json)),
    creation_nonce TEXT NOT NULL,
    deleted_at TEXT
) STRICT;

CREATE TABLE job_group_members (
    job_id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL,
    added_at TEXT NOT NULL,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (group_id) REFERENCES job_groups(id) ON DELETE CASCADE
) STRICT;

CREATE INDEX job_group_members_group_idx ON job_group_members (group_id, job_id);
