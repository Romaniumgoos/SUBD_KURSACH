-- =====================================================================
--  ЛАБА 7. СРАВНЕНИЕ ДО / ПОСЛЕ — база medmon_lab (3 млн показаний с часов)
--  Query Tool открыть на базе medmon_lab (правый клик по medmon_lab → Query Tool).
--  Выдели один блок и F5.
-- =====================================================================

-- [L1] Итог: время и прочитанные страницы до и после индексов
SELECT b.query_no AS "№", b.title AS "запрос",
       b.ms AS "до, мс", a.ms AS "после, мс",
       CASE WHEN a.ms > 0 THEN round(b.ms / a.ms, 0) END AS "ускорение, раз",
       b.buffers AS "страниц до", a.buffers AS "страниц после"
  FROM lab7_results b JOIN lab7_results a ON a.query_no = b.query_no AND a.stage = 'after'
 WHERE b.stage = 'before'
 ORDER BY b.query_no;
-- ---------------------------------------------------------------------

-- [L2] Планы до и после (Seq Scan → Index Scan)
SELECT b.query_no AS "№", b.plan AS "план ДО", a.plan AS "план ПОСЛЕ"
  FROM lab7_results b JOIN lab7_results a ON a.query_no = b.query_no AND a.stage = 'after'
 WHERE b.stage = 'before' ORDER BY b.query_no;
-- ---------------------------------------------------------------------

-- [L3] Размеры индексов (сравни btree и brin на iot_logs)
SELECT t.relname AS "таблица", i.relname AS "индекс", am.amname AS "тип",
       pg_size_pretty(pg_relation_size(i.oid)) AS "размер"
  FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid JOIN pg_class t ON t.oid = x.indrelid
  JOIN pg_am am ON am.oid = i.relam
 WHERE t.relname IN ('iot_logs', 'vital_signs', 'alerts', 'prescriptions', 'medication_intakes')
 ORDER BY t.relname, i.relname;
-- ---------------------------------------------------------------------

-- [L4] Живой запрос на 3 млн строк: пульс человека за сутки.
--      Выдели все строки и F5 — план с временем (~1 мс), ищи Bitmap Index Scan on ix_iot_logs_patient_time.
--      Схема плана: выдели только SELECT…ORDER BY (без строки EXPLAIN) и Shift+F7.
EXPLAIN (ANALYZE, BUFFERS)
SELECT recorded_at, pulse_bpm FROM iot_logs
 WHERE patient_id = 42 AND recorded_at >= (SELECT max(recorded_at) FROM iot_logs WHERE patient_id = 42) - interval '1 day'
 ORDER BY recorded_at;
-- ---------------------------------------------------------------------

-- [L5] Сколько строк в таблицах учебной базы
SELECT relname AS "таблица", n_live_tup AS "строк"
  FROM pg_stat_user_tables ORDER BY n_live_tup DESC LIMIT 6;
