-- =====================================================================
--  004. Интеллектуальный помощник: экспертные правила и тренды.
--  Помощник регулярно (сервер вызывает assistant_tick() раз в 10 минут)
--  анализирует данные семьи и формирует выводы с советами. Пороги и окно
--  анализа каждого правила хранятся в таблице assistant_rules.
-- =====================================================================

INSERT INTO assistant_rules(code, title, description, threshold, window_days, level) VALUES
 ('BP_TREND',    'Давление растет',
  'Наклон линии тренда систолического давления (регрессия regr_slope) больше порога, мм рт. ст. в сутки', 2.0, 7, 'MEDIUM'),
 ('BP_MORNING',  'Утренний подъем давления',
  'Среднее утреннее давление выше среднего вечернего больше чем на порог, мм рт. ст.', 15, 7, 'LOW'),
 ('GLUCOSE_MEAL','Высокий сахар после еды',
  'Глюкоза после еды выше порога (ммоль/л) три и более раза за окно анализа', 10, 7, 'MEDIUM'),
 ('RESTING_HR',  'Растет пульс в покое',
  'Средний ночной пульс за 3 ночи выше базового (за окно анализа) больше чем на порог, %', 10, 14, 'MEDIUM'),
 ('LOW_ACTIVITY','Снизилась активность',
  'Шаги три дня подряд меньше порога (% от обычного уровня за окно анализа)', 50, 14, 'LOW'),
 ('WEIGHT_GAIN', 'Быстрая прибавка веса',
  'Прибавка массы тела за 3 суток больше порога, кг (признак задержки жидкости при болезнях сердца)', 2.0, 3, 'HIGH'),
 ('MISSED_TIME', 'Систематические пропуски',
  'Доза в одно и то же время суток пропущена порог и более раз из 7 последних', 4, 7, 'MEDIUM'),
 ('NO_DATA',     'Давно нет данных',
  'Часы не передают данные дольше порога (часов) или давление не измерялось больше 2 суток', 12, 14, 'LOW'),
 ('STOCK_LOW',   'Лекарство заканчивается',
  'Остаток лекарства в аптечке меньше, чем на min_days дней приема по назначению', 0, 1, 'MEDIUM'),
 ('FEVER',       'Держится температура',
  'Температура не ниже порога два дня подряд', 37.5, 2, 'HIGH');

-- ---------- Добавление вывода с защитой от повторов ------------------
-- Вывод не повторяется, пока предыдущий такой же не закрыт и не прошли сутки
CREATE OR REPLACE FUNCTION add_insight(p_patient INT, p_rule VARCHAR, p_level alert_level, p_title VARCHAR,
                                       p_message TEXT, p_advice TEXT, p_metric VARCHAR DEFAULT NULL,
                                       p_forecast DOUBLE PRECISION DEFAULT NULL, p_product INT DEFAULT NULL)
RETURNS INT AS $$
DECLARE v_id INT;
BEGIN
    IF EXISTS (SELECT 1 FROM assistant_insights
                WHERE patient_id = p_patient AND rule_code = p_rule
                  AND product_id IS NOT DISTINCT FROM p_product
                  AND (status IN ('NEW', 'SEEN') OR created_at > LOCALTIMESTAMP - interval '1 day')) THEN
        RETURN 0;
    END IF;
    INSERT INTO assistant_insights(patient_id, rule_code, level, title, message, advice, metric_code, forecast, product_id)
    VALUES (p_patient, p_rule, p_level, p_title, p_message, p_advice, p_metric, p_forecast, p_product)
    RETURNING id INTO v_id;
    PERFORM pg_notify('medmon_events', json_build_object(
        'type', 'insight', 'id', v_id, 'patientId', p_patient, 'level', p_level,
        'message', p_title, 'metric', p_rule, 'escalation', 1, 'doctors', '[]'::json,
        'createdAt', LOCALTIMESTAMP(0))::text);
    RETURN 1;
END $$ LANGUAGE plpgsql;

-- обращение к члену семьи в тексте вывода: «Сергей Петрович (отец)»
CREATE OR REPLACE FUNCTION member_name(p_patient INT) RETURNS VARCHAR AS $$
    SELECT first_name || COALESCE(' ' || middle_name, '') ||
           CASE WHEN relation <> 'член семьи' THEN ' (' || relation || ')' ELSE '' END
      FROM patients WHERE id = p_patient;
$$ LANGUAGE sql STABLE;

-- ---------- Служба помощника ------------------------------------------
CREATE OR REPLACE FUNCTION assistant_tick() RETURNS INT AS $$
DECLARE
    r assistant_rules%ROWTYPE; x RECORD; n INT := 0;
    now_d DOUBLE PRECISION := extract(epoch FROM LOCALTIMESTAMP) / 86400;
