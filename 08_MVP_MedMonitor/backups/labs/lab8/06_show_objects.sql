-- =====================================================================
--  Лаба 8. Показать все программные объекты базы clinic:
--  представления, функции, процедуры, триггеры – с примерами вызова.
--  \i /tmp/lab8/06_show_objects.sql
--  Изменения данных в примерах откатываются (ROLLBACK).
-- =====================================================================
\pset format aligned
\echo '=== 1. Представления (VIEW) ==='
SELECT table_name AS "представление" FROM information_schema.views
 WHERE table_schema = 'public' ORDER BY 1;

\echo '=== 2. Функции и процедуры (без функций расширения pgcrypto) ==='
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

\echo '=== 3. Триггеры ==='
SELECT event_object_table AS "таблица", trigger_name AS "триггер", action_timing AS "когда",
       string_agg(event_manipulation, ', ' ORDER BY event_manipulation) AS "на событие",
       substring(action_statement from 'FUNCTION (\w+)') AS "функция"
  FROM information_schema.triggers
 WHERE trigger_schema = 'public'
 GROUP BY 1, 2, 3, 5 ORDER BY 1, 2;

\echo '=== 4. Примеры: представления ==='
SELECT p.first_name AS "кто", v.product_name AS "лекарство", v.quantity AS "остаток",
       v.daily_use AS "в сутки", v.days_left AS "хватит на дней"
  FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id
 ORDER BY v.days_left NULLS LAST LIMIT 6;
SELECT * FROM v_member_status;

\echo '=== 5. Примеры: функции, которые вызывает приложение ==='
SELECT patient_id, name, relation, status, risk_score, bp, pulse FROM family_summary();   -- панель «Семья»
SELECT type_code, name, value, unit, source, in_norm FROM latest_vitals(2);              -- плитки показателей отца
SELECT * FROM get_threshold(4, 'BP_SYS', LOCALTIMESTAMP);                                 -- норма давления бабушки

\echo '=== 6. Примеры: триггеры в действии (в транзакции, затем откат) ==='
BEGIN;
\echo '--- vital_signs_validate (BEFORE INSERT): температура 51 °C отклоняется ---'
SAVEPOINT s1;
\set ON_ERROR_STOP 0
INSERT INTO vital_signs (patient_id, type_code, value, recorded_at, source, entered_by)
VALUES (4, 'TEMP', 51, LOCALTIMESTAMP(0), 'MANUAL', 1);
\set ON_ERROR_STOP 1
ROLLBACK TO SAVEPOINT s1;

\echo '--- vital_signs_check (AFTER INSERT): давление 172 вне нормы -> оповещение ---'
INSERT INTO vital_signs (patient_id, type_code, value, recorded_at, source, entered_by)
VALUES (2, 'BP_SYS', 172, LOCALTIMESTAMP(0), 'MANUAL', 1);
SELECT id, level, message, escalation_level FROM alerts ORDER BY id DESC LIMIT 1;

\echo '--- medication_intakes_stock (AFTER UPDATE): отметка «Принял» списывает дозу ---'
SELECT quantity AS "остаток до" FROM medicine_stock s JOIN products p ON p.id = s.product_id
 WHERE s.patient_id = 4 AND p.code = 'API-5';
UPDATE medication_intakes i SET status = 'TAKEN', marked_at = LOCALTIMESTAMP(0)
  FROM prescriptions p
 WHERE p.id = i.prescription_id AND p.patient_id = 4 AND p.drug_name = 'Апиксабан'
   AND i.id = (SELECT i2.id FROM medication_intakes i2 JOIN prescriptions p2 ON p2.id = i2.prescription_id
                WHERE p2.patient_id = 4 AND p2.drug_name = 'Апиксабан' AND i2.status IN ('PLANNED', 'MISSED')
                ORDER BY i2.scheduled_at LIMIT 1);
SELECT quantity AS "остаток после" FROM medicine_stock s JOIN products p ON p.id = s.product_id
 WHERE s.patient_id = 4 AND p.code = 'API-5';

\echo '--- alerts_initial_escalation (BEFORE INSERT): сигнал «Мне плохо» сразу уровень 2 ---'
INSERT INTO alerts (patient_id, level, message, metric_code) VALUES (4, 'CRITICAL', 'Мне плохо (демонстрация)', 'SOS');
SELECT id, level, message, escalation_level, escalated_at FROM alerts ORDER BY id DESC LIMIT 1;
ROLLBACK;

\echo '=== 7. Функции фоновых служб (их раз в минуту / 10 минут вызывает сервер) ==='
BEGIN;
SELECT care_tick()      AS "care_tick: план, пропуски, напоминания, эскалация";
SELECT assistant_tick() AS "assistant_tick: новых советов";
ROLLBACK;
