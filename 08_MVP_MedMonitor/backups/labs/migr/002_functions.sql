-- =====================================================================
--  002. Справочные данные, нормы, проверка показателей, оповещения
--       с эскалацией, защита учетных записей
-- =====================================================================

-- ---------- Справочник показателей (коды LOINC) -----------------------
INSERT INTO vital_types(code, loinc_code, name, unit, category, valid_min, valid_max, decimals, sort_order) VALUES
 ('PULSE',     '8867-4',  'Пульс',                         'уд/мин',     'VITAL',     20,   300, 0,  1),
 ('SPO2',      '59408-5', 'Сатурация SpO2',                '%',          'VITAL',     50,   100, 0,  2),
 ('BP_SYS',    '8480-6',  'Давление систолическое',        'мм рт. ст.', 'VITAL',     50,   280, 0,  3),
 ('BP_DIA',    '8462-4',  'Давление диастолическое',       'мм рт. ст.', 'VITAL',     30,   180, 0,  4),
 ('GLUCOSE',   '15074-8', 'Глюкоза крови',                 'ммоль/л',    'VITAL',    1.0,  35.0, 1,  5),
 ('TEMP',      '8310-5',  'Температура тела',              '°C',         'VITAL',     33,    43, 1,  6),
 ('WEIGHT',    '29463-7', 'Масса тела',                    'кг',         'VITAL',      2,   350, 1,  7),
 ('RESP_RATE', '9279-1',  'Частота дыхания',               'в мин',      'VITAL',      4,    60, 0,  8),
 ('HRV',       '80404-7', 'Вариабельность пульса (RMSSD)', 'мс',         'VITAL',      3,   300, 0,  9),
 ('SKIN_TEMP', '39106-0', 'Температура кожи',              '°C',         'VITAL',     25,    40, 1, 10),
 ('STEPS',     '41950-7', 'Шаги за сутки',                 'шаг',        'ACTIVITY',   0, 200000, 0, 11),
 ('CALORIES',  '41981-2', 'Энергозатраты за сутки',        'ккал',       'ACTIVITY',   0, 10000, 0, 12),
 ('DISTANCE',  '41953-1', 'Пройдено за сутки',             'км',         'ACTIVITY',   0,   100, 2, 13),
 ('FLOORS',    '93830-8', 'Этажей за сутки',               'этаж',       'ACTIVITY',   0,   500, 0, 14),
 ('HBA1C',     '4548-4',  'Гликированный гемоглобин',      '%',          'LAB',        3,    20, 1, 20),
 ('CHOL',      '2093-3',  'Холестерин общий',              'ммоль/л',    'LAB',        1,    20, 1, 21),
 ('LDL',       '13457-7', 'Холестерин ЛПНП',               'ммоль/л',    'LAB',      0.1,    15, 1, 22),
 ('HGB',       '718-7',   'Гемоглобин',                    'г/л',        'LAB',       30,   250, 0, 23),
 ('CREAT',     '2160-0',  'Креатинин',                     'мкмоль/л',   'LAB',       10,  1500, 0, 24),
 ('TSH',       '3016-3',  'ТТГ',                           'мЕд/л',      'LAB',     0.01,   100, 2, 25),
 ('INR',       '6301-6',  'МНО',                           '',           'LAB',      0.5,    10, 1, 26);

-- общие нормы (patient_id = NULL); индивидуальные задает врач или глава семьи
INSERT INTO medical_thresholds(patient_id, metric_code, min_value, max_value, valid_from) VALUES
 (NULL, 'PULSE',      50,  100, '2026-01-01'), (NULL, 'SPO2',     94,  100, '2026-01-01'),
 (NULL, 'BP_SYS',     90,  140, '2026-01-01'), (NULL, 'BP_DIA',   60,   90, '2026-01-01'),
 (NULL, 'GLUCOSE',   3.9,  7.8, '2026-01-01'), (NULL, 'TEMP',   35.5, 37.5, '2026-01-01'),
 (NULL, 'RESP_RATE',  12,   20, '2026-01-01'), (NULL, 'HBA1C',   4.0,  6.0, '2026-01-01'),
 (NULL, 'CHOL',      3.0,  5.2, '2026-01-01'), (NULL, 'LDL',     0.5,  3.0, '2026-01-01'),
 (NULL, 'HGB',       120,  160, '2026-01-01'), (NULL, 'CREAT',    50,  110, '2026-01-01'),
 (NULL, 'TSH',       0.4,  4.0, '2026-01-01'), (NULL, 'INR',     0.8,  1.2, '2026-01-01');

