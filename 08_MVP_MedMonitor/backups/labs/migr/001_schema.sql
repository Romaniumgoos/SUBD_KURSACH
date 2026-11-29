-- =====================================================================
--  MedMonitor Home — АИС семейного мониторинга здоровья
--  с интеллектуальным помощником. Физическая схема БД, PostgreSQL 16
--
--  Одна установка системы обслуживает одну семью: глава семьи
--  (администратор), члены семьи под наблюдением и семейный врач.
--  Все отметки времени – местное время семьи (см. 006_timezone.sql).
-- =====================================================================
CREATE EXTENSION IF NOT EXISTS pgcrypto;          -- BCrypt (crypt/gen_salt), gen_random_bytes

-- ---------- Перечислимые типы (домены значений) ----------------------
-- ADMIN – глава семьи, DOCTOR – семейный врач, PATIENT – член семьи
CREATE TYPE user_role           AS ENUM ('ADMIN', 'DOCTOR', 'PATIENT');
CREATE TYPE alert_level         AS ENUM ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL');
CREATE TYPE vital_source        AS ENUM ('WATCH', 'DEVICE', 'MANUAL');
CREATE TYPE vital_category      AS ENUM ('VITAL', 'LAB', 'ACTIVITY');
CREATE TYPE prescription_status AS ENUM ('ACTIVE', 'COMPLETED', 'CANCELLED');
CREATE TYPE intake_status       AS ENUM ('PLANNED', 'TAKEN', 'SKIPPED', 'MISSED');
CREATE TYPE order_status        AS ENUM ('CART', 'PLACED', 'RECEIVED', 'CANCELLED');
CREATE TYPE insight_status      AS ENUM ('NEW', 'SEEN', 'DONE', 'DISMISSED');

-- ---------- Учетные записи и участники ------------------------------
CREATE TABLE users (
    id                   SERIAL       PRIMARY KEY,
    username             VARCHAR(50)  NOT NULL UNIQUE CHECK (char_length(username) >= 3),
    password_hash        VARCHAR(255) NOT NULL,
    email                VARCHAR(100) NOT NULL UNIQUE CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    phone                VARCHAR(20)  CHECK (phone ~ '^\+?[0-9\- ]{7,20}$'),
    role                 user_role    NOT NULL DEFAULT 'PATIENT',
    is_active            BOOLEAN      NOT NULL DEFAULT TRUE,
    failed_logins        SMALLINT     NOT NULL DEFAULT 0 CHECK (failed_logins >= 0),
    locked_until         TIMESTAMP,
    password_changed_at  TIMESTAMP    NOT NULL DEFAULT now(),
    created_at           TIMESTAMP    NOT NULL DEFAULT now()
);

-- Члены семьи под наблюдением. Глава семьи тоже может быть членом семьи
-- (тогда его учетная запись с ролью ADMIN связана с профилем здоровья)
CREATE TABLE patients (
    id           SERIAL      PRIMARY KEY,
    user_id      INTEGER     NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    first_name   VARCHAR(50) NOT NULL CHECK (char_length(btrim(first_name)) >= 1),
    last_name    VARCHAR(50) NOT NULL CHECK (char_length(btrim(last_name)) >= 1),
    middle_name  VARCHAR(50),
    relation     VARCHAR(30) NOT NULL DEFAULT 'член семьи',   -- кем приходится главе семьи
    birth_date   DATE        NOT NULL CHECK (birth_date BETWEEN DATE '1900-01-01' AND CURRENT_DATE),
    gender       CHAR(1)     NOT NULL CHECK (gender IN ('M', 'F')),
    address      VARCHAR(255),
    notes        VARCHAR(500) NOT NULL DEFAULT ''             -- аллергии, особенности ухода
);

-- Семейный врач (внешний консультант с доступом только к своей семье)
CREATE TABLE doctors (
    id              SERIAL       PRIMARY KEY,
    user_id         INTEGER      NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    first_name      VARCHAR(50)  NOT NULL,
    last_name       VARCHAR(50)  NOT NULL,
    specialization  VARCHAR(120) NOT NULL,
    workplace       VARCHAR(150) NOT NULL DEFAULT '',
    license_number  VARCHAR(64)  NOT NULL UNIQUE
);

