-- =====================================================================
--  Лаба 8. Демонстрация для защиты (база clinic, демо-семья)
--  Изменения данных выполняются в транзакции и в конце откатываются
--  (ROLLBACK), поэтому скрипт можно запускать сколько угодно раз.
-- =====================================================================
\pset format aligned
\echo '=== п.6. History-таблицы ==='
BEGIN;
SET LOCAL app.user_name = 'alexey';                     -- кто работает (глава семьи)
-- UPDATE: глава семьи исправил остаток Бисопролола у отца
UPDATE medicine_stock SET quantity = quantity + 30
 WHERE patient_id = 2 AND product_id = (SELECT id FROM products WHERE code = 'BIS-5');
-- INSERT: новая индивидуальная норма давления
INSERT INTO medical_thresholds (patient_id, metric_code, min_value, max_value, set_by)
VALUES (2, 'BP_SYS', 100, 145, (SELECT id FROM users WHERE username = 'alexey'));
-- INSERT + DELETE: ошибочно добавленное назначение
INSERT INTO prescriptions (patient_id, drug_name, dosage, intake_times) VALUES (2, 'Тестовый препарат', '1 таб.', ARRAY['09:00']::time[]);
SET LOCAL app.user_name = 'ivanova.doc';                -- врач удаляет ошибочное назначение
DELETE FROM prescriptions WHERE drug_name = 'Тестовый препарат';

SELECT table_name AS "таблица", op_date AS "дата операции", op_type AS "тип", row_id AS "id строки",
       old_value AS "старое значение", new_value AS "новое значение", user_name AS "пользователь"
  FROM v_history_all ORDER BY op_date DESC, id DESC LIMIT 6;
ROLLBACK;

\echo '=== п.7. Скалярные функции ==='
SELECT p.first_name || ' (' || p.relation || ')' AS "член семьи",
       fn_member_age(p.id) AS "возраст",
       fn_adherence(p.id, 14) AS "приверженность за 14 дн, %",
       fn_taken_doses(p.id, CURRENT_DATE - 7, CURRENT_DATE) AS "принято доз за неделю",
       fn_measurements_count(p.id, 'BP_SYS', CURRENT_DATE - 30, CURRENT_DATE) AS "измерений давления за 30 дн",
       fn_spent(CURRENT_DATE - 180, CURRENT_DATE, p.id) AS "расходы на него за полгода, BYN"
  FROM patients p ORDER BY p.id;

SELECT o.id AS "заказ", o.status AS "статус", fn_order_total(o.id) AS "сумма",
       fn_discount_percent(o.id) AS "скидка, %", fn_order_to_pay(o.id) AS "к оплате"
  FROM pharmacy_orders o ORDER BY o.id;

SELECT fn_spent(CURRENT_DATE - 180, CURRENT_DATE) AS "расходы семьи за полгода, BYN",
       fn_days_left(4, (SELECT id FROM products WHERE code = 'API-5')) AS "Апиксабан у бабушки, дней";

\echo '=== п.8. Поиск: без параметров, с частью параметров, со всеми ==='
SELECT * FROM search_members();
SELECT * FROM search_members(p_icd10 => 'I');                                   -- болезни системы кровообращения
SELECT * FROM search_members(p_name => 'Рогаль', p_relation => 'отец', p_icd10 => 'I10',
                             p_age_from => 60, p_age_to => 80, p_open_alerts => TRUE);
SELECT order_id, placed_at, status, items, total, discount_pct, to_pay FROM search_orders(p_status => 'RECEIVED');
SELECT order_id, items, total FROM search_orders(p_product => 'Апиксабан', p_min_total => 50);
SELECT * FROM search_alerts(p_min_level => 'MEDIUM', p_from => CURRENT_DATE - 7) LIMIT 10;
SELECT * FROM search_products(p_category => 'Лекарство', p_price_to => 10);

\echo '=== п.8. Процедура поиска с курсором ==='
BEGIN;
CALL sp_search_members('members_cur', p_relation => 'бабушка');
FETCH ALL FROM members_cur;
COMMIT;

\echo '=== п.8. Отчеты ==='
SELECT * FROM report_adherence(CURRENT_DATE - 14, CURRENT_DATE);
SELECT * FROM report_pharmacy(CURRENT_DATE - 180, CURRENT_DATE);
SELECT * FROM report_vitals_monthly(2, CURRENT_DATE - 60, CURRENT_DATE);
CALL sp_build_monthly_report(CURRENT_DATE);
SELECT member AS "член семьи", adherence_pct AS "приверженность, %", taken_doses AS "доз", alerts AS "оповещений",
       measurements AS "измерений", spent AS "расходы, BYN" FROM report_monthly ORDER BY patient_id;
