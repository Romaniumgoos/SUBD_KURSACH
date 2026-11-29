-- =====================================================================
--  ПОКАЗ В pgAdmin. База clinic (сервер MedMonitor → Databases → clinic)
--
--  Как запускать: выдели мышкой ОДИН блок (от строки с номером до
--  следующей линии ====) и нажми F5. Результат — внизу на вкладке
--  Data Output, ошибки и сообщения — на вкладке Messages.
--  Если нажать F5 без выделения, выполнится весь файл и покажется
--  только последний результат — так делать не надо.
-- =====================================================================


-- =====================================================================
--  ЛАБА 7. ИНДЕКСЫ
-- =====================================================================

-- [7.1] Все индексы базы: вид, структура, определение, размер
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
 WHERE n.nspname = 'public' AND t.relname NOT LIKE '%_history'
   AND t.relname NOT IN ('schema_migrations', 'report_monthly', 'ssis_log')
 ORDER BY CASE WHEN x.indisprimary THEN 3 WHEN x.indisunique THEN 2 ELSE 1 END, t.relname, i.relname;
-- ---------------------------------------------------------------------

-- [7.2] Сколько раз каждый индекс использовался с момента запуска базы
SELECT relname AS "таблица", indexrelname AS "индекс", idx_scan AS "обращений"
  FROM pg_stat_user_indexes
 WHERE relname NOT LIKE '%_history'
 ORDER BY idx_scan DESC
 LIMIT 20;
-- ---------------------------------------------------------------------

-- [7.3] Индекс в работе: последний пульс отца.
--       Выдели все 3 строки и F5 — текстовый план. Ищи: Index Scan using ix_iot_logs_patient_time
--       Красивая схема плана: выдели только SELECT…LIMIT 1 (без строки EXPLAIN) и Shift+F7.
EXPLAIN ANALYZE
SELECT pulse_bpm, recorded_at FROM iot_logs
 WHERE patient_id = 2 ORDER BY recorded_at DESC LIMIT 1;
-- ---------------------------------------------------------------------

-- [7.4] Почему на маленькой таблице индекс не нужен: alerts ~ одна страница,
--       планировщик выбирает Seq Scan — прочитать целиком дешевле
EXPLAIN SELECT * FROM alerts WHERE patient_id = 2 AND acknowledged_at IS NULL;
-- ---------------------------------------------------------------------

--  Сравнение ДО / ПОСЛЕ на 3 млн строк — в базе medmon_lab,
--  файл ПОКАЗ_pgadmin_medmon_lab.sql (открыть Query Tool на базе medmon_lab).


-- =====================================================================
--  ЛАБА 8. ПРЕДСТАВЛЕНИЯ, ФУНКЦИИ, ПРОЦЕДУРЫ, ТРИГГЕРЫ
-- =====================================================================

-- [8.1] Представления
SELECT table_name AS "представление" FROM information_schema.views
 WHERE table_schema = 'public' ORDER BY 1;
-- ---------------------------------------------------------------------

-- [8.2] Функции и процедуры по видам (без функций расширения pgcrypto)
SELECT p.proname AS "имя",
       CASE p.prokind WHEN 'p' THEN 'процедура' ELSE
            CASE WHEN p.prorettype = 'trigger'::regtype THEN 'функция триггера'
                 WHEN p.proretset THEN 'табличная функция'
                 ELSE 'скалярная функция' END END AS "вид",
       pg_get_function_identity_arguments(p.oid) AS "параметры",
       l.lanname AS "язык"
  FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  JOIN pg_language l ON l.oid = p.prolang
  LEFT JOIN pg_depend d ON d.objid = p.oid AND d.deptype = 'e'
 WHERE n.nspname = 'public' AND d.objid IS NULL
 ORDER BY 2, 1;
-- ---------------------------------------------------------------------

-- [8.3] Триггеры: таблица, когда, на какое событие, какая функция
SELECT event_object_table AS "таблица", trigger_name AS "триггер", action_timing AS "когда",
       string_agg(event_manipulation, ', ' ORDER BY event_manipulation) AS "на событие",
       substring(action_statement from 'FUNCTION (\w+)') AS "функция"
  FROM information_schema.triggers
 WHERE trigger_schema = 'public'
 GROUP BY 1, 2, 3, 5 ORDER BY 1, 2;
