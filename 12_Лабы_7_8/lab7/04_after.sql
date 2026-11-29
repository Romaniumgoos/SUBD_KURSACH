-- =====================================================================
--  Лаба 7. Шаг 4. Состояние «ПОСЛЕ»: индексы под типовые запросы
--  Обоснование каждого индекса – в Лаба_7_8.md, раздел «Почему такие индексы».
-- =====================================================================
\timing on

-- Q1, Q2: телеметрия одного человека за период и «последнее значение».
-- Составной B-tree: сначала столбец с условием «равно» (patient_id),
-- затем столбец диапазона и сортировки (recorded_at). DESC – чтобы
-- «последние N» читались с начала индекса без сортировки.
CREATE INDEX ix_iot_logs_patient_time ON iot_logs (patient_id, recorded_at DESC);

-- Дедупликация: часы могут повторно прислать тот же пакет.
-- Уникальный индекс – одновременно ограничение целостности.
CREATE UNIQUE INDEX ux_iot_logs_device_time ON iot_logs (device_id, recorded_at);

-- Q7: отчеты по всем людям за период. Журнал пополняется по времени,
-- физический порядок строк совпадает с recorded_at – BRIN хранит
-- min/max для каждого блока из 128 страниц и весит килобайты.
CREATE INDEX brin_iot_logs_time ON iot_logs USING brin (recorded_at);

-- Q3: два условия «равно» + диапазон по времени (правило левого префикса).
CREATE INDEX ix_vital_signs_patient_type_time ON vital_signs (patient_id, type_code, recorded_at DESC);
-- бизнес-правило: одно измерение прибора не сохраняется дважды
ALTER TABLE vital_signs ADD CONSTRAINT vital_signs_patient_id_type_code_source_recorded_at_key
    UNIQUE (patient_id, type_code, source, recorded_at);

-- Q4: открытых оповещений ~0,5 % из 300 тыс. Частичный индекс содержит
-- только их: он крошечный и не растет от обработанных оповещений.
CREATE INDEX ix_alerts_open ON alerts (patient_id) WHERE acknowledged_at IS NULL;

-- Q5: служба care_tick каждую минуту ищет запланированные дозы рядом с
-- текущим временем. Частичный индекс по scheduled_at только для PLANNED.
CREATE INDEX ix_intakes_planned ON medication_intakes (scheduled_at) WHERE status = 'PLANNED';

-- Q6: соединение по внешнему ключу. PostgreSQL сам не индексирует FK.
CREATE INDEX ix_prescriptions_patient ON prescriptions (patient_id, status);
-- уникальность дозы + поиск приемов назначения за период (FK + время)
ALTER TABLE medication_intakes ADD CONSTRAINT medication_intakes_prescription_id_scheduled_at_key
    UNIQUE (prescription_id, scheduled_at);

\timing off
ANALYZE iot_logs, vital_signs, alerts, prescriptions, medication_intakes;

SELECT query_no AS "№", ms AS "время, мс", buffers AS "страниц", plan AS "план" FROM lab7_run('after');
