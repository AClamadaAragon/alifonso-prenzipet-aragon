CREATE TABLE IF NOT EXISTS personal_items (
 id TEXT PRIMARY KEY,
 user_id TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('memory','diary')),
 title TEXT NOT NULL,
 content TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS personal_items_user_created ON personal_items(user_id,created_at DESC);
