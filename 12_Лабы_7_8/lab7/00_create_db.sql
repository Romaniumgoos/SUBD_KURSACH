-- Лаба 7. Отдельная учебная база medmon_lab: структура курсового проекта
-- MedMonitor Home + нагрузочные данные. Рабочая база приложения (clinic) не трогается.
-- Запускать, подключившись к базе postgres.
DROP DATABASE IF EXISTS medmon_lab WITH (FORCE);
CREATE DATABASE medmon_lab;
ALTER DATABASE medmon_lab SET timezone = 'Europe/Minsk';
