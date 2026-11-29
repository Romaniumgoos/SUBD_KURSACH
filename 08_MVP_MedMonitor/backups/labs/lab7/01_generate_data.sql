-- =====================================================================
--  Лаба 7. Шаг 1. Нагрузочные данные для опыта с индексами
--  База: medmon_lab (структура курсового проекта + демо-семья).
--
--  В демо-семье 4 человека и ~9 тыс. измерений часов: на таком объеме
--  PostgreSQL все равно читает таблицы целиком, и разницы от индексов
--  не видно. Поэтому имитируем сервис, которым пользуются 500 человек
--  (например, 120–150 семей):
--    iot_logs           – 3 000 000 измерений часов (каждые 5 минут, ~21 сутки)
--    vital_signs        –   300 000 записей давления и сахара
--    alerts             –   300 000 оповещений, из них ~0,5 % не обработаны
--    prescriptions      –     1 000 назначений
--    medication_intakes –   600 000 приемов лекарств
--  Время выполнения: 1–3 минуты.
-- =====================================================================
\timing on
-- Отключаем триггеры и проверку внешних ключей на время массовой загрузки:
-- иначе каждый пульс проверялся бы по норме и порождал оповещения,
-- а план приема строился бы триггером. Данные заведомо согласованы.
SET session_replication_role = replica;

-- ---------- 500 пользователей сервиса ----------
INSERT INTO users (username, password_hash, email, role)
SELECT 'lab_user_' || g,
       '$2a$06$labxxxxxxxxxxxxxxxxxxuMbVd6Vp2zZ0f7VHbV3xNtq5Uq0lXG9C', -- хэш-заглушка, вход не нужен
       'lab' || g || '@example.com', 'PATIENT'
  FROM generate_series(1, 500) g;

INSERT INTO patients (user_id, first_name, last_name, relation, birth_date, gender)
SELECT u.id, 'Тест' || g, 'Пользователь' || g,
       (ARRAY['отец','мать','бабушка','дедушка','член семьи'])[1 + g % 5],
       DATE '1940-01-01' + (g * 37 % 25000),
       CASE WHEN g % 2 = 0 THEN 'F' ELSE 'M' END
  FROM generate_series(1, 500) g
  JOIN users u ON u.username = 'lab_user_' || g;

CREATE TEMP TABLE lab_p AS
SELECT p.id AS patient_id, row_number() OVER (ORDER BY p.id) AS n
  FROM patients p JOIN users u ON u.id = p.user_id WHERE u.username LIKE 'lab_user_%';

INSERT INTO wearable_devices (patient_id, device_uid, api_key_hash, model)
SELECT patient_id, 'LAB-' || patient_id, 'x', 'Galaxy Watch (нагрузочный тест)' FROM lab_p;

-- ---------- 3 млн измерений часов ----------
-- Внешний цикл – время, внутренний – пользователи: строки ложатся в таблицу
-- в порядке поступления, как при реальной работе (важно для индекса BRIN).
INSERT INTO iot_logs (patient_id, device_id, pulse_bpm, spo2_percent, steps, recorded_at, received_at)
SELECT p.patient_id, 'LAB-' || p.patient_id,
       (62 + 25 * random())::int,
       (94 + 5 * random())::int,
       CASE WHEN t.k % 12 = 0 THEN (random() * 9000)::int END,
       t.ts, t.ts
  FROM (SELECT k, date_trunc('minute', LOCALTIMESTAMP) - (6000 - k) * interval '5 minutes' AS ts
          FROM generate_series(1, 6000) k) t
 CROSS JOIN lab_p p;

