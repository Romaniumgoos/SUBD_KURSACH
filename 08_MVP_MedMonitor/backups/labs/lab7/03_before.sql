-- =====================================================================
--  Лаба 7. Шаг 3. Состояние «ДО»: только первичные ключи
--  С пяти таблиц, к которым обращаются типовые запросы, снимаются все
--  индексы, кроме первичных ключей (в том числе индексы под UNIQUE).
--  Их определения сохраняются в lab7_dropped, чтобы было видно,
--  что именно сняли. В рабочей базе приложения ничего не меняется.
-- =====================================================================
\timing off
DROP TABLE IF EXISTS lab7_dropped;
CREATE TABLE lab7_dropped AS
SELECT i.tablename, i.indexname, i.indexdef, c.conname
  FROM pg_indexes i
  LEFT JOIN pg_constraint c ON c.conindid = (quote_ident(i.indexname))::regclass AND c.contype = 'u'
 WHERE i.schemaname = 'public'
   AND i.tablename IN ('iot_logs', 'vital_signs', 'alerts', 'prescriptions', 'medication_intakes')
   AND i.indexname NOT LIKE '%_pkey';

DO $$
DECLARE r RECORD;
BEGIN
    FOR r IN SELECT * FROM lab7_dropped LOOP
        IF r.conname IS NOT NULL THEN
            EXECUTE format('ALTER TABLE %I DROP CONSTRAINT %I', r.tablename, r.conname);
        ELSE
            EXECUTE format('DROP INDEX %I', r.indexname);
        END IF;
    END LOOP;
END $$;

SELECT tablename AS "таблица", indexname AS "снятый индекс", indexdef AS "определение" FROM lab7_dropped ORDER BY 1, 2;

ANALYZE iot_logs, vital_signs, alerts, prescriptions, medication_intakes;

-- Замер всех запросов (5 прогонов каждого, берется лучший)
SELECT query_no AS "№", ms AS "время, мс", buffers AS "страниц", plan AS "план" FROM lab7_run('before');