-- ---------------------------------------------------------------------

-- [8.4] Представление v_medicine_stock: остатки и «хватит на N дней»
SELECT p.first_name AS "кто", v.product_name AS "лекарство", v.quantity AS "остаток",
       v.daily_use AS "в сутки", v.days_left AS "хватит на дней"
  FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id
 ORDER BY v.days_left NULLS LAST;
-- ---------------------------------------------------------------------

-- [8.5] Представление v_member_status: статус каждого члена семьи
SELECT * FROM v_member_status;
-- ---------------------------------------------------------------------

-- [8.6] Табличная функция family_summary() — панель «Семья» в приложении
SELECT patient_id, name, relation, status, risk_score, bp, pulse, glucose, steps
  FROM family_summary();
-- ---------------------------------------------------------------------

-- [8.7] Табличная функция latest_vitals(2) — последние показатели отца с проверкой нормы
SELECT type_code, name, value, unit, source, in_norm FROM latest_vitals(2);
-- ---------------------------------------------------------------------

-- [8.8] Скалярные функции (лаба 8, п.7) по каждому члену семьи
SELECT p.first_name || ' (' || p.relation || ')' AS "член семьи",
       fn_member_age(p.id) AS "возраст",
       fn_adherence(p.id, 14) AS "приверженность за 14 дн, %",
       fn_taken_doses(p.id, CURRENT_DATE - 7, CURRENT_DATE) AS "принято доз за неделю",
       fn_measurements_count(p.id, 'BP_SYS', CURRENT_DATE - 30, CURRENT_DATE) AS "измерений давления за 30 дн",
       fn_spent(CURRENT_DATE - 180, CURRENT_DATE, p.id) AS "расходы за полгода, BYN"
  FROM patients p ORDER BY p.id;
-- ---------------------------------------------------------------------

-- [8.9] Скалярные функции по заказам: сумма, скидка, к оплате
SELECT o.id AS "заказ", o.status AS "статус", fn_order_total(o.id) AS "сумма",
       fn_discount_percent(o.id) AS "скидка, %", fn_order_to_pay(o.id) AS "к оплате"
  FROM pharmacy_orders o ORDER BY o.id;
-- ---------------------------------------------------------------------

-- [8.10] Поиск без параметров — все члены семьи
SELECT * FROM search_members();
-- ---------------------------------------------------------------------

-- [8.11] Поиск с одним параметром — болезни системы кровообращения (МКБ-10 на I)
SELECT * FROM search_members(p_icd10 => 'I');
-- ---------------------------------------------------------------------

-- [8.12] Поиск со всеми параметрами сразу
SELECT * FROM search_members(p_name => 'Рогаль', p_relation => 'отец', p_icd10 => 'I10',
                             p_age_from => 60, p_age_to => 80, p_open_alerts => TRUE);
-- ---------------------------------------------------------------------

-- [8.13] Другие поиски: заказы с лекарством, оповещения за неделю, товары
SELECT order_id, items, total FROM search_orders(p_product => 'Апиксабан', p_min_total => 50);
-- ---------------------------------------------------------------------
SELECT * FROM search_alerts(p_min_level => 'MEDIUM', p_from => CURRENT_DATE - 7) LIMIT 10;
-- ---------------------------------------------------------------------
SELECT * FROM search_products(p_category => 'Лекарство', p_price_to => 10);
-- ---------------------------------------------------------------------

-- [8.14] Отчеты (табличные функции)
SELECT * FROM report_adherence(CURRENT_DATE - 14, CURRENT_DATE);
-- ---------------------------------------------------------------------
SELECT * FROM report_pharmacy(CURRENT_DATE - 180, CURRENT_DATE);
-- ---------------------------------------------------------------------

-- [8.15] ПРОЦЕДУРА отчета: собирает сводку за месяц в таблицу report_monthly.
--        Выдели обе строки и F5.
CALL sp_build_monthly_report(CURRENT_DATE);
SELECT member AS "член семьи", adherence_pct AS "приверженность, %", taken_doses AS "доз",
       alerts AS "оповещений", measurements AS "измерений", spent AS "расходы, BYN"
  FROM report_monthly ORDER BY patient_id;
-- ---------------------------------------------------------------------

