-- =====================================================================
--  Лаба 8. Проверка пунктов 1–5 задания на базе курсового проекта
--  Запускать в базе clinic (рабочая база MedMonitor Home).
-- =====================================================================
\pset format aligned
-- п.1. Не менее 15 таблиц, все созданы инструкциями SQL (db/001_schema.sql)
SELECT count(*) AS "таблиц в базе"
  FROM information_schema.tables
 WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'schema_migrations';

-- п.2. У всех таблиц есть первичный ключ (запрос должен вернуть 0 строк)
SELECT t.table_name AS "таблица без PK"
  FROM information_schema.tables t
 WHERE t.table_schema = 'public' AND t.table_type = 'BASE TABLE'
   AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints c
                    WHERE c.table_name = t.table_name AND c.constraint_type = 'PRIMARY KEY');

-- п.2. Тестовые данные: число строк по таблицам
SELECT relname AS "таблица", n_live_tup AS "строк" FROM pg_stat_user_tables ORDER BY n_live_tup DESC;

-- п.3. Ограничения DEFAULT (примеры)
SELECT table_name AS "таблица", column_name AS "поле", column_default AS "DEFAULT"
  FROM information_schema.columns
 WHERE table_schema = 'public' AND column_default IS NOT NULL AND column_default NOT LIKE 'nextval%'
 ORDER BY table_name, column_name;

-- п.4. Ограничения CHECK
SELECT conrelid::regclass AS "таблица", conname AS "ограничение", pg_get_constraintdef(oid) AS "условие"
  FROM pg_constraint WHERE contype = 'c' AND connamespace = 'public'::regnamespace
 ORDER BY 1, 2;

-- п.5. Представления; v_medicine_stock и v_member_status собирают данные из нескольких таблиц
SELECT table_name AS "представление" FROM information_schema.views WHERE table_schema = 'public';
SELECT patient_name AS "кто", product_name AS "препарат", quantity AS "остаток", days_left AS "хватит на дней"
  FROM (SELECT p.first_name || ' (' || p.relation || ')' AS patient_name, v.*
          FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id) x
 ORDER BY days_left NULLS LAST LIMIT 8;
