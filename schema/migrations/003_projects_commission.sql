-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 3: projetos/tarefas e comissão por vendedor nas vendas.
PRAGMA foreign_keys = ON;

CREATE TABLE projects (
  id TEXT PRIMARY KEY,
  number TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  party_id TEXT REFERENCES parties(id),
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','paused','done','cancelled')),
  budget_cents INTEGER NOT NULL DEFAULT 0 CHECK(budget_cents >= 0),
  start_date TEXT NOT NULL DEFAULT '',
  end_date TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_projects_status ON projects(status);
CREATE INDEX idx_projects_party ON projects(party_id);

CREATE TABLE project_tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  assignee TEXT NOT NULL DEFAULT '',
  due_date TEXT NOT NULL DEFAULT '',
  done INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_tasks_project ON project_tasks(project_id, done);

ALTER TABLE sales ADD COLUMN seller_party_id TEXT REFERENCES parties(id);
ALTER TABLE sales ADD COLUMN commission_pct_x100 INTEGER NOT NULL DEFAULT 0;

INSERT INTO meta(key, value) VALUES ('schema_version','3')
  ON CONFLICT(key) DO UPDATE SET value='3';
