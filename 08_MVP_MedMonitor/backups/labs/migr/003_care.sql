-- =====================================================================
--  003. Лечение и аптечка: план приема лекарств, напоминания, пропуски,
--       остатки лекарств, корзина и заказы в аптеку, состояние членов семьи
-- =====================================================================

-- ---------- 1. План приема на ближайшие p_days суток ------------------
CREATE OR REPLACE FUNCTION plan_intakes(p_days INT DEFAULT 2, p_prescription INT DEFAULT NULL)
RETURNS INT AS $$
DECLARE v_count INT;
BEGIN
    INSERT INTO medication_intakes(prescription_id, scheduled_at)
    SELECT p.id, d.day + t.tm
      FROM prescriptions p
     CROSS JOIN LATERAL generate_series(GREATEST(p.start_date, CURRENT_DATE),
                                        LEAST(COALESCE(p.end_date, CURRENT_DATE + p_days), CURRENT_DATE + p_days),
                                        interval '1 day') AS d(day)
     CROSS JOIN LATERAL unnest(p.intake_times) AS t(tm)
     WHERE p.status = 'ACTIVE'
       AND (p_prescription IS NULL OR p.id = p_prescription)
       AND d.day + t.tm >= p.created_at
    ON CONFLICT (prescription_id, scheduled_at) DO NOTHING;
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RETURN v_count;
END $$ LANGUAGE plpgsql;

-- новое назначение сразу получает план; отмена удаляет будущие дозы
CREATE OR REPLACE FUNCTION trg_prescription_plan() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'INSERT' AND NEW.status = 'ACTIVE' THEN
        PERFORM plan_intakes(2, NEW.id);
    ELSIF TG_OP = 'UPDATE' AND OLD.status = 'ACTIVE' AND NEW.status <> 'ACTIVE' THEN
        DELETE FROM medication_intakes
         WHERE prescription_id = NEW.id AND status = 'PLANNED' AND scheduled_at > LOCALTIMESTAMP;
    END IF;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER prescriptions_plan
AFTER INSERT OR UPDATE OF status ON prescriptions
FOR EACH ROW EXECUTE FUNCTION trg_prescription_plan();

-- ---------- 2. Отметка о приеме (окно: 24 ч назад – 1 ч вперед) -------
CREATE OR REPLACE FUNCTION mark_intake(p_intake BIGINT, p_patient INT, p_status intake_status)
RETURNS BOOLEAN AS $$
    UPDATE medication_intakes i
       SET status = p_status, marked_at = LOCALTIMESTAMP(0)
      FROM prescriptions p
     WHERE i.id = p_intake AND p.id = i.prescription_id AND p.patient_id = p_patient
       AND p_status IN ('TAKEN', 'SKIPPED')
       AND i.scheduled_at BETWEEN LOCALTIMESTAMP - interval '24 hours' AND LOCALTIMESTAMP + interval '1 hour'
    RETURNING TRUE;
$$ LANGUAGE sql;

-- ---------- 3. Аптечка: списание принятой дозы и возврат при отмене ----
CREATE OR REPLACE FUNCTION trg_intake_stock() RETURNS trigger AS $$
DECLARE v_patient INT; v_product INT; v_units NUMERIC;
BEGIN
    SELECT patient_id, product_id, units_per_dose INTO v_patient, v_product, v_units
      FROM prescriptions WHERE id = NEW.prescription_id;
    IF v_product IS NULL THEN
        RETURN NULL;
    END IF;
    IF NEW.status = 'TAKEN' AND OLD.status <> 'TAKEN' THEN
        UPDATE medicine_stock SET quantity = GREATEST(quantity - v_units, 0), updated_at = LOCALTIMESTAMP(0)
         WHERE patient_id = v_patient AND product_id = v_product;
    ELSIF OLD.status = 'TAKEN' AND NEW.status <> 'TAKEN' THEN
        UPDATE medicine_stock SET quantity = quantity + v_units, updated_at = LOCALTIMESTAMP(0)
         WHERE patient_id = v_patient AND product_id = v_product;
    END IF;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER medication_intakes_stock
AFTER UPDATE OF status ON medication_intakes
FOR EACH ROW EXECUTE FUNCTION trg_intake_stock();

-- остаток в днях: количество ÷ суточный расход по активным назначениям
CREATE OR REPLACE VIEW v_medicine_stock AS
SELECT s.id, s.patient_id, s.product_id, pr.name AS product_name, pr.form, pr.strength, pr.unit,
       pr.pack_size, pr.price, s.quantity, s.min_days, s.updated_at,
       COALESCE(u.daily_use, 0) AS daily_use,
       CASE WHEN COALESCE(u.daily_use, 0) = 0 THEN NULL
            ELSE floor(s.quantity / u.daily_use)::INT END AS days_left
  FROM medicine_stock s
  JOIN products pr ON pr.id = s.product_id
  LEFT JOIN LATERAL (
        SELECT sum(cardinality(p.intake_times) * p.units_per_dose) AS daily_use
          FROM prescriptions p
         WHERE p.patient_id = s.patient_id AND p.product_id = s.product_id AND p.status = 'ACTIVE') u ON true;

