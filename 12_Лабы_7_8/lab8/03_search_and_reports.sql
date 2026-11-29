-- =====================================================================
--  Лаба 8, п.8. Поиск по различным критериям и отчеты
--
--  В PostgreSQL процедура (CREATE PROCEDURE) не возвращает набор строк
--  как SELECT, поэтому «процедуры поиска» реализованы двумя способами:
--   1) табличные функции RETURNS TABLE – вызываются как обычная таблица:
--        SELECT * FROM search_orders(p_status => 'RECEIVED');
--   2) настоящая процедура с курсором (sp_search_members) – аналог
--      процедуры SQL Server, возвращающей результат:
--        BEGIN; CALL sp_search_members('cur', p_relation => 'отец');
--        FETCH ALL FROM cur; COMMIT;
--  У всех параметров значение по умолчанию NULL: можно передать все
--  критерии, часть или ни одного (тогда условие не применяется).
-- =====================================================================

-- ---------- 1. Поиск членов семьи ----------
CREATE OR REPLACE FUNCTION search_members(
    p_name        TEXT    DEFAULT NULL,   -- часть фамилии или имени
    p_relation    TEXT    DEFAULT NULL,   -- кем приходится: отец, мать…
    p_icd10       TEXT    DEFAULT NULL,   -- код заболевания или его начало: I10, E11
    p_age_from    INT     DEFAULT NULL,
    p_age_to      INT     DEFAULT NULL,
    p_open_alerts BOOLEAN DEFAULT NULL)   -- TRUE – только с необработанными оповещениями
RETURNS TABLE (id INT, full_name TEXT, relation VARCHAR, age INT, conditions TEXT, open_alerts BIGINT) AS $$
    SELECT p.id, p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, ''),
           p.relation, fn_member_age(p.id),
           (SELECT string_agg(c.icd10_code, ', ' ORDER BY c.icd10_code) FROM patient_conditions c WHERE c.patient_id = p.id),
           (SELECT count(*) FROM alerts a WHERE a.patient_id = p.id AND a.acknowledged_at IS NULL)
      FROM patients p
     WHERE (p_name IS NULL OR p.last_name ILIKE '%' || p_name || '%' OR p.first_name ILIKE '%' || p_name || '%')
       AND (p_relation IS NULL OR p.relation = p_relation)
       AND (p_icd10 IS NULL OR EXISTS (SELECT 1 FROM patient_conditions c
                                        WHERE c.patient_id = p.id AND c.icd10_code LIKE upper(p_icd10) || '%'))
       AND (p_age_from IS NULL OR fn_member_age(p.id) >= p_age_from)
       AND (p_age_to IS NULL OR fn_member_age(p.id) <= p_age_to)
       AND (p_open_alerts IS NULL OR p_open_alerts = EXISTS (SELECT 1 FROM alerts a
                                        WHERE a.patient_id = p.id AND a.acknowledged_at IS NULL))
     ORDER BY p.birth_date;
$$ LANGUAGE sql STABLE;

-- та же логика в виде процедуры, возвращающей курсор
CREATE OR REPLACE PROCEDURE sp_search_members(
    INOUT p_cur   REFCURSOR,
    p_name        TEXT    DEFAULT NULL,
    p_relation    TEXT    DEFAULT NULL,
    p_icd10       TEXT    DEFAULT NULL,
    p_age_from    INT     DEFAULT NULL,
    p_age_to      INT     DEFAULT NULL,
    p_open_alerts BOOLEAN DEFAULT NULL)
LANGUAGE plpgsql AS $$
BEGIN
    OPEN p_cur FOR SELECT * FROM search_members(p_name, p_relation, p_icd10, p_age_from, p_age_to, p_open_alerts);
END $$;

-- ---------- 2. Поиск заказов (история заказов) ----------
CREATE OR REPLACE FUNCTION search_orders(
    p_status    order_status DEFAULT NULL,
    p_from      DATE         DEFAULT NULL,  -- дата оформления с
    p_to        DATE         DEFAULT NULL,  -- по
    p_patient   INT          DEFAULT NULL,  -- для кого покупали
    p_product   TEXT         DEFAULT NULL,  -- часть названия товара
    p_min_total NUMERIC      DEFAULT NULL)