-- ---------- 300 тыс. показателей: давление (2 раза в день) и сахар ----------
INSERT INTO vital_signs (patient_id, type_code, value, recorded_at, received_at, source, device_id)
SELECT p.patient_id, c.code,
       CASE c.code WHEN 'BP_SYS' THEN 115 + 35 * random()
                   WHEN 'BP_DIA' THEN 70 + 20 * random()
                   ELSE round((4.5 + 6 * random())::numeric, 1) END,
       ts, ts, 'DEVICE', 'LAB-' || p.patient_id
  FROM lab_p p
 CROSS JOIN generate_series(1, 200) d
 CROSS JOIN (VALUES ('BP_SYS'), ('BP_DIA'), ('GLUCOSE')) c(code)
 CROSS JOIN LATERAL (SELECT date_trunc('hour', LOCALTIMESTAMP) - d * interval '12 hours'
                            + (p.n % 50) * interval '1 minute' AS ts) x;

-- ---------- 300 тыс. оповещений за 90 суток; не обработаны ~0,5 % ----------
INSERT INTO alerts (patient_id, level, message, metric_code, metric_value, created_at,
                    acknowledged_by, acknowledged_at)
SELECT p.patient_id,
       (CASE WHEN r < 0.70 THEN 'LOW' WHEN r < 0.90 THEN 'MEDIUM' WHEN r < 0.97 THEN 'HIGH' ELSE 'CRITICAL' END)::alert_level,
       'Нагрузочное оповещение', 'PULSE', 110, ts,
       CASE WHEN open THEN NULL ELSE 1 END,
       CASE WHEN open THEN NULL ELSE ts + interval '20 minutes' END
  FROM (SELECT 1 + g % 500 AS n,
               random() AS r,
               LOCALTIMESTAMP - random() * interval '90 days' AS ts,
               random() < 0.005 AS open
          FROM generate_series(1, 300000) g) a
  JOIN lab_p p USING (n);

-- ---------- назначения и 600 тыс. приемов (2 раза в день, 300 суток) ----------
INSERT INTO prescriptions (patient_id, drug_name, dosage, intake_times, start_date, status)
SELECT patient_id, d.name, d.dose, ARRAY['08:00', '20:00']::time[], CURRENT_DATE - 300, 'ACTIVE'
  FROM lab_p
 CROSS JOIN (VALUES ('Бисопролол', '5 мг'), ('Аторвастатин', '20 мг')) d(name, dose);

INSERT INTO medication_intakes (prescription_id, scheduled_at, status, marked_at)
SELECT pr.id, s.ts,
       st.status::intake_status,
       CASE WHEN st.status IN ('TAKEN', 'SKIPPED') THEN s.ts + interval '10 minutes' END
  FROM prescriptions pr
  JOIN lab_p USING (patient_id)
 CROSS JOIN generate_series(0, 299) d
 CROSS JOIN (VALUES (time '08:00'), (time '20:00')) tm(t)
 CROSS JOIN LATERAL (SELECT (CURRENT_DATE - 298 + d) + tm.t AS ts) s
 CROSS JOIN LATERAL (SELECT CASE WHEN s.ts > LOCALTIMESTAMP THEN 'PLANNED'
                                 WHEN random() < 0.9 THEN 'TAKEN' ELSE 'MISSED' END AS status) st;

SET session_replication_role = origin;

-- Обновить статистику: по ней планировщик выбирает между Seq Scan и индексом
VACUUM ANALYZE;

SELECT 'iot_logs' AS "таблица", count(*) AS "строк", pg_size_pretty(pg_total_relation_size('iot_logs')) AS "размер" FROM iot_logs
UNION ALL SELECT 'vital_signs', count(*), pg_size_pretty(pg_total_relation_size('vital_signs')) FROM vital_signs
UNION ALL SELECT 'alerts', count(*), pg_size_pretty(pg_total_relation_size('alerts')) FROM alerts
UNION ALL SELECT 'medication_intakes', count(*), pg_size_pretty(pg_total_relation_size('medication_intakes')) FROM medication_intakes
UNION ALL SELECT 'prescriptions', count(*), pg_size_pretty(pg_total_relation_size('prescriptions')) FROM prescriptions;