-- Какие члены семьи наблюдаются у врача (M:N)
CREATE TABLE patient_doctor (
    patient_id   INTEGER   NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id    INTEGER   NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    assigned_at  TIMESTAMP NOT NULL DEFAULT now(),
    PRIMARY KEY (patient_id, doctor_id)
);

-- ---------- Сеансы, восстановление доступа, почта, аудит --------------
CREATE TABLE auth_sessions (
    id            BIGSERIAL    PRIMARY KEY,
    user_id       INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash    CHAR(64)     NOT NULL UNIQUE,                -- SHA-256 refresh-токена
    user_agent    VARCHAR(255),
    ip_address    VARCHAR(45),
    created_at    TIMESTAMP    NOT NULL DEFAULT now(),
    last_used_at  TIMESTAMP    NOT NULL DEFAULT now(),
    expires_at    TIMESTAMP    NOT NULL,
    revoked_at    TIMESTAMP,
    rotated       BOOLEAN      NOT NULL DEFAULT FALSE,
    CHECK (expires_at > created_at),
    CHECK (NOT rotated OR revoked_at IS NOT NULL)
);
CREATE INDEX ix_auth_sessions_user ON auth_sessions(user_id) WHERE revoked_at IS NULL;

CREATE TABLE password_resets (
    id          SERIAL     PRIMARY KEY,
    user_id     INTEGER    NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  CHAR(64)   NOT NULL UNIQUE,
    created_at  TIMESTAMP  NOT NULL DEFAULT now(),
    expires_at  TIMESTAMP  NOT NULL,
    used_at     TIMESTAMP,
    CHECK (expires_at > created_at)
);

CREATE TABLE email_outbox (
    id          SERIAL        PRIMARY KEY,
    to_address  VARCHAR(100)  NOT NULL,
    subject     VARCHAR(200)  NOT NULL,
    body        TEXT          NOT NULL,
    created_at  TIMESTAMP     NOT NULL DEFAULT now(),
    sent_at     TIMESTAMP,
    attempts    SMALLINT      NOT NULL DEFAULT 0,
    last_error  TEXT
);

CREATE TABLE audit_log (
    id          BIGSERIAL   PRIMARY KEY,
    user_id     INTEGER     REFERENCES users(id) ON DELETE SET NULL,
    action      VARCHAR(32) NOT NULL,
    entity      VARCHAR(32) NOT NULL,
    entity_id   INTEGER,
    details     TEXT,
    ip_address  VARCHAR(45),
    created_at  TIMESTAMP   NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_log_time ON audit_log (created_at DESC);

-- ---------- Хронические заболевания (МКБ-10) --------------------------
CREATE TABLE icd10 (
    code   VARCHAR(8)   PRIMARY KEY CHECK (code ~ '^[A-Z][0-9]{2}(\.[0-9]{1,2})?$'),
    title  VARCHAR(255) NOT NULL
);

CREATE TABLE patient_conditions (
    id          SERIAL       PRIMARY KEY,
    patient_id  INTEGER      NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    icd10_code  VARCHAR(8)   NOT NULL REFERENCES icd10(code),
    note        VARCHAR(255) NOT NULL DEFAULT '',
    onset_date  DATE         CHECK (onset_date IS NULL OR onset_date <= CURRENT_DATE),
    created_at  TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0),
    UNIQUE (patient_id, icd10_code)
);

-- ---------- Устройства и показатели здоровья --------------------------
-- Смарт-часы Wear OS и телефоны-мосты Health Connect (медицинские приборы)
CREATE TABLE wearable_devices (
    id             SERIAL       PRIMARY KEY,
    patient_id     INTEGER      NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    device_uid     VARCHAR(64)  NOT NULL UNIQUE,
    api_key_hash   VARCHAR(255) NOT NULL,                       -- BCrypt ключа устройства
    model          VARCHAR(64),
    registered_at  TIMESTAMP    NOT NULL DEFAULT now(),
    last_seen_at   TIMESTAMP,
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE
);