RETURNS TABLE (order_id INT, placed_at TIMESTAMP, created_by VARCHAR, status order_status, pharmacy VARCHAR,
               items TEXT, total NUMERIC, discount_pct NUMERIC, to_pay NUMERIC) AS $$
    SELECT o.id, o.placed_at, u.username, o.status, o.pharmacy,
           (SELECT string_agg(pr.name || ' × ' || i.quantity, '; ' ORDER BY pr.name)
              FROM pharmacy_order_items i JOIN products pr ON pr.id = i.product_id WHERE i.order_id = o.id),
           fn_order_total(o.id), fn_discount_percent(o.id), fn_order_to_pay(o.id)
      FROM pharmacy_orders o JOIN users u ON u.id = o.created_by
     WHERE (p_status IS NULL OR o.status = p_status)
       AND (p_from IS NULL OR o.placed_at >= p_from)
       AND (p_to IS NULL OR o.placed_at < p_to + 1)
       AND (p_patient IS NULL OR EXISTS (SELECT 1 FROM pharmacy_order_items i WHERE i.order_id = o.id AND i.patient_id = p_patient))
       AND (p_product IS NULL OR EXISTS (SELECT 1 FROM pharmacy_order_items i JOIN products pr ON pr.id = i.product_id
                                          WHERE i.order_id = o.id AND pr.name ILIKE '%' || p_product || '%'))
       AND (p_min_total IS NULL OR fn_order_total(o.id) >= p_min_total)
     ORDER BY o.created_at DESC;
$$ LANGUAGE sql STABLE;

-- ---------- 3. Поиск оповещений ----------
CREATE OR REPLACE FUNCTION search_alerts(
    p_patient   INT         DEFAULT NULL,
    p_min_level alert_level DEFAULT NULL,   -- не ниже уровня: HIGH → HIGH и CRITICAL
    p_from      DATE        DEFAULT NULL,
    p_to        DATE        DEFAULT NULL,
    p_only_open BOOLEAN     DEFAULT NULL,
    p_metric    TEXT        DEFAULT NULL)   -- PULSE, BP_SYS, SOS…
RETURNS TABLE (id INT, created_at TIMESTAMP, member TEXT, level alert_level, message TEXT,
               escalation SMALLINT, acknowledged_at TIMESTAMP) AS $$
    SELECT a.id, a.created_at, p.first_name || ' (' || p.relation || ')', a.level, a.message,
           a.escalation_level, a.acknowledged_at
      FROM alerts a JOIN patients p ON p.id = a.patient_id
     WHERE (p_patient IS NULL OR a.patient_id = p_patient)
       AND (p_min_level IS NULL OR a.level >= p_min_level)
       AND (p_from IS NULL OR a.created_at >= p_from)
       AND (p_to IS NULL OR a.created_at < p_to + 1)
       AND (p_only_open IS NOT TRUE OR a.acknowledged_at IS NULL)
       AND (p_metric IS NULL OR a.metric_code = p_metric)
     ORDER BY a.created_at DESC;
$$ LANGUAGE sql STABLE;

-- ---------- 4. Поиск в справочнике лекарств ----------
CREATE OR REPLACE FUNCTION search_products(
    p_text       TEXT    DEFAULT NULL,   -- название, код или код АТХ
    p_category   TEXT    DEFAULT NULL,   -- Лекарство / Расходник / Прибор
    p_price_from NUMERIC DEFAULT NULL,
    p_price_to   NUMERIC DEFAULT NULL)
RETURNS TABLE (id INT, code VARCHAR, name VARCHAR, category VARCHAR, strength VARCHAR, price NUMERIC) AS $$
    SELECT id, code, name, category, strength, price FROM products
     WHERE is_active
       AND (p_text IS NULL OR name ILIKE '%' || p_text || '%' OR code ILIKE p_text || '%' OR atc_code ILIKE p_text || '%')
       AND (p_category IS NULL OR category = p_category)
       AND (p_price_from IS NULL OR price >= p_price_from)
       AND (p_price_to IS NULL OR price <= p_price_to)
     ORDER BY name;
$$ LANGUAGE sql STABLE;

-- =====================================================================
--  Отчеты
-- =====================================================================

-- Приверженность лечению по членам семьи за период
CREATE OR REPLACE FUNCTION report_adherence(p_from DATE, p_to DATE)
RETURNS TABLE (member TEXT, drug TEXT, doses BIGINT, taken BIGINT, skipped BIGINT, missed BIGINT, adherence_pct NUMERIC) AS $$
    SELECT p.first_name || ' (' || p.relation || ')', pr.drug_name || ' ' || pr.dosage,
           count(*), count(*) FILTER (WHERE i.status = 'TAKEN'),
           count(*) FILTER (WHERE i.status = 'SKIPPED'), count(*) FILTER (WHERE i.status = 'MISSED'),
           round(100.0 * count(*) FILTER (WHERE i.status = 'TAKEN') / NULLIF(count(*), 0), 1)
      FROM medication_intakes i
      JOIN prescriptions pr ON pr.id = i.prescription_id
      JOIN patients p ON p.id = pr.patient_id
     WHERE i.status <> 'PLANNED' AND i.scheduled_at >= p_from AND i.scheduled_at < p_to + 1
     GROUP BY p.id, p.first_name, p.relation, pr.drug_name, pr.dosage
     ORDER BY 1, 2;
