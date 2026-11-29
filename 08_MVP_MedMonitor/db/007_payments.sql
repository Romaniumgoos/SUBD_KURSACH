-- =====================================================================
--  007. Скидки, валюты и способы оплаты заказов аптечки
--  * Программа лояльности: скидка рассчитывается функцией СУБД при
--    оформлении заказа и фиксируется в заказе.
--  * Конвертация: сумма к оплате пересчитывается из BYN в выбранную
--    валюту по курсу Национального банка; курс фиксируется в заказе,
--    поэтому история заказов не меняется при изменении курсов.
-- =====================================================================

CREATE TABLE currencies (
    code        CHAR(3)        PRIMARY KEY CHECK (code ~ '^[A-Z]{3}$'),
    name        VARCHAR(50)    NOT NULL,
    name_en     VARCHAR(50)    NOT NULL,
    symbol      VARCHAR(5)     NOT NULL,
    scale       INTEGER        NOT NULL DEFAULT 1 CHECK (scale IN (1, 10, 100, 1000)),
    rate        NUMERIC(12,4)  NOT NULL CHECK (rate > 0),      -- BYN за scale единиц валюты
    updated_at  TIMESTAMP      NOT NULL DEFAULT LOCALTIMESTAMP(0),
    source      VARCHAR(20)    NOT NULL DEFAULT 'manual' CHECK (source IN ('base', 'manual', 'nbrb'))
);

-- стартовые курсы (обновляются администратором вручную или с сайта НБРБ)
INSERT INTO currencies(code, name, name_en, symbol, scale, rate, source) VALUES
    ('BYN', 'Белорусский рубль', 'Belarusian ruble', 'Br', 1,   1.0000, 'base'),
    ('USD', 'Доллар США',        'US dollar',        '$',  1,   3.2500, 'manual'),
    ('EUR', 'Евро',              'Euro',             '€',  1,   3.7500, 'manual'),
    ('RUB', 'Российский рубль',  'Russian ruble',    '₽',  100, 3.9500, 'manual');

ALTER TABLE pharmacy_orders
    ADD COLUMN discount_pct     NUMERIC(4,1)  NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 50),
    ADD COLUMN discount_amount  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    ADD COLUMN to_pay           NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (to_pay >= 0),          -- в BYN
    ADD COLUMN currency         CHAR(3)       NOT NULL DEFAULT 'BYN' REFERENCES currencies(code),
    ADD COLUMN rate             NUMERIC(12,4) NOT NULL DEFAULT 1 CHECK (rate > 0),             -- BYN за scale единиц
    ADD COLUMN rate_scale       INTEGER       NOT NULL DEFAULT 1,
    ADD COLUMN to_pay_currency  NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (to_pay_currency >= 0),
    ADD COLUMN payment_method   VARCHAR(10)   NOT NULL DEFAULT 'CARD' CHECK (payment_method IN ('CARD', 'CASH', 'ERIP'));

-- Скидка по программе лояльности, %:
--   3 % при сумме от 50 BYN, 5 % – от 100 BYN;
--   +2 % постоянному покупателю (3 и более полученных заказа за 90 дней);
--   не более 7 %.
CREATE OR REPLACE FUNCTION order_discount_pct(p_order INT) RETURNS NUMERIC AS $$
DECLARE v_total NUMERIC; v_user INT; v_regular INT; v_pct NUMERIC;
BEGIN
    SELECT total_amount, created_by INTO v_total, v_user FROM pharmacy_orders WHERE id = p_order;
    IF v_total IS NULL THEN
        RETURN 0;
    END IF;
    v_pct := CASE WHEN v_total >= 100 THEN 5 WHEN v_total >= 50 THEN 3 ELSE 0 END;
    SELECT count(*) INTO v_regular FROM pharmacy_orders
     WHERE created_by = v_user AND status = 'RECEIVED' AND id <> p_order
       AND received_at > LOCALTIMESTAMP - interval '90 days';
    IF v_regular >= 3 THEN
        v_pct := v_pct + 2;
    END IF;
    RETURN LEAST(v_pct, 7);
END $$ LANGUAGE plpgsql STABLE;

-- Пересчет суммы из BYN в валюту по текущему курсу
CREATE OR REPLACE FUNCTION convert_from_byn(p_amount NUMERIC, p_currency CHAR(3)) RETURNS NUMERIC AS $$
    SELECT round(p_amount * scale / rate, 2) FROM currencies WHERE code = p_currency;
$$ LANGUAGE sql STABLE;

-- Оформление заказа: скидка, сумма к оплате, конвертация – одним вызовом в СУБД
CREATE OR REPLACE FUNCTION place_order(p_order INT, p_pharmacy TEXT, p_currency CHAR(3), p_method TEXT)
RETURNS pharmacy_orders AS $$
DECLARE o pharmacy_orders; v_pct NUMERIC; v_rate NUMERIC; v_scale INT;
BEGIN
    SELECT rate, scale INTO v_rate, v_scale FROM currencies WHERE code = p_currency;
    IF v_rate IS NULL THEN
        RAISE EXCEPTION 'Неизвестная валюта %', p_currency USING ERRCODE = '22023';
    END IF;
    -- цены фиксируются по справочнику на момент оформления (триггер пересчитает total_amount)
    UPDATE pharmacy_order_items i SET unit_price = p.price
      FROM products p WHERE p.id = i.product_id AND i.order_id = p_order;
    v_pct := order_discount_pct(p_order);
    UPDATE pharmacy_orders
       SET status = 'PLACED', placed_at = LOCALTIMESTAMP(0),
           pharmacy = COALESCE(NULLIF(btrim(p_pharmacy), ''), 'Аптека'),
           discount_pct = v_pct,
           discount_amount = round(total_amount * v_pct / 100, 2),
           to_pay = total_amount - round(total_amount * v_pct / 100, 2),
           currency = p_currency, rate = v_rate, rate_scale = v_scale,
           to_pay_currency = round((total_amount - round(total_amount * v_pct / 100, 2)) * v_scale / v_rate, 2),
           payment_method = COALESCE(NULLIF(p_method, ''), 'CARD')
     WHERE id = p_order AND status = 'CART'
    RETURNING * INTO o;
    RETURN o;
END $$ LANGUAGE plpgsql;

-- уже оформленные заказы (демонстрационные данные): скидка и оплата в BYN
UPDATE pharmacy_orders o
   SET discount_pct = d.pct,
       discount_amount = round(o.total_amount * d.pct / 100, 2),
       to_pay = o.total_amount - round(o.total_amount * d.pct / 100, 2),
       to_pay_currency = o.total_amount - round(o.total_amount * d.pct / 100, 2)
  FROM (SELECT id, CASE WHEN total_amount >= 100 THEN 5 WHEN total_amount >= 50 THEN 3 ELSE 0 END AS pct
          FROM pharmacy_orders WHERE status <> 'CART') d
 WHERE d.id = o.id;