-- Поток смарт-часов: пульс, SpO2, шаги с начала суток (раз в минуту)
CREATE TABLE iot_logs (
    id            BIGSERIAL   PRIMARY KEY,
    patient_id    INTEGER     NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    device_id     VARCHAR(64) NOT NULL,
    pulse_bpm     SMALLINT    CHECK (pulse_bpm BETWEEN 20 AND 300),
    spo2_percent  SMALLINT    CHECK (spo2_percent BETWEEN 50 AND 100),
    steps         INTEGER     CHECK (steps BETWEEN 0 AND 200000),
    recorded_at   TIMESTAMP   NOT NULL,
    received_at   TIMESTAMP   NOT NULL DEFAULT now(),
    CONSTRAINT iot_logs_has_value CHECK (pulse_bpm IS NOT NULL OR spo2_percent IS NOT NULL OR steps IS NOT NULL)
);
CREATE UNIQUE INDEX ux_iot_logs_device_time ON iot_logs(device_id, recorded_at);
CREATE INDEX ix_iot_logs_patient_time ON iot_logs (patient_id, recorded_at DESC);

-- Справочник показателей: жизненные показатели, анализы, активность
CREATE TABLE vital_types (
    code        VARCHAR(32)      PRIMARY KEY CHECK (code ~ '^[A-Z][A-Z0-9_]*$'),
    loinc_code  VARCHAR(10)      NOT NULL UNIQUE CHECK (loinc_code ~ '^[0-9]{1,7}-[0-9]$'),
    name        VARCHAR(100)     NOT NULL,
    unit        VARCHAR(16)      NOT NULL,
    category    vital_category   NOT NULL DEFAULT 'VITAL',
    valid_min   DOUBLE PRECISION NOT NULL,      -- физиологически возможный диапазон:
    valid_max   DOUBLE PRECISION NOT NULL,      -- значения вне его – ошибка ввода или датчика
    decimals    SMALLINT         NOT NULL DEFAULT 0 CHECK (decimals BETWEEN 0 AND 2),
    sort_order  SMALLINT         NOT NULL DEFAULT 0,
    CHECK (valid_min < valid_max)
);

-- Журнал показателей: часы (расширенные датчики), приборы, дневник, анализы
CREATE TABLE vital_signs (
    id           BIGSERIAL        PRIMARY KEY,
    patient_id   INTEGER          NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    type_code    VARCHAR(32)      NOT NULL REFERENCES vital_types(code),
    value        DOUBLE PRECISION NOT NULL,
    recorded_at  TIMESTAMP        NOT NULL,
    received_at  TIMESTAMP        NOT NULL DEFAULT now(),
    source       vital_source     NOT NULL,
    device_id    VARCHAR(64),
    entered_by   INTEGER          REFERENCES users(id) ON DELETE SET NULL,
    note         VARCHAR(255),
    CHECK (recorded_at <= received_at + interval '5 minutes'),
    CHECK (source <> 'MANUAL' OR entered_by IS NOT NULL),
    CHECK (source = 'MANUAL' OR device_id IS NOT NULL),
    UNIQUE (patient_id, type_code, source, recorded_at)
);
CREATE INDEX ix_vital_signs_patient_type_time ON vital_signs(patient_id, type_code, recorded_at DESC);