$$ LANGUAGE sql STABLE;

-- Отчет по аптечке: заказы за период с суммами и скидкой (его выгружает SSIS)
CREATE OR REPLACE FUNCTION report_pharmacy(p_from DATE, p_to DATE)
RETURNS TABLE (order_id INT, placed_at TIMESTAMP, created_by VARCHAR, status order_status, pharmacy VARCHAR,
               items TEXT, total NUMERIC, discount_pct NUMERIC, to_pay NUMERIC) AS $$
    SELECT * FROM search_orders(p_from => p_from, p_to => p_to)
     WHERE status IN ('PLACED', 'RECEIVED')
     ORDER BY placed_at;
$$ LANGUAGE sql STABLE;

-- Показатели члена семьи по месяцам: среднее, минимум, максимум, выходы за норму
CREATE OR REPLACE FUNCTION report_vitals_monthly(p_patient INT, p_from DATE, p_to DATE)
RETURNS TABLE (month TEXT, vital TEXT, unit VARCHAR, measurements BIGINT, avg_value NUMERIC,
               min_value NUMERIC, max_value NUMERIC, out_of_norm BIGINT) AS $$
    SELECT to_char(date_trunc('month', v.recorded_at), 'YYYY-MM'), t.name, t.unit, count(*),
           round(avg(v.value)::numeric, 1), round(min(v.value)::numeric, 1), round(max(v.value)::numeric, 1),
           count(*) FILTER (WHERE v.value < th.min_value OR v.value > th.max_value)
      FROM vital_signs v
      JOIN vital_types t ON t.code = v.type_code
      LEFT JOIN LATERAL get_threshold(v.patient_id, v.type_code, v.recorded_at) th ON true
     WHERE v.patient_id = p_patient AND v.recorded_at >= p_from AND v.recorded_at < p_to + 1
     GROUP BY 1, t.name, t.unit, t.sort_order
     ORDER BY 1, t.sort_order;
$$ LANGUAGE sql STABLE;

-- Сводный отчет за месяц сохраняется в таблицу процедурой
CREATE TABLE IF NOT EXISTS report_monthly (
    month          DATE         NOT NULL,
    patient_id     INTEGER      NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    member         TEXT         NOT NULL,
    adherence_pct  NUMERIC(5,1),
    taken_doses    INTEGER      NOT NULL DEFAULT 0,
    alerts         INTEGER      NOT NULL DEFAULT 0,
    measurements   INTEGER      NOT NULL DEFAULT 0,
    spent          NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (spent >= 0),
    built_at       TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0),
    PRIMARY KEY (month, patient_id)
);

CREATE OR REPLACE PROCEDURE sp_build_monthly_report(p_month DATE DEFAULT date_trunc('month', CURRENT_DATE)::date)
LANGUAGE plpgsql AS $$
DECLARE m1 DATE := date_trunc('month', p_month)::date;
        m2 DATE := (date_trunc('month', p_month) + interval '1 month - 1 day')::date;
BEGIN
    DELETE FROM report_monthly WHERE month = m1;
    INSERT INTO report_monthly (month, patient_id, member, adherence_pct, taken_doses, alerts, measurements, spent)
    SELECT m1, p.id, p.first_name || ' (' || p.relation || ')',
           (SELECT round(100.0 * count(*) FILTER (WHERE i.status = 'TAKEN') / NULLIF(count(*), 0), 1)
              FROM medication_intakes i JOIN prescriptions pr ON pr.id = i.prescription_id
             WHERE pr.patient_id = p.id AND i.status <> 'PLANNED' AND i.scheduled_at::date BETWEEN m1 AND m2),
           fn_taken_doses(p.id, m1, m2),
           (SELECT count(*) FROM alerts a WHERE a.patient_id = p.id AND a.created_at::date BETWEEN m1 AND m2),
           (SELECT count(*) FROM vital_signs v WHERE v.patient_id = p.id AND v.recorded_at::date BETWEEN m1 AND m2),
           fn_spent(m1, m2, p.id)
      FROM patients p;
END $$;