-- ---------- 1. Действующая норма: индивидуальная приоритетнее общей ----
CREATE OR REPLACE FUNCTION get_threshold(p_patient INT, p_metric VARCHAR, p_at TIMESTAMP)
RETURNS TABLE (min_value DOUBLE PRECISION, max_value DOUBLE PRECISION) AS $$
    SELECT t.min_value, t.max_value
      FROM medical_thresholds t
     WHERE t.metric_code = p_metric
       AND (t.patient_id = p_patient OR t.patient_id IS NULL)
       AND p_at >= t.valid_from AND (t.valid_to IS NULL OR p_at < t.valid_to)
     ORDER BY t.patient_id NULLS LAST, t.valid_from DESC
     LIMIT 1;
$$ LANGUAGE sql STABLE;

-- ---------- 2. Уровень по относительному отклонению от границы нормы ---
CREATE OR REPLACE FUNCTION alert_level_for(p_value DOUBLE PRECISION,
                                           p_min DOUBLE PRECISION,
                                           p_max DOUBLE PRECISION) RETURNS alert_level AS $$
DECLARE dev DOUBLE PRECISION;
BEGIN
    dev := CASE WHEN p_value < p_min THEN (p_min - p_value) / p_min
                ELSE (p_value - p_max) / p_max END;
    RETURN CASE WHEN dev >= 0.20 THEN 'CRITICAL'::alert_level
                WHEN dev >= 0.10 THEN 'HIGH'::alert_level
                WHEN dev >= 0.05 THEN 'MEDIUM'::alert_level
                ELSE 'LOW'::alert_level END;
END $$ LANGUAGE plpgsql IMMUTABLE;

-- ---------- 3. Оповещения по потоку смарт-часов -----------------------
CREATE OR REPLACE FUNCTION trg_iot_check_vitals() RETURNS trigger AS $$
DECLARE th RECORD;
BEGIN
    IF NEW.pulse_bpm IS NOT NULL THEN
        SELECT * INTO th FROM get_threshold(NEW.patient_id, 'PULSE', NEW.recorded_at);
        IF FOUND AND (NEW.pulse_bpm < th.min_value OR NEW.pulse_bpm > th.max_value) THEN
            INSERT INTO alerts(patient_id, level, message, metric_code, metric_value, created_at)
            VALUES (NEW.patient_id, alert_level_for(NEW.pulse_bpm, th.min_value, th.max_value),
                    format('Пульс %s уд/мин вне нормы [%s–%s]', NEW.pulse_bpm, th.min_value, th.max_value),
                    'PULSE', NEW.pulse_bpm, NEW.recorded_at);
        END IF;
    END IF;
    IF NEW.spo2_percent IS NOT NULL THEN
        SELECT * INTO th FROM get_threshold(NEW.patient_id, 'SPO2', NEW.recorded_at);
        IF FOUND AND NEW.spo2_percent < th.min_value THEN
            INSERT INTO alerts(patient_id, level, message, metric_code, metric_value, created_at)
            VALUES (NEW.patient_id, alert_level_for(NEW.spo2_percent, th.min_value, th.max_value),
                    format('SpO2 %s%% ниже нормы (%s%%)', NEW.spo2_percent, th.min_value),
                    'SPO2', NEW.spo2_percent, NEW.recorded_at);
        END IF;
    END IF;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER iot_logs_check_vitals
AFTER INSERT ON iot_logs
FOR EACH ROW EXECUTE FUNCTION trg_iot_check_vitals();

-- ---------- 4. Проверка значения показателя по возможному диапазону -----
CREATE OR REPLACE FUNCTION trg_vital_validate() RETURNS trigger AS $$
DECLARE t vital_types%ROWTYPE;
BEGIN
    SELECT * INTO t FROM vital_types WHERE code = NEW.type_code;
    IF NEW.value < t.valid_min OR NEW.value > t.valid_max THEN
        RAISE EXCEPTION '%: значение % вне допустимого диапазона %–% %',
            t.name, NEW.value, t.valid_min, t.valid_max, t.unit
            USING ERRCODE = 'check_violation', CONSTRAINT = 'vital_signs_value_range';
    END IF;
    NEW.value := round(NEW.value::numeric, t.decimals);
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER vital_signs_validate
BEFORE INSERT OR UPDATE OF value, type_code ON vital_signs
FOR EACH ROW EXECUTE FUNCTION trg_vital_validate();

