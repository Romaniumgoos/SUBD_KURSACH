-- =====================================================================
--  Лаба 8, п.7. Скалярные функции для частых операций
--  Задание приводит примеры «прибыль, скидка, количество пройденных
--  процедур». В предметной области семейного помощника им соответствуют:
--    fn_member_age          – возраст члена семьи
--    fn_order_total         – сумма заказа
--    fn_discount_percent    – скидка на заказ (программа лояльности аптеки)
--    fn_order_to_pay        – сумма к оплате с учетом скидки
--    fn_spent               – расходы семьи (или одного человека) на аптечку за период
--    fn_taken_doses         – сколько доз принято за период («пройденные процедуры»)
--    fn_adherence           – приверженность лечению, %
--    fn_measurements_count  – число измерений показателя за период
--    fn_days_left           – на сколько дней хватит лекарства
-- =====================================================================

CREATE OR REPLACE FUNCTION fn_member_age(p_patient INT) RETURNS INT AS $$
    SELECT date_part('year', age(CURRENT_DATE, birth_date))::INT FROM patients WHERE id = p_patient;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION fn_order_total(p_order INT) RETURNS NUMERIC(10,2) AS $$
    SELECT COALESCE(sum(quantity * unit_price), 0)::NUMERIC(10,2)
      FROM pharmacy_order_items WHERE order_id = p_order;
$$ LANGUAGE sql STABLE;

-- Программа лояльности: 3 % от суммы 50 BYN, 5 % от 100 BYN;
-- +2 % постоянному покупателю (3 и более полученных заказа за 90 дней);
-- не более 7 %.
CREATE OR REPLACE FUNCTION fn_discount_percent(p_order INT) RETURNS NUMERIC(4,1) AS $$
DECLARE v_total NUMERIC; v_user INT; v_regular INT; v_pct NUMERIC := 0;
BEGIN
    SELECT fn_order_total(id), created_by INTO v_total, v_user FROM pharmacy_orders WHERE id = p_order;
    IF v_total IS NULL THEN
        RETURN 0;
    END IF;
    v_pct := CASE WHEN v_total >= 100 THEN 5 WHEN v_total >= 50 THEN 3 ELSE 0 END;
    SELECT count(*) INTO v_regular FROM pharmacy_orders
     WHERE created_by = v_user AND status = 'RECEIVED' AND id <> p_order
       AND received_at > LOCALTIMESTAMP - interval '90 days';
    IF v_regular >= 3 THEN
        v_pct := v_pct + 2;
    END IF;
    RETURN LEAST(v_pct, 7);
END $$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION fn_order_to_pay(p_order INT) RETURNS NUMERIC(10,2) AS $$
    SELECT round(fn_order_total(p_order) * (1 - fn_discount_percent(p_order) / 100), 2);
$$ LANGUAGE sql STABLE;

-- Расходы на аптечку за период (полученные заказы). Если указан член семьи –
-- только позиции, купленные для него.
CREATE OR REPLACE FUNCTION fn_spent(p_from DATE, p_to DATE, p_patient INT DEFAULT NULL)
RETURNS NUMERIC(10,2) AS $$
    SELECT COALESCE(sum(i.quantity * i.unit_price), 0)::NUMERIC(10,2)
      FROM pharmacy_orders o JOIN pharmacy_order_items i ON i.order_id = o.id
     WHERE o.status = 'RECEIVED' AND o.received_at::date BETWEEN p_from AND p_to
       AND (p_patient IS NULL OR i.patient_id = p_patient);
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION fn_taken_doses(p_patient INT, p_from DATE, p_to DATE) RETURNS INT AS $$
    SELECT count(*)::INT
      FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
     WHERE p.patient_id = p_patient AND i.status = 'TAKEN'
       AND i.scheduled_at::date BETWEEN p_from AND p_to;
$$ LANGUAGE sql STABLE;

-- доля принятых доз среди тех, срок которых наступил, %; NULL – назначений не было
CREATE OR REPLACE FUNCTION fn_adherence(p_patient INT, p_days INT DEFAULT 14) RETURNS NUMERIC(5,1) AS $$
    SELECT round(100.0 * count(*) FILTER (WHERE i.status = 'TAKEN') / NULLIF(count(*), 0), 1)
      FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
     WHERE p.patient_id = p_patient AND i.status <> 'PLANNED'
       AND i.scheduled_at > LOCALTIMESTAMP - make_interval(days => p_days);
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION fn_measurements_count(p_patient INT, p_type VARCHAR, p_from DATE, p_to DATE)
RETURNS INT AS $$
    SELECT count(*)::INT FROM vital_signs
     WHERE patient_id = p_patient AND type_code = p_type
       AND recorded_at >= p_from AND recorded_at < p_to + 1;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION fn_days_left(p_patient INT, p_product INT) RETURNS INT AS $$
    SELECT days_left FROM v_medicine_stock WHERE patient_id = p_patient AND product_id = p_product;
$$ LANGUAGE sql STABLE;