BEGIN
    FOR r IN SELECT * FROM assistant_rules WHERE is_enabled LOOP
        CASE r.code
        -- 1. Тренд систолического давления: линейная регрессия по времени (сутки)
        WHEN 'BP_TREND' THEN
            FOR x IN
                SELECT patient_id,
                       regr_slope(value, extract(epoch FROM recorded_at) / 86400)     AS slope,
                       regr_intercept(value, extract(epoch FROM recorded_at) / 86400) AS b,
                       avg(value) AS avg_v, count(*) AS cnt
                  FROM vital_signs
                 WHERE type_code = 'BP_SYS' AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id HAVING count(*) >= 5
            LOOP
                IF x.slope > r.threshold THEN
                    n := n + add_insight(x.patient_id, r.code,
                        CASE WHEN x.b + x.slope * (now_d + 3) >= 160 THEN 'HIGH'::alert_level ELSE r.level END,
                        format('Давление растет: %s', member_name(x.patient_id)),
                        format('За %s дней систолическое давление растет в среднем на %s мм рт. ст. в сутки (%s измерений). Если тенденция сохранится, через 3 дня оно составит около %s мм рт. ст.',
                               r.window_days, round(x.slope::numeric, 1), x.cnt, round((x.b + x.slope * (now_d + 3))::numeric)),
                        'Проверьте, принимаются ли препараты от давления без пропусков, ограничьте соль. Покажите график семейному врачу — возможно, нужна коррекция дозы.',
                        'BP_SYS', round((x.b + x.slope * (now_d + 3))::numeric));
                END IF;
            END LOOP;

        -- 2. Утреннее давление выше вечернего
        WHEN 'BP_MORNING' THEN
            FOR x IN
                SELECT patient_id,
                       avg(value) FILTER (WHERE extract(hour FROM recorded_at) BETWEEN 5 AND 11)  AS morning,
                       avg(value) FILTER (WHERE extract(hour FROM recorded_at) BETWEEN 18 AND 23) AS evening,
                       count(*) FILTER (WHERE extract(hour FROM recorded_at) BETWEEN 5 AND 11)    AS nm,
                       count(*) FILTER (WHERE extract(hour FROM recorded_at) BETWEEN 18 AND 23)   AS ne
                  FROM vital_signs
                 WHERE type_code = 'BP_SYS' AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id
            LOOP
                IF x.nm >= 3 AND x.ne >= 3 AND x.morning - x.evening > r.threshold THEN
                    n := n + add_insight(x.patient_id, r.code, r.level,
                        format('Утром давление выше: %s', member_name(x.patient_id)),
                        format('Утром давление в среднем %s, вечером %s мм рт. ст. — разница %s.',
                               round(x.morning::numeric), round(x.evening::numeric), round((x.morning - x.evening)::numeric)),
                        'Измеряйте давление утром до приема лекарств и обсудите с врачом время приема препарата.', 'BP_SYS');
                END IF;
            END LOOP;

        -- 3. Глюкоза после еды выше порога три и более раза
        WHEN 'GLUCOSE_MEAL' THEN
            FOR x IN
                SELECT patient_id, count(*) AS cnt, max(value) AS mx
                  FROM vital_signs
                 WHERE type_code = 'GLUCOSE' AND note = 'после еды' AND value > r.threshold
                   AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id HAVING count(*) >= 3
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Сахар после еды высокий: %s', member_name(x.patient_id)),
                    format('За %s дней глюкоза после еды %s раз была выше %s ммоль/л (максимум %s).',
                           r.window_days, x.cnt, r.threshold, x.mx),
                    'Обратите внимание на ужин: меньше быстрых углеводов, прогулка 15–20 минут после еды. Если не помогает — к врачу для коррекции терапии.',
                    'GLUCOSE');
            END LOOP;

        -- 4. Ночной пульс в покое вырос относительно базы
        WHEN 'RESTING_HR' THEN
            FOR x IN
                SELECT patient_id,
                       avg(pulse_bpm) FILTER (WHERE recorded_at > LOCALTIMESTAMP - interval '3 days') AS recent,
                       avg(pulse_bpm) FILTER (WHERE recorded_at <= LOCALTIMESTAMP - interval '3 days') AS base
                  FROM iot_logs
                 WHERE pulse_bpm IS NOT NULL AND extract(hour FROM recorded_at) BETWEEN 1 AND 5
                   AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id
            LOOP
                IF x.base IS NOT NULL AND x.recent IS NOT NULL AND x.recent > x.base * (1 + r.threshold / 100) THEN
                    n := n + add_insight(x.patient_id, r.code, r.level,
                        format('Ночной пульс вырос: %s', member_name(x.patient_id)),
                        format('Средний пульс во сне за последние 3 ночи %s уд/мин, обычно — %s.', round(x.recent::numeric), round(x.base::numeric)),
                        'Так бывает при переутомлении, начале простуды или обострении болезни сердца. Спросите о самочувствии, измерьте температуру и давление.',
                        'PULSE');
                END IF;
            END LOOP;

        -- 5. Мало движения три дня подряд
        WHEN 'LOW_ACTIVITY' THEN
            FOR x IN
                WITH d AS (SELECT patient_id, recorded_at::date AS day, max(steps) AS steps
                             FROM iot_logs WHERE steps IS NOT NULL
                              AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days + 1)
                            GROUP BY 1, 2),
                     b AS (SELECT patient_id, avg(steps) AS usual
                             FROM d WHERE day < CURRENT_DATE - 3 GROUP BY 1),
                     l AS (SELECT patient_id, max(steps) AS best, count(*) AS days
                             FROM d WHERE day BETWEEN CURRENT_DATE - 3 AND CURRENT_DATE - 1 GROUP BY 1)
                SELECT l.patient_id, l.best, b.usual FROM l JOIN b USING (patient_id)
                 WHERE l.days = 3 AND l.best < b.usual * r.threshold / 100
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Мало двигается: %s', member_name(x.patient_id)),
                    format('Последние 3 дня не больше %s шагов в день, обычно около %s.', x.best, round(x.usual::numeric)),
                    'Позвоните и спросите о самочувствии; предложите короткую прогулку. Снижение активности у пожилых — частый ранний признак болезни.',
                    'STEPS');
            END LOOP;

        -- 6. Быстрая прибавка веса
        WHEN 'WEIGHT_GAIN' THEN
            FOR x IN
                SELECT patient_id, max(value) - min(value) AS gain, min(value) AS w0, max(value) AS w1
                  FROM vital_signs
                 WHERE type_code = 'WEIGHT' AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id HAVING count(*) >= 2
            LOOP
                IF x.gain >= r.threshold AND (SELECT value FROM vital_signs WHERE patient_id = x.patient_id
                         AND type_code = 'WEIGHT' ORDER BY recorded_at DESC LIMIT 1) = x.w1 THEN
                    n := n + add_insight(x.patient_id, r.code, r.level,
                        format('Вес быстро растет: %s', member_name(x.patient_id)),
                        format('За %s дня масса тела выросла с %s до %s кг.', r.window_days, x.w0, x.w1),
                        'При болезнях сердца быстрая прибавка веса может означать задержку жидкости. Проверьте отеки ног и одышку и сообщите врачу.',
                        'WEIGHT');
                END IF;
            END LOOP;

        -- 7. Пропуски в одно и то же время суток
        WHEN 'MISSED_TIME' THEN
            FOR x IN
                WITH last7 AS (
                    SELECT p.id AS pid, p.patient_id, p.drug_name, i.scheduled_at::time AS tm, i.status,
                           row_number() OVER (PARTITION BY p.id, i.scheduled_at::time ORDER BY i.scheduled_at DESC) AS rn
                      FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
                     WHERE p.status = 'ACTIVE' AND i.status <> 'PLANNED')
                SELECT patient_id, drug_name, tm, count(*) FILTER (WHERE status IN ('MISSED', 'SKIPPED')) AS missed
                  FROM last7 WHERE rn <= 7
                 GROUP BY patient_id, pid, drug_name, tm
                HAVING count(*) FILTER (WHERE status IN ('MISSED', 'SKIPPED')) >= r.threshold
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Пропускает %s в %s: %s', x.drug_name, to_char(x.tm, 'HH24:MI'), member_name(x.patient_id)),
                    format('Доза препарата «%s» в %s пропущена %s раз из 7 последних.', x.drug_name, to_char(x.tm, 'HH24:MI'), x.missed),
                    'Возможно, это время неудобно. Обсудите с врачом перенос приема или поставьте таблетницу на видное место; глава семьи может позвонить в это время.');
            END LOOP;

        -- 8. Давно нет данных: часы молчат или давление не измеряется
        WHEN 'NO_DATA' THEN
            FOR x IN
                SELECT d.patient_id, max(d.last_seen_at) AS seen
                  FROM wearable_devices d WHERE d.is_active AND COALESCE(d.model, '') NOT ILIKE 'Телефон%'
                 GROUP BY d.patient_id
                HAVING max(d.last_seen_at) < LOCALTIMESTAMP - make_interval(hours => r.threshold::int)
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Часы не передают данные: %s', member_name(x.patient_id)),
                    format('Последние данные с часов — %s.', to_char(x.seen, 'DD.MM HH24:MI')),
                    'Проверьте, надеты ли часы и заряжены ли они, включен ли «Мониторинг» в приложении MedMonitor.');
            END LOOP;
            FOR x IN
                SELECT patient_id, max(recorded_at) AS last_bp
                  FROM vital_signs WHERE type_code = 'BP_SYS'
                   AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id
                HAVING count(*) >= 5 AND max(recorded_at) < LOCALTIMESTAMP - interval '2 days'
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Давно не измеряли давление: %s', member_name(x.patient_id)),
                    format('Последнее измерение давления — %s.', to_char(x.last_bp, 'DD.MM HH24:MI')),
                    'Напомните измерить давление утром и вечером: по регулярным измерениям помощник замечает ухудшение раньше.', 'BP_SYS');
            END LOOP;

        -- 9. Лекарство в аптечке заканчивается
        WHEN 'STOCK_LOW' THEN
            FOR x IN SELECT * FROM v_medicine_stock WHERE days_left IS NOT NULL AND days_left <= min_days LOOP
                n := n + add_insight(x.patient_id, r.code,
                    CASE WHEN x.days_left <= 2 THEN 'HIGH'::alert_level ELSE r.level END,
                    format('Заканчивается %s: %s', x.product_name, member_name(x.patient_id)),
                    format('В аптечке осталось %s %s — примерно на %s дн. приема.', trim_scale(x.quantity), x.unit, x.days_left),
                    'Добавьте лекарство в корзину и оформите заказ в аптеке заранее, чтобы не прерывать лечение.',
                    NULL, x.days_left, x.product_id);
            END LOOP;

        -- 10. Температура держится два дня
        WHEN 'FEVER' THEN
            FOR x IN
                SELECT patient_id, count(DISTINCT recorded_at::date) AS days, max(value) AS mx
                  FROM vital_signs
                 WHERE type_code = 'TEMP' AND value >= r.threshold
                   AND recorded_at > LOCALTIMESTAMP - make_interval(days => r.window_days)
                 GROUP BY patient_id HAVING count(DISTINCT recorded_at::date) >= 2
            LOOP
                n := n + add_insight(x.patient_id, r.code, r.level,
                    format('Держится температура: %s', member_name(x.patient_id)),
                    format('Температура %s °C и выше держится %s дня (максимум %s °C).', r.threshold, x.days, x.mx),
                    'Вызовите врача на дом или обратитесь в поликлинику. Пожилым и людям с хроническими болезнями не стоит ждать.',
                    'TEMP');
            END LOOP;
        ELSE NULL;
        END CASE;
    END LOOP;
    RETURN n;