-- ---------- 5. Оповещение при выходе показателя за норму ---------------
CREATE OR REPLACE FUNCTION trg_vital_check() RETURNS trigger AS $$
DECLARE th RECORD; t vital_types%ROWTYPE;
BEGIN
    SELECT * INTO t FROM vital_types WHERE code = NEW.type_code;
    IF t.category = 'ACTIVITY' THEN
        RETURN NULL;                         -- активность оценивает помощник, а не нормы
    END IF;
    SELECT * INTO th FROM get_threshold(NEW.patient_id, NEW.type_code, NEW.recorded_at);
    IF FOUND AND (NEW.value < th.min_value OR NEW.value > th.max_value) THEN
        INSERT INTO alerts(patient_id, level, message, metric_code, metric_value, created_at)
        VALUES (NEW.patient_id,
                CASE WHEN t.category = 'LAB' THEN 'LOW'::alert_level      -- анализ – повод обсудить с врачом
                     ELSE alert_level_for(NEW.value, th.min_value, th.max_value) END,
                format('%s %s %s вне нормы [%s–%s]%s', t.name, NEW.value, t.unit, th.min_value, th.max_value,
                       CASE NEW.source WHEN 'MANUAL' THEN ' (дневник)'
                                       WHEN 'DEVICE' THEN ' (медицинский прибор)' ELSE '' END),
                NEW.type_code, NEW.value, NEW.recorded_at);
    END IF;
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER vital_signs_check
AFTER INSERT ON vital_signs
FOR EACH ROW EXECUTE FUNCTION trg_vital_check();

-- ---------- 6. Единое представление всех показателей -------------------
CREATE VIEW v_vital_signs AS
SELECT patient_id, 'PULSE'::varchar AS type_code, pulse_bpm::double precision AS value,
       recorded_at, 'WATCH'::vital_source AS source, device_id
  FROM iot_logs WHERE pulse_bpm IS NOT NULL
UNION ALL
SELECT patient_id, 'SPO2', spo2_percent, recorded_at, 'WATCH', device_id
  FROM iot_logs WHERE spo2_percent IS NOT NULL
UNION ALL
SELECT patient_id, 'STEPS', max(steps), max(recorded_at), 'WATCH', max(device_id)
  FROM iot_logs WHERE steps IS NOT NULL
 GROUP BY patient_id, recorded_at::date                -- шаги – накопительно за сутки
UNION ALL
SELECT patient_id, type_code, value, recorded_at, source, device_id
  FROM vital_signs;

-- ---------- 7. Последнее значение каждого показателя с нормой ----------
CREATE OR REPLACE FUNCTION latest_vitals(p_patient INT)
RETURNS TABLE (type_code VARCHAR, name VARCHAR, unit VARCHAR, decimals SMALLINT, category vital_category,
               value DOUBLE PRECISION, recorded_at TIMESTAMP, source vital_source,
               min_value DOUBLE PRECISION, max_value DOUBLE PRECISION, in_norm BOOLEAN) AS $$
    SELECT t.code, t.name, t.unit, t.decimals, t.category, l.value, l.recorded_at, l.source,
           th.min_value, th.max_value,
           CASE WHEN th.min_value IS NULL THEN NULL ELSE l.value BETWEEN th.min_value AND th.max_value END
      FROM vital_types t
      CROSS JOIN LATERAL (SELECT v.value, v.recorded_at, v.source FROM v_vital_signs v
                           WHERE v.patient_id = p_patient AND v.type_code = t.code
                           ORDER BY v.recorded_at DESC LIMIT 1) l
      LEFT JOIN LATERAL get_threshold(p_patient, t.code, l.recorded_at) th ON true
     ORDER BY t.sort_order;
$$ LANGUAGE sql STABLE;

-- ---------- 8. Эскалация оповещений -----------------------------------
-- Критическое оповещение и кнопка «Мне плохо» сразу адресуются главе
-- семьи и семейному врачу (уровень эскалации 2)
CREATE OR REPLACE FUNCTION trg_alert_initial_escalation() RETURNS trigger AS $$
BEGIN
    IF NEW.level = 'CRITICAL' AND NEW.escalation_level = 0 THEN
        NEW.escalation_level := 2;
        NEW.escalated_at := NEW.created_at;
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER alerts_initial_escalation
BEFORE INSERT ON alerts
FOR EACH ROW EXECUTE FUNCTION trg_alert_initial_escalation();

-- Публикация события в канал medmon_events (LISTEN на сервере → браузеры)
CREATE OR REPLACE FUNCTION notify_alert(a alerts, p_type VARCHAR) RETURNS VOID AS $$
    SELECT pg_notify('medmon_events', json_build_object(
        'type', p_type, 'id', a.id, 'patientId', a.patient_id,
        'level', a.level, 'message', a.message, 'metric', a.metric_code,
        'escalation', a.escalation_level,
        'doctors', (SELECT COALESCE(json_agg(pd.doctor_id), '[]'::json)
                      FROM patient_doctor pd WHERE pd.patient_id = a.patient_id),
        'createdAt', a.created_at)::text);
$$ LANGUAGE sql;

CREATE OR REPLACE FUNCTION trg_alert_notify() RETURNS trigger AS $$
BEGIN
    PERFORM notify_alert(NEW, 'alert');
    RETURN NULL;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER alerts_notify
AFTER INSERT ON alerts
FOR EACH ROW EXECUTE FUNCTION trg_alert_notify();