-- [8.16] ПРОЦЕДУРА поиска с курсором. Выдели все 4 строки и F5.
BEGIN;
CALL sp_search_members('members_cur', p_relation => 'бабушка');
FETCH ALL FROM members_cur;
COMMIT;
-- ---------------------------------------------------------------------


-- =====================================================================
--  ТРИГГЕРЫ В ДЕЙСТВИИ.
--  Каждый пример: выдели блок от BEGIN до последнего SELECT, F5,
--  посмотри результат, потом выдели строку ROLLBACK и F5 —
--  изменения отменятся, база останется как была.
-- =====================================================================

-- [T1] BEFORE INSERT vital_signs_validate: температура 51 °C отклоняется.
--      Результат — ошибка на вкладке Messages. Это и есть работа триггера.
--      Данные не меняются, ROLLBACK не нужен.
INSERT INTO vital_signs (patient_id, type_code, value, recorded_at, source, entered_by)
VALUES (4, 'TEMP', 51, LOCALTIMESTAMP(0), 'MANUAL', 1);
-- ---------------------------------------------------------------------

-- [T2] AFTER INSERT vital_signs_check: давление 172 → сразу оповещение
BEGIN;
INSERT INTO vital_signs (patient_id, type_code, value, recorded_at, source, entered_by)
VALUES (2, 'BP_SYS', 172, LOCALTIMESTAMP(0), 'MANUAL', 1);
SELECT id, level, message, escalation_level FROM alerts ORDER BY id DESC LIMIT 1;

ROLLBACK;
-- ---------------------------------------------------------------------

-- [T3] AFTER UPDATE medication_intakes_stock: «Принял» → доза списывается из аптечки.
--      Сначала посмотри остаток (одна строка), потом блок BEGIN…SELECT, потом ROLLBACK.
SELECT quantity AS "остаток Апиксабана у бабушки" FROM medicine_stock s JOIN products p ON p.id = s.product_id
 WHERE s.patient_id = 4 AND p.code = 'API-5';

BEGIN;
UPDATE medication_intakes i SET status = 'TAKEN', marked_at = LOCALTIMESTAMP(0)
 WHERE i.id = (SELECT i2.id FROM medication_intakes i2 JOIN prescriptions p2 ON p2.id = i2.prescription_id
                WHERE p2.patient_id = 4 AND p2.drug_name = 'Апиксабан' AND i2.status IN ('PLANNED', 'MISSED')
                ORDER BY i2.scheduled_at LIMIT 1);
SELECT quantity AS "остаток после отметки «Принял»" FROM medicine_stock s JOIN products p ON p.id = s.product_id
 WHERE s.patient_id = 4 AND p.code = 'API-5';

ROLLBACK;
-- ---------------------------------------------------------------------

-- [T4] BEFORE INSERT alerts_initial_escalation: «Мне плохо» → сразу эскалация 2
BEGIN;
INSERT INTO alerts (patient_id, level, message, metric_code) VALUES (4, 'CRITICAL', 'Мне плохо (демонстрация)', 'SOS');
SELECT id, level, message, escalation_level, escalated_at FROM alerts ORDER BY id DESC LIMIT 1;

ROLLBACK;
-- ---------------------------------------------------------------------

-- [T5] History (лаба 8, п.6): изменения аптечки и нормы пишутся в журнал
BEGIN;
SET LOCAL app.user_name = 'alexey';
UPDATE medicine_stock SET quantity = quantity + 30
 WHERE patient_id = 2 AND product_id = (SELECT id FROM products WHERE code = 'BIS-5');
INSERT INTO medical_thresholds (patient_id, metric_code, min_value, max_value, set_by)
VALUES (2, 'BP_SYS', 100, 145, (SELECT id FROM users WHERE username = 'alexey'));
SELECT table_name AS "таблица", op_date AS "дата операции", op_type AS "тип", row_id AS "id строки",
       old_value AS "старое значение", new_value AS "новое значение", user_name AS "пользователь"
  FROM v_history_all ORDER BY op_date DESC, id DESC LIMIT 5;

ROLLBACK;
-- ---------------------------------------------------------------------

-- [T6] Если вдруг что-то пошло не так и пишет «current transaction is aborted» —
--      выдели эту строку и F5:
ROLLBACK;