-- Нормы показателей: общая (patient_id = NULL) и индивидуальная
CREATE TABLE medical_thresholds (
    id           SERIAL           PRIMARY KEY,
    patient_id   INTEGER          REFERENCES patients(id) ON DELETE CASCADE,
    metric_code  VARCHAR(32)      NOT NULL REFERENCES vital_types(code),
    min_value    DOUBLE PRECISION NOT NULL,
    max_value    DOUBLE PRECISION NOT NULL,
    set_by       INTEGER          REFERENCES users(id) ON DELETE SET NULL,
    valid_from   TIMESTAMP        NOT NULL DEFAULT now(),
    valid_to     TIMESTAMP,
    CHECK (min_value < max_value),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- Оповещения с эскалацией: 0 – только члену семьи, 1 – и главе семьи,
-- 2 – и семейному врачу
CREATE TABLE alerts (
    id                SERIAL      PRIMARY KEY,
    patient_id        INTEGER     NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    level             alert_level NOT NULL,
    message           TEXT        NOT NULL,
    metric_code       VARCHAR(32) NOT NULL,
    metric_value      DOUBLE PRECISION,
    created_at        TIMESTAMP   NOT NULL DEFAULT now(),
    escalation_level  SMALLINT    NOT NULL DEFAULT 0 CHECK (escalation_level BETWEEN 0 AND 2),
    escalated_at      TIMESTAMP,
    patient_seen_at   TIMESTAMP,                       -- член семьи подтвердил
    acknowledged_by   INTEGER     REFERENCES users(id) ON DELETE SET NULL,
    acknowledged_at   TIMESTAMP,                       -- глава семьи или врач принял меры
    CHECK ((acknowledged_by IS NULL) = (acknowledged_at IS NULL)),
    CHECK ((escalation_level = 0) = (escalated_at IS NULL))
);
CREATE INDEX ix_alerts_open ON alerts (patient_id) WHERE acknowledged_at IS NULL;

-- ---------- Лекарства и аптечка ---------------------------------------
-- Справочник лекарств и расходных материалов (импорт/экспорт JSON, XML, CSV)
CREATE TABLE products (
    id          SERIAL        PRIMARY KEY,
    code        VARCHAR(32)   NOT NULL UNIQUE CHECK (code ~ '^[A-Z0-9-]{3,32}$'),
    name        VARCHAR(150)  NOT NULL,
    category    VARCHAR(30)   NOT NULL CHECK (category IN ('Лекарство', 'Расходник', 'Прибор')),
    form        VARCHAR(50)   NOT NULL DEFAULT '',          -- таблетки, капсулы, тест-полоски
    strength    VARCHAR(30)   NOT NULL DEFAULT '',          -- 5 мг
    pack_size   SMALLINT      NOT NULL CHECK (pack_size BETWEEN 1 AND 1000),
    unit        VARCHAR(10)   NOT NULL DEFAULT 'шт.',
    atc_code    VARCHAR(7)    CHECK (atc_code ~ '^[A-Z][0-9]{2}[A-Z]{2}[0-9]{2}$'),
    price       NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    is_active   BOOLEAN       NOT NULL DEFAULT TRUE
);

-- Лекарственные назначения (врач или глава семьи по рецепту врача)
CREATE TABLE prescriptions (
    id            SERIAL              PRIMARY KEY,
    patient_id    INTEGER             NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    prescribed_by INTEGER             REFERENCES users(id) ON DELETE SET NULL,
    product_id    INTEGER             REFERENCES products(id) ON DELETE SET NULL,  -- что списывать из аптечки
    drug_name     VARCHAR(120)        NOT NULL CHECK (char_length(btrim(drug_name)) >= 2),
    dosage        VARCHAR(60)         NOT NULL CHECK (char_length(btrim(dosage)) >= 1),
    units_per_dose NUMERIC(4,2)       NOT NULL DEFAULT 1 CHECK (units_per_dose > 0 AND units_per_dose <= 10),
    instructions  VARCHAR(255)        NOT NULL DEFAULT '',
    intake_times  TIME[]              NOT NULL CHECK (cardinality(intake_times) BETWEEN 1 AND 6),
    start_date    DATE                NOT NULL DEFAULT CURRENT_DATE,
    end_date      DATE,
    atc_code      VARCHAR(7)          CHECK (atc_code ~ '^[A-Z][0-9]{2}[A-Z]{2}[0-9]{2}$'),
    status        prescription_status NOT NULL DEFAULT 'ACTIVE',
    created_at    TIMESTAMP           NOT NULL DEFAULT LOCALTIMESTAMP(0),
    closed_at     TIMESTAMP,
    CONSTRAINT prescriptions_period CHECK (end_date IS NULL OR end_date >= start_date),
    CONSTRAINT prescriptions_closed CHECK ((status = 'ACTIVE') = (closed_at IS NULL))
);
CREATE INDEX ix_prescriptions_patient ON prescriptions(patient_id, status);

-- План приема: одна строка = одна доза по расписанию
CREATE TABLE medication_intakes (
    id               BIGSERIAL     PRIMARY KEY,
    prescription_id  INTEGER       NOT NULL REFERENCES prescriptions(id) ON DELETE CASCADE,
    scheduled_at     TIMESTAMP     NOT NULL,
    status           intake_status NOT NULL DEFAULT 'PLANNED',
    marked_at        TIMESTAMP,
    reminded_at      TIMESTAMP,
    UNIQUE (prescription_id, scheduled_at),
    CONSTRAINT intakes_marked CHECK ((status IN ('TAKEN', 'SKIPPED')) = (marked_at IS NOT NULL))
);
CREATE INDEX ix_intakes_planned ON medication_intakes(scheduled_at) WHERE status = 'PLANNED';

-- Домашняя аптечка: остаток препарата у члена семьи (в единицах: таблетки, полоски)
CREATE TABLE medicine_stock (
    id          SERIAL        PRIMARY KEY,
    patient_id  INTEGER       NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    product_id  INTEGER       NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity    NUMERIC(8,2)  NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    min_days    SMALLINT      NOT NULL DEFAULT 5 CHECK (min_days BETWEEN 1 AND 60),  -- когда пора докупать
    updated_at  TIMESTAMP     NOT NULL DEFAULT LOCALTIMESTAMP(0),
    UNIQUE (patient_id, product_id)
);

-- Корзина и заказы в аптеку
CREATE TABLE pharmacy_orders (
    id            SERIAL        PRIMARY KEY,
    created_by    INTEGER       NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status        order_status  NOT NULL DEFAULT 'CART',
    pharmacy      VARCHAR(100)  NOT NULL DEFAULT '',
    total_amount  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    created_at    TIMESTAMP     NOT NULL DEFAULT LOCALTIMESTAMP(0),
    placed_at     TIMESTAMP,
    received_at   TIMESTAMP,
    CHECK (status = 'CART' OR placed_at IS NOT NULL),
    CHECK ((status = 'RECEIVED') = (received_at IS NOT NULL))
);
-- у пользователя не более одной активной корзины
CREATE UNIQUE INDEX ux_pharmacy_orders_one_cart ON pharmacy_orders(created_by) WHERE status = 'CART';

CREATE TABLE pharmacy_order_items (
    order_id    INTEGER       NOT NULL REFERENCES pharmacy_orders(id) ON DELETE CASCADE,
    product_id  INTEGER       NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    patient_id  INTEGER       REFERENCES patients(id) ON DELETE SET NULL,   -- для кого покупка
    quantity    SMALLINT      NOT NULL DEFAULT 1 CHECK (quantity BETWEEN 1 AND 20),   -- упаковок
    unit_price  NUMERIC(10,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);

-- ---------- Интеллектуальный помощник --------------------------------
-- Правила помощника: пороги и окно анализа задаются данными, а не кодом
CREATE TABLE assistant_rules (
    code         VARCHAR(32)      PRIMARY KEY,
    title        VARCHAR(100)     NOT NULL,
    description  VARCHAR(500)     NOT NULL,
    threshold    DOUBLE PRECISION NOT NULL,
    window_days  SMALLINT         NOT NULL CHECK (window_days BETWEEN 1 AND 60),
    level        alert_level      NOT NULL DEFAULT 'MEDIUM',
    is_enabled   BOOLEAN          NOT NULL DEFAULT TRUE
);

-- Выводы помощника и рекомендации врача (rule_code = NULL, author_id – врач)
CREATE TABLE assistant_insights (
    id          SERIAL         PRIMARY KEY,
    patient_id  INTEGER        REFERENCES patients(id) ON DELETE CASCADE,
    rule_code   VARCHAR(32)    REFERENCES assistant_rules(code) ON DELETE SET NULL,
    author_id   INTEGER        REFERENCES users(id) ON DELETE SET NULL,
    level       alert_level    NOT NULL DEFAULT 'LOW',
    title       VARCHAR(200)   NOT NULL,
    message     TEXT           NOT NULL,
    advice      TEXT           NOT NULL DEFAULT '',
    metric_code VARCHAR(32)    REFERENCES vital_types(code),
    forecast    DOUBLE PRECISION,                       -- прогноз показателя (правило тренда)
    product_id  INTEGER        REFERENCES products(id) ON DELETE SET NULL,  -- что купить (аптечка)
    created_at  TIMESTAMP      NOT NULL DEFAULT LOCALTIMESTAMP(0),
    status      insight_status NOT NULL DEFAULT 'NEW',
    status_at   TIMESTAMP,
    status_by   INTEGER        REFERENCES users(id) ON DELETE SET NULL,
    CHECK (rule_code IS NOT NULL OR author_id IS NOT NULL),
    CHECK ((status = 'NEW') = (status_at IS NULL))
);
CREATE INDEX ix_insights_patient ON assistant_insights(patient_id, created_at DESC);
CREATE INDEX ix_insights_new ON assistant_insights(rule_code, patient_id) WHERE status IN ('NEW', 'SEEN');
