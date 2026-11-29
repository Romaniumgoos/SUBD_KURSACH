-- =====================================================================
--  Лаба 8, п.9. Таблица конфигураций SSIS-пакета (тип «SQL Server»)
--  Выполнить в SQL Server LocalDB (ставится вместе с Visual Studio):
--    сервер (localdb)\MSSQLLocalDB, через SSMS или окно
--    SQL Server Object Explorer в Visual Studio.
--  Структура – стандартная, такую же создает мастер Package Configurations.
-- =====================================================================
IF DB_ID(N'SSISConfig') IS NULL
    CREATE DATABASE SSISConfig;
GO
USE SSISConfig;
GO
IF OBJECT_ID(N'dbo.[SSIS Configurations]') IS NULL
CREATE TABLE dbo.[SSIS Configurations] (
    ConfigurationFilter  NVARCHAR(255) NOT NULL,   -- имя набора настроек (фильтр)
    ConfiguredValue      NVARCHAR(255) NULL,       -- значение
    PackagePath          NVARCHAR(255) NOT NULL,   -- какое свойство пакета заполнить
    ConfiguredValueType  NVARCHAR(20)  NOT NULL    -- тип значения
);
GO
DELETE FROM dbo.[SSIS Configurations] WHERE ConfigurationFilter = N'MedMonitorPharmacyReport';
INSERT INTO dbo.[SSIS Configurations] (ConfigurationFilter, ConfiguredValue, PackagePath, ConfiguredValueType) VALUES
 (N'MedMonitorPharmacyReport', N'2026-08-01', N'\Package.Variables[User::StartDate].Properties[Value]', N'String'),
 (N'MedMonitorPharmacyReport', N'2026-12-31', N'\Package.Variables[User::EndDate].Properties[Value]',   N'String');
GO
SELECT * FROM dbo.[SSIS Configurations];
-- Чтобы показать, что пакет читает параметры из таблицы, измените даты
-- и запустите пакет еще раз – изменится число выгруженных строк:
-- UPDATE dbo.[SSIS Configurations] SET ConfiguredValue = N'2026-11-01'
--  WHERE PackagePath LIKE N'%StartDate%';