-- ---------- 4. Корзина: пересчет суммы; получение заказа пополняет аптечку
CREATE OR REPLACE FUNCTION trg_order_recalc_total() RETURNS trigger AS $$
DECLARE v_order INT := COALESCE(NEW.order_id, OLD.order_id);
BEGIN
    UPDATE pharmacy_orders o
       SET total_amount = COALESCE((SELECT SUM(i.quantity * i.unit_price)
                                      FROM pharmacy_order_items i WHERE i.order_id = v_order), 0)
     WHERE o.id = v_order;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER pharmacy_order_items_total
AFTER INSERT OR UPDATE OR DELETE ON pharmacy_order_items
FOR EACH ROW EXECUTE FUNCTION trg_order_recalc_total();

CREATE OR REPLACE FUNCTION trg_order_received() RETURNS trigger AS $$
BEGIN
    IF NEW.status = 'RECEIVED' AND OLD.status <> 'RECEIVED' THEN
        INSERT INTO medicine_stock(patient_id, product_id, quantity)
        SELECT i.patient_id, i.product_id, sum(i.quantity * p.pack_size)
          FROM pharmacy_order_items i JOIN products p ON p.id = i.product_id
         WHERE i.order_id = NEW.id AND i.patient_id IS NOT NULL
         GROUP BY i.patient_id, i.product_id
        ON CONFLICT (patient_id, product_id)
        DO UPDATE SET quantity = medicine_stock.quantity + EXCLUDED.quantity, updated_at = LOCALTIMESTAMP(0);
        -- выводы помощника «заканчивается» по полученным лекарствам выполнены
        UPDATE assistant_insights a SET status = 'DONE', status_at = LOCALTIMESTAMP(0), status_by = NEW.created_by
          FROM pharmacy_order_items i
         WHERE i.order_id = NEW.id AND a.product_id = i.product_id AND a.patient_id = i.patient_id
           AND a.status IN ('NEW', 'SEEN');
    END IF;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER pharmacy_orders_received
AFTER UPDATE OF status ON pharmacy_orders
FOR EACH ROW EXECUTE FUNCTION trg_order_received();

-- ---------- 5. Служба сопровождения (сервер вызывает раз в минуту) -----
CREATE OR REPLACE FUNCTION care_tick() RETURNS JSON AS $$
DECLARE
    v_completed INT; v_planned INT; v_missed INT; v_alerts INT; v_reminders INT; v_escalated INT;
BEGIN
    UPDATE prescriptions SET status = 'COMPLETED', closed_at = LOCALTIMESTAMP(0)
     WHERE status = 'ACTIVE' AND end_date < CURRENT_DATE;
    GET DIAGNOSTICS v_completed = ROW_COUNT;

    v_planned := plan_intakes(2);

    -- доза, не отмеченная в течение 2 часов, считается пропущенной
    UPDATE medication_intakes SET status = 'MISSED'
     WHERE status = 'PLANNED' AND scheduled_at < LOCALTIMESTAMP - interval '2 hours';
    GET DIAGNOSTICS v_missed = ROW_COUNT;

    -- 3 пропуска одного препарата за 3 суток → оповещение (не чаще раза в 3 суток)
    INSERT INTO alerts(patient_id, level, message, metric_code, metric_value)
    SELECT p.patient_id, 'MEDIUM',
           format('Пропущено приемов препарата «%s» за 3 суток: %s', p.drug_name, count(*)),
           'ADHERENCE', count(*)
      FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
     WHERE i.status = 'MISSED' AND p.status = 'ACTIVE'
       AND i.scheduled_at > LOCALTIMESTAMP - interval '3 days'
     GROUP BY p.id, p.patient_id, p.drug_name
    HAVING count(*) >= 3
       AND NOT EXISTS (SELECT 1 FROM alerts a
                        WHERE a.patient_id = p.patient_id AND a.metric_code = 'ADHERENCE'
                          AND a.created_at > LOCALTIMESTAMP - interval '3 days'
                          AND a.message LIKE '%«' || p.drug_name || '»%');
    GET DIAGNOSTICS v_alerts = ROW_COUNT;

    -- напоминание о приеме в браузер или на телефон члена семьи
    WITH due AS (
        UPDATE medication_intakes i SET reminded_at = LOCALTIMESTAMP(0)
          FROM prescriptions p
         WHERE p.id = i.prescription_id AND i.status = 'PLANNED' AND i.reminded_at IS NULL
           AND i.scheduled_at BETWEEN LOCALTIMESTAMP - interval '30 minutes' AND LOCALTIMESTAMP
        RETURNING i.id, p.patient_id, p.drug_name, p.dosage, i.scheduled_at)
    SELECT count(pg_notify('medmon_events', json_build_object(
               'type', 'reminder', 'id', id, 'patientId', patient_id, 'level', 'LOW',
               'message', format('Пора принять: %s, %s (%s)', drug_name, dosage, to_char(scheduled_at, 'HH24:MI')),
               'metric', 'MEDICATION', 'escalation', 0, 'doctors', '[]'::json, 'createdAt', scheduled_at)::text))
      INTO v_reminders FROM due;

    v_escalated := escalate_alerts();

    RETURN json_build_object('completed', v_completed, 'planned', v_planned, 'missed', v_missed,
                             'alerts', v_alerts, 'reminders', v_reminders, 'escalated', v_escalated);