-- Плановая эскалация (вызывается службой сопровождения раз в минуту):
-- не подтвержденное членом семьи за 15 минут – главе семьи; высокое,
-- не принятое главой семьи за 60 минут, – семейному врачу
CREATE OR REPLACE FUNCTION escalate_alerts() RETURNS INT AS $$
DECLARE n INT := 0; a alerts;
BEGIN
    FOR a IN
        UPDATE alerts SET escalation_level = 1, escalated_at = LOCALTIMESTAMP(0)
         WHERE escalation_level = 0 AND acknowledged_at IS NULL AND patient_seen_at IS NULL
           AND level >= 'MEDIUM' AND created_at < LOCALTIMESTAMP - interval '15 minutes'
           AND created_at > LOCALTIMESTAMP - interval '1 day'
        RETURNING *
    LOOP
        PERFORM notify_alert(a, 'escalation'); n := n + 1;
    END LOOP;
    FOR a IN
        UPDATE alerts SET escalation_level = 2, escalated_at = LOCALTIMESTAMP(0)
         WHERE escalation_level = 1 AND acknowledged_at IS NULL AND level >= 'HIGH'
           AND escalated_at < LOCALTIMESTAMP - interval '60 minutes'
           AND created_at > LOCALTIMESTAMP - interval '1 day'
        RETURNING *
    LOOP
        PERFORM notify_alert(a, 'escalation'); n := n + 1;
    END LOOP;
    RETURN n;
END $$ LANGUAGE plpgsql;

-- ---------- 9. Защита учетных записей ---------------------------------
CREATE OR REPLACE FUNCTION check_password(p_username VARCHAR, p_password VARCHAR)
RETURNS TABLE (id INT, username VARCHAR, role user_role) AS $$
    SELECT u.id, u.username, u.role
      FROM users u
     WHERE u.username = p_username AND u.is_active
       AND (u.locked_until IS NULL OR u.locked_until < now())
       AND u.password_hash = crypt(p_password, u.password_hash);
$$ LANGUAGE sql STABLE;

-- после 5 неудачных попыток подряд учетная запись блокируется на 15 минут
CREATE OR REPLACE FUNCTION register_failed_login(p_username VARCHAR)
RETURNS TIMESTAMP AS $$
    UPDATE users
       SET failed_logins = CASE WHEN failed_logins + 1 >= 5 THEN 0 ELSE failed_logins + 1 END,
           locked_until  = CASE WHEN failed_logins + 1 >= 5
                                THEN now() + interval '15 minutes' ELSE locked_until END
     WHERE username = p_username
       AND (locked_until IS NULL OR locked_until < now())
    RETURNING locked_until;
$$ LANGUAGE sql;

CREATE OR REPLACE FUNCTION purge_expired_tokens() RETURNS INT AS $$
DECLARE n INT;
BEGIN
    DELETE FROM auth_sessions WHERE expires_at < now() - interval '7 days'
                                 OR revoked_at < now() - interval '7 days';
    GET DIAGNOSTICS n = ROW_COUNT;
    DELETE FROM password_resets WHERE expires_at < now() - interval '1 day';
    RETURN n;
END $$ LANGUAGE plpgsql;
-- ---------- Справочник МКБ-10 (хронические заболевания) -------------
INSERT INTO icd10(code, title) VALUES
('I10', 'Эссенциальная (первичная) гипертензия'),
('I11.9', 'Гипертензивная болезнь с преимущественным поражением сердца без сердечной недостаточности'),
('I20.8', 'Другие формы стенокардии (стабильная стенокардия напряжения)'),
('I25.1', 'Атеросклеротическая болезнь сердца'),
('I48.9', 'Фибрилляция и трепетание предсердий неуточненные'),
('I49.9', 'Нарушение сердечного ритма неуточненное'),
('I50.0', 'Застойная сердечная недостаточность'),
('E03.9', 'Гипотиреоз неуточненный'),
('E11.9', 'Сахарный диабет 2 типа без осложнений'),
('E66.0', 'Ожирение, обусловленное избыточным поступлением энергетических ресурсов'),
('E78.0', 'Чистая гиперхолестеринемия'),
('D50.9', 'Железодефицитная анемия неуточненная'),
('J06.9', 'Острая инфекция верхних дыхательных путей неуточненная'),
('J44.9', 'Хроническая обструктивная легочная болезнь неуточненная'),
('J45.9', 'Астма неуточненная'),
('K29.5', 'Хронический гастрит неуточненный'),
('M42.1', 'Остеохондроз позвоночника у взрослых'),
('G47.3', 'Апноэ во сне'),
('N18.3', 'Хроническая болезнь почек, стадия 3'),
('Z00.0', 'Общий медицинский осмотр'),
('Z86.7', 'В личном анамнезе болезни системы кровообращения');