END $$ LANGUAGE plpgsql;

-- ---------- Утренняя сводка для главы семьи ----------------------------
CREATE OR REPLACE FUNCTION family_summary()
RETURNS TABLE (patient_id INT, name VARCHAR, relation VARCHAR, status VARCHAR, risk_score BIGINT,
               bp VARCHAR, glucose DOUBLE PRECISION, pulse DOUBLE PRECISION, steps DOUBLE PRECISION,
               doses_today VARCHAR, open_insights BIGINT, low_stock BIGINT) AS $$
    SELECT p.id, (p.first_name || COALESCE(' ' || p.middle_name, ''))::varchar, p.relation,
           (CASE WHEN s.risk_score >= 40 THEN 'RED' WHEN s.risk_score >= 15 THEN 'YELLOW' ELSE 'GREEN' END)::varchar,
           s.risk_score::bigint,
           (SELECT (max(value) FILTER (WHERE type_code = 'BP_SYS'))::int || '/' ||
                   (max(value) FILTER (WHERE type_code = 'BP_DIA'))::int
              FROM vital_signs v WHERE v.patient_id = p.id AND v.type_code IN ('BP_SYS', 'BP_DIA')
               AND v.recorded_at = (SELECT max(recorded_at) FROM vital_signs
                                     WHERE patient_id = p.id AND type_code = 'BP_SYS'))::varchar,
           (SELECT value FROM vital_signs v WHERE v.patient_id = p.id AND v.type_code = 'GLUCOSE'
             ORDER BY recorded_at DESC LIMIT 1),
           (SELECT pulse_bpm FROM iot_logs l WHERE l.patient_id = p.id AND pulse_bpm IS NOT NULL
             ORDER BY recorded_at DESC LIMIT 1)::double precision,
           (SELECT max(steps) FROM iot_logs l WHERE l.patient_id = p.id AND l.recorded_at::date = CURRENT_DATE)::double precision,
           (SELECT count(*) FILTER (WHERE i.status = 'TAKEN') || ' из ' || count(*)
              FROM medication_intakes i JOIN prescriptions pr ON pr.id = i.prescription_id
             WHERE pr.patient_id = p.id AND i.scheduled_at::date = CURRENT_DATE)::varchar,
           s.open_insights, s.low_stock
      FROM patients p JOIN v_member_status s ON s.patient_id = p.id
     ORDER BY s.risk_score DESC, p.birth_date;
$$ LANGUAGE sql STABLE;