END $$ LANGUAGE plpgsql;

-- ---------- 6. Состояние члена семьи для панели «Семья» ----------------
-- Баллы внимания: критическое оповещение 40, высокое 15, прочие 4;
-- пропуск дозы за 7 суток 4; часы молчат дольше 12 часов 15;
-- новый вывод помощника высокого уровня 10, среднего 4
CREATE OR REPLACE VIEW v_member_status AS
WITH a AS (
    SELECT patient_id,
           count(*) FILTER (WHERE level = 'CRITICAL') AS crit,
           count(*) FILTER (WHERE level = 'HIGH')     AS high,
           count(*) FILTER (WHERE level IN ('MEDIUM', 'LOW')) AS other
      FROM alerts WHERE acknowledged_at IS NULL AND created_at > LOCALTIMESTAMP - interval '7 days'
     GROUP BY patient_id),
m AS (
    SELECT p.patient_id,
           count(*) FILTER (WHERE i.status = 'TAKEN')                AS taken,
           count(*) FILTER (WHERE i.status IN ('MISSED', 'SKIPPED')) AS missed
      FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
     WHERE i.scheduled_at > LOCALTIMESTAMP - interval '7 days' AND i.status <> 'PLANNED'
     GROUP BY p.patient_id),
d AS (
    SELECT patient_id, max(last_seen_at) AS last_seen
      FROM wearable_devices WHERE is_active GROUP BY patient_id),
ins AS (
    SELECT patient_id,
           count(*) FILTER (WHERE level >= 'HIGH')  AS high,
           count(*) FILTER (WHERE level = 'MEDIUM') AS medium,
           count(*) AS total
      FROM assistant_insights WHERE status IN ('NEW', 'SEEN') AND patient_id IS NOT NULL
     GROUP BY patient_id),
st AS (
    SELECT patient_id, count(*) AS low_stock
      FROM v_medicine_stock WHERE days_left IS NOT NULL AND days_left <= min_days
     GROUP BY patient_id),
x AS (
    SELECT pt.id AS patient_id,
           COALESCE(a.crit, 0) AS crit_alerts, COALESCE(a.high, 0) AS high_alerts,
           COALESCE(a.other, 0) AS other_alerts,
           COALESCE(m.taken, 0) AS intakes_taken, COALESCE(m.missed, 0) AS intakes_missed,
           d.patient_id IS NOT NULL AS has_device, d.last_seen,
           (d.patient_id IS NOT NULL AND (d.last_seen IS NULL OR d.last_seen < LOCALTIMESTAMP - interval '12 hours')) AS device_silent,
           COALESCE(ins.total, 0) AS open_insights, COALESCE(ins.high, 0) AS high_insights,
           COALESCE(ins.medium, 0) AS medium_insights, COALESCE(st.low_stock, 0) AS low_stock
      FROM patients pt
      LEFT JOIN a   ON a.patient_id = pt.id
      LEFT JOIN m   ON m.patient_id = pt.id
      LEFT JOIN d   ON d.patient_id = pt.id
      LEFT JOIN ins ON ins.patient_id = pt.id
      LEFT JOIN st  ON st.patient_id = pt.id)
SELECT x.*,
       CASE WHEN intakes_taken + intakes_missed = 0 THEN NULL
            ELSE round(100.0 * intakes_taken / (intakes_taken + intakes_missed)) END AS adherence,
       crit_alerts * 40 + high_alerts * 15 + other_alerts * 4 + LEAST(intakes_missed, 5) * 4
         + CASE WHEN device_silent THEN 15 ELSE 0 END + high_insights * 10 + medium_insights * 4 AS risk_score
  FROM x;
