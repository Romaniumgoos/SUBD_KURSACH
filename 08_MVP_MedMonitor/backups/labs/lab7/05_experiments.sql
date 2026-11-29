-- =====================================================================
--  Лаба 7. Шаг 5. Дополнительные опыты (для объяснения на защите)
--  E1 – неправильный порядок столбцов в составном индексе
--  E2 – покрывающий индекс (INCLUDE) и Index Only Scan
--  E3 – BRIN против B-tree для отчетов за период: скорость и размер
--  E4 – селективность: когда индекс не помогает
--  E5 – цена индексов при вставке
-- =====================================================================
\timing off
CREATE OR REPLACE FUNCTION lab7_pid() RETURNS INT AS $$
    SELECT p.id FROM patients p JOIN users u ON u.id = p.user_id WHERE u.username = 'lab_user_250'
$$ LANGUAGE sql STABLE;

-- E1. Тот же запрос Q1, но индекс (recorded_at, patient_id): условие по
-- patient_id стоит вторым, поэтому индекс приходится читать по всему
-- диапазону времени за сутки для всех 500 человек.
DROP INDEX ix_iot_logs_patient_time;
CREATE INDEX ix_iot_wrong_order ON iot_logs (recorded_at, patient_id);
ANALYZE iot_logs;
SELECT * FROM lab7_measure('experiment', 'E1', 'Q1 с индексом (recorded_at, patient_id) – неправильный порядок',
    format($q$SELECT recorded_at, pulse_bpm, spo2_percent FROM iot_logs
              WHERE patient_id = %s AND recorded_at >= LOCALTIMESTAMP - interval '24 hours'
              ORDER BY recorded_at$q$, lab7_pid()));
DROP INDEX ix_iot_wrong_order;
CREATE INDEX ix_iot_logs_patient_time ON iot_logs (patient_id, recorded_at DESC);

-- E2. Покрывающий индекс: значения пульса и SpO2 лежат прямо в индексе,
-- таблицу читать не нужно (Index Only Scan). Нужна свежая карта
-- видимости, поэтому сначала VACUUM.
CREATE INDEX ix_iot_cover ON iot_logs (patient_id, recorded_at DESC) INCLUDE (pulse_bpm, spo2_percent);
VACUUM ANALYZE iot_logs;
SELECT * FROM lab7_measure('experiment', 'E2', 'Q1 с покрывающим индексом INCLUDE (pulse_bpm, spo2_percent)',
    format($q$SELECT recorded_at, pulse_bpm, spo2_percent FROM iot_logs
              WHERE patient_id = %s AND recorded_at >= LOCALTIMESTAMP - interval '24 hours'
              ORDER BY recorded_at$q$, lab7_pid()));
SELECT 'ix_iot_logs_patient_time' AS "индекс", pg_size_pretty(pg_relation_size('ix_iot_logs_patient_time')) AS "размер"
UNION ALL SELECT 'ix_iot_cover (с INCLUDE)', pg_size_pretty(pg_relation_size('ix_iot_cover'));
DROP INDEX ix_iot_cover;

-- E3. Отчет за сутки по всем людям (Q7): B-tree по времени против BRIN.
CREATE INDEX ix_iot_time_btree ON iot_logs (recorded_at);
SET enable_bitmapscan = on;
SELECT * FROM lab7_measure('experiment', 'E3', 'Q7 с B-tree (recorded_at) вместо BRIN',
    $q$SELECT count(*), round(avg(pulse_bpm), 1) FROM iot_logs
         WHERE recorded_at >= CURRENT_DATE - 5 AND recorded_at < CURRENT_DATE - 4$q$);
SELECT 'B-tree ix_iot_time_btree' AS "индекс", pg_size_pretty(pg_relation_size('ix_iot_time_btree')) AS "размер"
UNION ALL SELECT 'BRIN brin_iot_logs_time', pg_size_pretty(pg_relation_size('brin_iot_logs_time'))
UNION ALL SELECT 'вся таблица iot_logs', pg_size_pretty(pg_relation_size('iot_logs'));
SELECT correlation AS "корреляция (1 = идеально для BRIN)"
  FROM pg_stats WHERE tablename = 'iot_logs' AND attname = 'recorded_at';
DROP INDEX ix_iot_time_btree;

-- E4. Селективность. Индекс по уровню оповещения: LOW – 70 % строк,
-- CRITICAL – 3 %. Для LOW планировщик выберет полное чтение таблицы.
CREATE INDEX ix_alerts_level ON alerts (level);
ANALYZE alerts;
SELECT level AS "уровень", count(*) AS "строк", round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS "%"
  FROM alerts GROUP BY level ORDER BY level;
SELECT * FROM lab7_measure('experiment', 'E4a', 'alerts WHERE level = LOW (70 % строк)',
    $q$SELECT count(*), max(created_at) FROM alerts WHERE level = 'LOW'$q$);
SELECT * FROM lab7_measure('experiment', 'E4b', 'alerts WHERE level = CRITICAL (3 % строк)',
    $q$SELECT count(*), max(created_at) FROM alerts WHERE level = 'CRITICAL'$q$);
DROP INDEX ix_alerts_level;

-- E5. Цена индексов при записи: вставка 300 тыс. измерений в копию
-- таблицы без индексов и с тремя индексами iot_logs.
DROP TABLE IF EXISTS iot_copy;
CREATE TABLE iot_copy (LIKE iot_logs INCLUDING DEFAULTS);
DO $$
DECLARE t0 TIMESTAMPTZ; ms_plain NUMERIC; ms_idx NUMERIC;
BEGIN
    t0 := clock_timestamp();
    INSERT INTO iot_copy SELECT * FROM iot_logs ORDER BY id LIMIT 300000;
    ms_plain := extract(epoch FROM clock_timestamp() - t0) * 1000;
    TRUNCATE iot_copy;
    CREATE INDEX ON iot_copy (patient_id, recorded_at DESC);
    CREATE UNIQUE INDEX ON iot_copy (device_id, recorded_at);
    CREATE INDEX ON iot_copy USING brin (recorded_at);
    t0 := clock_timestamp();
    INSERT INTO iot_copy SELECT * FROM iot_logs ORDER BY id LIMIT 300000;
    ms_idx := extract(epoch FROM clock_timestamp() - t0) * 1000;
    INSERT INTO lab7_results (stage, query_no, title, ms, buffers, plan) VALUES
        ('experiment', 'E5a', 'INSERT 300 тыс. строк без индексов', round(ms_plain, 1), 0, 'Insert'),
        ('experiment', 'E5b', 'INSERT 300 тыс. строк с 3 индексами', round(ms_idx, 1), 0, 'Insert + обновление 3 индексов')
    ON CONFLICT ON CONSTRAINT lab7_results_pkey DO UPDATE SET ms = EXCLUDED.ms, measured_at = LOCALTIMESTAMP(0);
END $$;
DROP TABLE iot_copy;

SELECT query_no AS "№", title AS "опыт", ms AS "время, мс", buffers AS "страниц", plan AS "план"
  FROM lab7_results WHERE stage = 'experiment' ORDER BY query_no;
