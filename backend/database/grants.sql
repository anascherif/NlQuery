-- ═══════════════════════════════════════
-- NLQuery least-privilege grants
-- ═══════════════════════════════════════
-- The read-only account that executes generated SQL gets the
-- nlquery_reader role (see docker/mysql/00-users.sh / setup_local.py).
--
-- The role may SELECT the business tables and NOTHING else. In particular
-- it cannot read NLQuery's own tables (query_history, query_feedback,
-- guardrail_log, few_shot_candidates, database_connections), which hold
-- other sessions' questions and encrypted connection credentials.
--
-- When you add your own tables to this database, grant them here too:
--   GRANT SELECT ON nlquery.your_table TO 'nlquery_reader';

USE nlquery;

CREATE ROLE IF NOT EXISTS 'nlquery_reader';

GRANT SELECT ON nlquery.customers TO 'nlquery_reader';
GRANT SELECT ON nlquery.products  TO 'nlquery_reader';
GRANT SELECT ON nlquery.orders    TO 'nlquery_reader';
