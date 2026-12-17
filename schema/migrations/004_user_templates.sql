-- SPDX-License-Identifier: MIT
-- Korvetlia Community — migração 4: cópias editáveis de templates/kits ("Meus templates").
-- O catálogo oficial continua em libraries/ (somente leitura); estas cópias pertencem ao usuário,
-- podem ser editadas, duplicadas e exportadas, e entram automaticamente nos backups.
PRAGMA foreign_keys = ON;

CREATE TABLE user_templates (
  id TEXT PRIMARY KEY,
  source_kind TEXT NOT NULL DEFAULT '',
  source_id TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_user_templates_source ON user_templates(source_kind, source_id);
CREATE INDEX idx_user_templates_updated ON user_templates(updated_at);

INSERT INTO meta(key, value) VALUES ('schema_version','4')
  ON CONFLICT(key) DO UPDATE SET value='4';
