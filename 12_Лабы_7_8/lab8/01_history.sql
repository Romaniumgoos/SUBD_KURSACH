-- =====================================================================
--  Лаба 8, п.6. History-таблицы (журнал работы с важными данными)
--
--  Журналы ведутся для таблиц, ошибка в которых опасна для здоровья
--  или стоит денег:
--    prescriptions      – назначения (что, сколько и когда принимать)
--    medical_thresholds – индивидуальные нормы показателей
--    medicine_stock     – остатки лекарств в аптечке
--    pharmacy_orders    – заказы (корзина, оформление, получение)
--    patients           – персональные данные членов семьи
--
--  Каждая History-таблица содержит обязательные столбцы задания:
--    op_date   – дата и время операции
--    op_type   – тип операции: INSERT / UPDATE / DELETE
--    old_value – старое значение (JSON), new_value – новое значение (JSON)
--    user_name – имя пользователя, совершившего операцию
--  Для UPDATE в old_value/new_value пишутся только изменившиеся поля.
--
--  Имя пользователя: если приложение передало его переменной сеанса
--  app.user_name (SET app.user_name = 'alexey'), пишется оно, иначе – имя
--  пользователя СУБД (session_user).
-- =====================================================================

-- одна и та же структура для всех журналов
CREATE OR REPLACE FUNCTION create_history_table(p_table TEXT) RETURNS VOID AS $$
BEGIN
    EXECUTE format($f$
        CREATE TABLE IF NOT EXISTS %I (
            id         BIGSERIAL    PRIMARY KEY,
            op_date    TIMESTAMP    NOT NULL DEFAULT LOCALTIMESTAMP(0),
            op_type    VARCHAR(6)   NOT NULL CHECK (op_type IN ('INSERT', 'UPDATE', 'DELETE')),
            row_id     INTEGER      NOT NULL,
            old_value  JSONB,
            new_value  JSONB,
            user_name  VARCHAR(100) NOT NULL DEFAULT session_user,
            CHECK (op_type <> 'INSERT' OR old_value IS NULL),
            CHECK (op_type <> 'DELETE' OR new_value IS NULL)
        )$f$, p_table || '_history');
    EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I (row_id, op_date DESC)',
                   'ix_' || p_table || '_history_row', p_table || '_history');
END $$ LANGUAGE plpgsql;

-- общий триггер: имя журнала = имя таблицы + '_history'
CREATE OR REPLACE FUNCTION trg_history() RETURNS trigger AS $$
DECLARE
    v_old JSONB; v_new JSONB; v_id INT;
    v_user TEXT := COALESCE(NULLIF(current_setting('app.user_name', true), ''), session_user);
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_new := to_jsonb(NEW); v_id := NEW.id;
    ELSIF TG_OP = 'DELETE' THEN
        v_old := to_jsonb(OLD); v_id := OLD.id;
    ELSE
        v_id := NEW.id;
        -- только изменившиеся поля
        SELECT jsonb_object_agg(o.key, o.value), jsonb_object_agg(o.key, n.value)
          INTO v_old, v_new
          FROM jsonb_each(to_jsonb(OLD)) o JOIN jsonb_each(to_jsonb(NEW)) n USING (key)
         WHERE o.value IS DISTINCT FROM n.value;
        IF v_old IS NULL THEN          -- UPDATE без фактических изменений не журналируем
            RETURN NULL;
        END IF;
    END IF;
    EXECUTE format('INSERT INTO %I (op_type, row_id, old_value, new_value, user_name) VALUES ($1, $2, $3, $4, $5)',
                   TG_TABLE_NAME || '_history')
      USING TG_OP, v_id, v_old, v_new, v_user;
    RETURN NULL;   -- AFTER-триггер: возвращаемое значение не используется
END $$ LANGUAGE plpgsql;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['prescriptions', 'medical_thresholds', 'medicine_stock', 'pharmacy_orders', 'patients'] LOOP
        PERFORM create_history_table(t);
        EXECUTE format('DROP TRIGGER IF EXISTS %I ON %I', t || '_history_trg', t);
        EXECUTE format('CREATE TRIGGER %I AFTER INSERT OR UPDATE OR DELETE ON %I
                        FOR EACH ROW EXECUTE FUNCTION trg_history()', t || '_history_trg', t);
    END LOOP;
END $$;

-- удобный общий просмотр всех журналов
CREATE OR REPLACE VIEW v_history_all AS
          SELECT 'prescriptions' AS table_name, * FROM prescriptions_history
UNION ALL SELECT 'medical_thresholds', * FROM medical_thresholds_history
UNION ALL SELECT 'medicine_stock', * FROM medicine_stock_history
UNION ALL SELECT 'pharmacy_orders', * FROM pharmacy_orders_history
UNION ALL SELECT 'patients', * FROM patients_history;
