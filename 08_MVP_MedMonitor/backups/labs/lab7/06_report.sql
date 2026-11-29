-- =====================================================================
--  Лаба 7. Шаг 6. Итоговое сравнение ДО / ПОСЛЕ
-- =====================================================================
\pset format aligned
SELECT b.query_no AS "№", b.title AS "запрос",
       b.ms AS "до, мс", a.ms AS "после, мс",
       CASE WHEN a.ms > 0 THEN round(b.ms / a.ms, 0) END AS "ускорение, раз",
       b.buffers AS "страниц до", a.buffers AS "страниц после"
  FROM lab7_results b JOIN lab7_results a ON a.query_no = b.query_no AND a.stage = 'after'
 WHERE b.stage = 'before'
 ORDER BY b.query_no;

SELECT b.query_no AS "№", b.plan AS "план ДО", a.plan AS "план ПОСЛЕ"
  FROM lab7_results b JOIN lab7_results a ON a.query_no = b.query_no AND a.stage = 'after'
 WHERE b.stage = 'before' ORDER BY b.query_no;

-- размеры созданных индексов
SELECT t.relname AS "таблица", i.relname AS "индекс", am.amname AS "тип",
       pg_size_pretty(pg_relation_size(i.oid)) AS "размер"
  FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid JOIN pg_class t ON t.oid = x.indrelid
  JOIN pg_am am ON am.oid = i.relam
 WHERE t.relname IN ('iot_logs', 'vital_signs', 'alerts', 'prescriptions', 'medication_intakes')
 ORDER BY t.relname, i.relname;

-- статистика использования индексов с момента создания
SELECT relname AS "таблица", indexrelname AS "индекс", idx_scan AS "обращений"
  FROM pg_stat_user_indexes
 WHERE relname IN ('iot_logs', 'vital_signs', 'alerts', 'prescriptions', 'medication_intakes')
 ORDER BY relname, indexrelname;
