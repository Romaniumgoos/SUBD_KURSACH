-- =====================================================================
--  Лаба 7. Показать индексы рабочей базы курсового проекта (clinic)
--  \i /tmp/lab7/07_show_indexes.sql
-- =====================================================================
\pset format aligned
\echo '=== Все индексы базы: тип, назначение, размер ==='
SELECT t.relname AS "таблица",
       i.relname AS "индекс",
       CASE WHEN x.indisprimary THEN 'первичный ключ'
            WHEN x.indisunique  THEN 'уникальный'
            ELSE 'для ускорения' END AS "вид",
       am.amname AS "структура",
       pg_get_indexdef(x.indexrelid) AS "определение",
       pg_size_pretty(pg_relation_size(i.oid)) AS "размер"
  FROM pg_index x
  JOIN pg_class i ON i.oid = x.indexrelid
  JOIN pg_class t ON t.oid = x.indrelid
  JOIN pg_am am ON am.oid = i.relam
  JOIN pg_namespace n ON n.oid = t.relnamespace
 WHERE n.nspname = 'public' AND t.relname NOT LIKE '%_history' AND t.relname NOT IN ('schema_migrations', 'report_monthly', 'ssis_log')
 ORDER BY CASE WHEN x.indisprimary THEN 3 WHEN x.indisunique THEN 2 ELSE 1 END, t.relname, i.relname;

\echo '=== Сколько раз каждый индекс использовался с момента запуска базы ==='
SELECT relname AS "таблица", indexrelname AS "индекс", idx_scan AS "обращений"
  FROM pg_stat_user_indexes
 WHERE relname NOT LIKE '%_history'
 ORDER BY idx_scan DESC
 LIMIT 20;
