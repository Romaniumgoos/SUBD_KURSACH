-- =====================================================================
--  Лаба 7. Шаг 2. Инструменты замера
--  lab7_measure() выполняет запрос 5 раз через EXPLAIN (ANALYZE, BUFFERS),
--  берет лучшее время (первый прогон «прогревает» кэш) и сохраняет
--  в таблицу lab7_results: время, число прочитанных страниц (буферов)
--  и краткий план – какие узлы и индексы использовал планировщик.
-- =====================================================================
DROP TABLE IF EXISTS lab7_results;
CREATE TABLE lab7_results (
    stage      VARCHAR(20)  NOT NULL,          -- before / after / experiment
    query_no   VARCHAR(10)  NOT NULL,          -- Q1, Q2, ...
    title      VARCHAR(200) NOT NULL,
    ms         NUMERIC(12,3) NOT NULL,         -- лучшее время выполнения, мс
    buffers    BIGINT       NOT NULL,          -- прочитано страниц по 8 КБ (из кэша + с диска)
    plan       TEXT         NOT NULL,          -- узлы плана сверху вниз
    measured_at TIMESTAMP   NOT NULL DEFAULT LOCALTIMESTAMP(0),
    PRIMARY KEY (stage, query_no)
);

-- краткая запись плана: «Limit → Index Scan [ix_iot_logs_patient_time]»
CREATE OR REPLACE FUNCTION lab7_plan_text(p jsonb) RETURNS TEXT AS $$
DECLARE s TEXT; c jsonb;
BEGIN
    s := p->>'Node Type';
    IF p ? 'Index Name' THEN s := s || ' [' || (p->>'Index Name') || ']'; END IF;
    IF p ? 'Relation Name' AND NOT p ? 'Index Name' THEN s := s || ' (' || (p->>'Relation Name') || ')'; END IF;
    IF p ? 'Plans' THEN
        FOR c IN SELECT jsonb_array_elements(p->'Plans') LOOP
            s := s || ' → ' || lab7_plan_text(c);
        END LOOP;
    END IF;
    RETURN s;
END $$ LANGUAGE plpgsql IMMUTABLE;

CREATE OR REPLACE FUNCTION lab7_measure(p_stage TEXT, p_no TEXT, p_title TEXT, p_sql TEXT)
RETURNS TABLE (query_no TEXT, ms NUMERIC, buffers BIGINT, plan TEXT) AS $$
DECLARE j jsonb; t NUMERIC; best NUMERIC; best_plan TEXT; best_buf BIGINT; i INT;
BEGIN
    FOR i IN 1..5 LOOP
        EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || p_sql INTO j;
        t := (j->0->>'Execution Time')::NUMERIC;
        IF best IS NULL OR t < best THEN
            best := t;
            best_plan := lab7_plan_text(j->0->'Plan');
            best_buf := COALESCE((j->0->'Plan'->>'Shared Hit Blocks')::BIGINT, 0)
                      + COALESCE((j->0->'Plan'->>'Shared Read Blocks')::BIGINT, 0);
        END IF;
    END LOOP;
    INSERT INTO lab7_results (stage, query_no, title, ms, buffers, plan)
    VALUES (p_stage, p_no, p_title, round(best, 3), best_buf, best_plan)
    ON CONFLICT ON CONSTRAINT lab7_results_pkey
    DO UPDATE SET ms = EXCLUDED.ms, buffers = EXCLUDED.buffers, plan = EXCLUDED.plan,
                  title = EXCLUDED.title, measured_at = LOCALTIMESTAMP(0);
    RETURN QUERY SELECT p_no, round(best, 3), best_buf, best_plan;
END $$ LANGUAGE plpgsql;

-- Набор типовых запросов системы. Член семьи для опыта – один из 500
-- нагрузочных пользователей (у него 6000 измерений из 3 млн).
CREATE OR REPLACE FUNCTION lab7_run(p_stage TEXT)
RETURNS TABLE (query_no TEXT, ms NUMERIC, buffers BIGINT, plan TEXT) AS $$
DECLARE pid INT := (SELECT p.id FROM patients p JOIN users u ON u.id = p.user_id
                     WHERE u.username = 'lab_user_250');
BEGIN
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q1', 'График пульса члена семьи за сутки',
        format($q$SELECT recorded_at, pulse_bpm, spo2_percent FROM iot_logs
                  WHERE patient_id = %s AND recorded_at >= LOCALTIMESTAMP - interval '24 hours'
                  ORDER BY recorded_at$q$, pid));
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q2', 'Последний пульс члена семьи',
        format($q$SELECT pulse_bpm, recorded_at FROM iot_logs
                  WHERE patient_id = %s ORDER BY recorded_at DESC LIMIT 1$q$, pid));
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q3', 'Давление по дням за 14 суток',
        format($q$SELECT date_trunc('day', recorded_at) AS day, round(avg(value)) FROM vital_signs
                  WHERE patient_id = %s AND type_code = 'BP_SYS'
                    AND recorded_at >= LOCALTIMESTAMP - interval '14 days'
                  GROUP BY 1 ORDER BY 1$q$, pid));
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q4', 'Необработанные оповещения члена семьи',
        format($q$SELECT id, level, message, created_at FROM alerts
                  WHERE patient_id = %s AND acknowledged_at IS NULL$q$, pid));
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q5', 'Дозы, которые пора принять (care_tick)',
        $q$SELECT id, prescription_id FROM medication_intakes
             WHERE status = 'PLANNED'
               AND scheduled_at BETWEEN LOCALTIMESTAMP - interval '12 hours' AND LOCALTIMESTAMP + interval '12 hours'$q$);
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q6', 'Назначения члена семьи и приемы за неделю',
        format($q$SELECT pr.drug_name, i.scheduled_at, i.status
                    FROM prescriptions pr JOIN medication_intakes i ON i.prescription_id = pr.id
                   WHERE pr.patient_id = %s AND pr.status = 'ACTIVE'
                     AND i.scheduled_at >= LOCALTIMESTAMP - interval '7 days'$q$, pid));
    RETURN QUERY SELECT * FROM lab7_measure(p_stage, 'Q7', 'Отчет: телеметрия всех за одни сутки',
        $q$SELECT count(*), round(avg(pulse_bpm), 1) FROM iot_logs
             WHERE recorded_at >= CURRENT_DATE - 5 AND recorded_at < CURRENT_DATE - 4$q$);
END $$ LANGUAGE plpgsql;
