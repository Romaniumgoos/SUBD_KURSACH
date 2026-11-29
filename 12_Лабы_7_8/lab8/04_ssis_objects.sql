-- =====================================================================
--  Лаба 8, п.9. Объекты PostgreSQL для SSIS-пакета
--  Пакет читает отчет report_pharmacy(начало, конец), выгружает его в
--  Excel и после выгрузки пишет строку в журнал ssis_log:
--  дата и время запуска, количество обработанных строк, пользователь.
--  Таблица конфигурации пакета (тип «SQL Server») по требованию SSIS
--  создается в SQL Server LocalDB – см. ssis/SSIS_Configurations_LocalDB.sql.
-- =====================================================================
CREATE TABLE IF NOT EXISTS ssis_log (
    id             SERIAL       PRIMARY KEY,
    package_name   VARCHAR(100) NOT NULL,
    started_at     TIMESTAMP    NOT NULL,                     -- System::StartTime
    finished_at    TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0),
    rows_processed INTEGER      NOT NULL CHECK (rows_processed >= 0),  -- переменная User::RowCount
    user_name      VARCHAR(100) NOT NULL,                     -- System::UserName (учетная запись Windows)
    machine_name   VARCHAR(100),                              -- System::MachineName
    period_from    DATE,
    period_to      DATE,
    CHECK (period_to IS NULL OR period_from IS NULL OR period_to >= period_from)
);

-- Пользователь для подключения SSIS: только чтение отчета и запись журнала
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ssis_reader') THEN
        CREATE ROLE ssis_reader LOGIN PASSWORD 'Ssis2026!';
    END IF;
END $$;
GRANT CONNECT ON DATABASE clinic TO ssis_reader;
GRANT USAGE ON SCHEMA public TO ssis_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ssis_reader;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO ssis_reader;
GRANT INSERT ON ssis_log TO ssis_reader;
GRANT USAGE ON SEQUENCE ssis_log_id_seq TO ssis_reader;

-- Проверка: этот запрос выполняет источник данных пакета
SELECT * FROM report_pharmacy(CURRENT_DATE - 90, CURRENT_DATE);

-- Тот же отчет с «плоскими» типами для Excel: строки ограниченной длины
-- (до 255 символов – обычный текстовый столбец Excel) и float8 вместо numeric.
-- Так SSIS сразу получает типы DT_WSTR и DT_R8 без компонента Data Conversion.
CREATE OR REPLACE FUNCTION report_pharmacy_excel(p_from DATE, p_to DATE)
RETURNS TABLE (order_no INT, placed_at TIMESTAMP, created_by VARCHAR(50), status VARCHAR(20),
               pharmacy VARCHAR(100), items VARCHAR(255), total FLOAT8, discount_pct FLOAT8, to_pay FLOAT8) AS $$
    SELECT order_id, placed_at, created_by::VARCHAR(50), status::VARCHAR(20), pharmacy::VARCHAR(100),
           left(items, 255)::VARCHAR(255), total::FLOAT8, discount_pct::FLOAT8, to_pay::FLOAT8
      FROM report_pharmacy(p_from, p_to);
$$ LANGUAGE sql STABLE;
GRANT EXECUTE ON FUNCTION report_pharmacy_excel(DATE, DATE) TO ssis_reader;
SELECT * FROM report_pharmacy_excel(CURRENT_DATE - 90, CURRENT_DATE);
