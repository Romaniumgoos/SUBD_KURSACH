package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"math"
	"net/http"
	"strings"
	"time"
)

// ---------------------------------------------------------------- аптечка

type StockItem struct {
	ID          int       `json:"id"`
	PatientID   int       `json:"patientId"`
	PatientName string    `json:"patientName"`
	ProductID   int       `json:"productId"`
	Name        string    `json:"name"`
	Form        string    `json:"form"`
	Strength    string    `json:"strength"`
	Unit        string    `json:"unit"`
	PackSize    int       `json:"packSize"`
	Price       float64   `json:"price"`
	Quantity    float64   `json:"quantity"`
	MinDays     int       `json:"minDays"`
	DailyUse    float64   `json:"dailyUse"`
	DaysLeft    *int      `json:"daysLeft"`
	UpdatedAt   time.Time `json:"updatedAt"`
}

// ListStock — остатки домашней аптечки с расчетом «на сколько дней хватит»
// (представление v_medicine_stock). Член семьи видит только свои лекарства.
func (s *Server) ListStock(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	patient := queryInt(r, "patientId", 0)
	if c.Role == "PATIENT" {
		patient = c.ProfileID
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT v.id, v.patient_id, p.first_name || ' (' || p.relation || ')', v.product_id, v.product_name, v.form,
		       v.strength, v.unit, v.pack_size, v.price, v.quantity, v.min_days, v.daily_use, v.days_left, v.updated_at
		  FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id
		 WHERE ($1 = 0 OR v.patient_id = $1)
		   AND ($2 = 0 OR p.family_id = $2)
		 ORDER BY v.days_left NULLS LAST, p.birth_date, v.product_name`, patient, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []StockItem{}
	for rows.Next() {
		var it StockItem
		rows.Scan(&it.ID, &it.PatientID, &it.PatientName, &it.ProductID, &it.Name, &it.Form, &it.Strength, &it.Unit,
			&it.PackSize, &it.Price, &it.Quantity, &it.MinDays, &it.DailyUse, &it.DaysLeft, &it.UpdatedAt)
		list = append(list, it)
	}
	writeJSON(w, http.StatusOK, list)
}

// SetStock — ручная инвентаризация: сколько единиц лекарства есть дома.
func (s *Server) SetStock(w http.ResponseWriter, r *http.Request) {
	var q struct {
		PatientID, ProductID, MinDays int
		Quantity                      float64
	}
	if err := decode(r, &q); err != nil || q.Quantity < 0 {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if q.MinDays == 0 {
		q.MinDays = 5
	}
	_, err := s.DB.ExecContext(r.Context(), `
		INSERT INTO medicine_stock(patient_id, product_id, quantity, min_days) VALUES ($1, $2, $3, $4)
		ON CONFLICT (patient_id, product_id) DO UPDATE
		   SET quantity = EXCLUDED.quantity, min_days = EXCLUDED.min_days, updated_at = LOCALTIMESTAMP(0)`,
		q.PatientID, q.ProductID, q.Quantity, q.MinDays)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "SET_STOCK", "medicine_stock", q.PatientID, "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// ---------------------------------------------------------------- корзина и заказы

type OrderItem struct {
	ProductID   int     `json:"productId"`
	Code        string  `json:"code"`
	Name        string  `json:"name"`
	PatientID   *int    `json:"patientId"`
	PatientName string  `json:"patientName"`
	Quantity    int     `json:"quantity"`
	UnitPrice   float64 `json:"unitPrice"`
}

type Order struct {
	ID         int         `json:"id"`
	CreatedBy  string      `json:"createdBy"`
	Status     string      `json:"status"`
	Pharmacy   string      `json:"pharmacy"`
	Total      float64     `json:"total"`
	CreatedAt  time.Time   `json:"createdAt"`
	PlacedAt   *time.Time  `json:"placedAt"`
	ReceivedAt *time.Time  `json:"receivedAt"`
	Items      []OrderItem `json:"items"`
	// скидка и оплата (фиксируются при оформлении заказа)
	DiscountPct    float64 `json:"discountPct"`
	DiscountAmount float64 `json:"discountAmount"`
	ToPay          float64 `json:"toPay"`
	Currency       string  `json:"currency"`
	Rate           float64 `json:"rate"`
	RateScale      int     `json:"rateScale"`
	ToPayCurrency  float64 `json:"toPayCurrency"`
	PaymentMethod  string  `json:"paymentMethod"`
}

// cartID возвращает корзину пользователя, создавая ее при отсутствии.
// Единственность корзины гарантирует индекс ux_pharmacy_orders_one_cart.
func cartID(ctx context.Context, db *sql.DB, userID int) (int, error) {
	var id int
	err := db.QueryRowContext(ctx, `
		INSERT INTO pharmacy_orders(created_by, status) VALUES ($1, 'CART')
		ON CONFLICT (created_by) WHERE status = 'CART'
		DO UPDATE SET created_at = pharmacy_orders.created_at
		RETURNING id`, userID).Scan(&id)
	return id, err
}

const orderSelect = `
	SELECT o.id, u.username, o.status::text, o.pharmacy, o.total_amount, o.created_at, o.placed_at, o.received_at,
	       COALESCE((SELECT json_agg(json_build_object('productId', p.id, 'code', p.code, 'name', p.name || COALESCE(' ' || NULLIF(p.strength, ''), ''),
	                  'patientId', i.patient_id, 'patientName', COALESCE(pt.first_name || ' (' || pt.relation || ')', 'для семьи'),
	                  'quantity', i.quantity, 'unitPrice', i.unit_price) ORDER BY p.name)
	                   FROM pharmacy_order_items i JOIN products p ON p.id = i.product_id
	                   LEFT JOIN patients pt ON pt.id = i.patient_id
	                  WHERE i.order_id = o.id), '[]'),
	       -- для корзины скидка показывается предварительно, для заказа – зафиксированная
	       CASE WHEN o.status = 'CART' THEN order_discount_pct(o.id) ELSE o.discount_pct END,
	       o.discount_amount, o.to_pay, o.currency, o.rate, o.rate_scale, o.to_pay_currency, o.payment_method
	  FROM pharmacy_orders o JOIN users u ON u.id = o.created_by`

func scanOrders(rows *sql.Rows) []Order {
	defer rows.Close()
	list := []Order{}
	for rows.Next() {
		var o Order
		var items string
		rows.Scan(&o.ID, &o.CreatedBy, &o.Status, &o.Pharmacy, &o.Total, &o.CreatedAt, &o.PlacedAt, &o.ReceivedAt, &items,
			&o.DiscountPct, &o.DiscountAmount, &o.ToPay, &o.Currency, &o.Rate, &o.RateScale, &o.ToPayCurrency, &o.PaymentMethod)
		if o.Status == "CART" { // предварительный расчет к оплате
			o.DiscountAmount = math.Round(o.Total*o.DiscountPct) / 100
			o.ToPay = math.Round((o.Total-o.DiscountAmount)*100) / 100
		}
		json.Unmarshal([]byte(items), &o.Items)
		list = append(list, o)
	}
	return list
}

// GetCart — содержимое корзины текущего пользователя.
func (s *Server) GetCart(w http.ResponseWriter, r *http.Request) {
	id, err := cartID(r.Context(), s.DB, claimsOf(r).UserID)
	if err != nil {
		dbError(w, err)
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), orderSelect+` WHERE o.id = $1`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	list := scanOrders(rows)
	if len(list) == 0 {
		writeError(w, http.StatusNotFound, "корзина не найдена")
		return
	}
	writeJSON(w, http.StatusOK, list[0])
}

// AddCartItem — добавление лекарства в корзину по цене справочника; если
// позиция уже есть, увеличивается число упаковок.
func (s *Server) AddCartItem(w http.ResponseWriter, r *http.Request) {
	var q struct {
		ProductID, Quantity int
		PatientID           *int
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if q.Quantity <= 0 {
		q.Quantity = 1
	}
	c := claimsOf(r)
	if c.Role == "PATIENT" {
		q.PatientID = &c.ProfileID
	}
	id, err := cartID(r.Context(), s.DB, c.UserID)
	if err != nil {
		dbError(w, err)
		return
	}
	res, err := s.DB.ExecContext(r.Context(), `
		INSERT INTO pharmacy_order_items(order_id, product_id, patient_id, quantity, unit_price)
		SELECT $1, p.id, $3, $4, p.price FROM products p WHERE p.id = $2 AND p.is_active
		ON CONFLICT (order_id, product_id)
		DO UPDATE SET quantity = LEAST(pharmacy_order_items.quantity + EXCLUDED.quantity, 20)`, id, q.ProductID, q.PatientID, q.Quantity)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "позиция справочника не найдена или в архиве")
		return
	}
	s.GetCart(w, r)
}

// UpdateCartItem — изменение числа упаковок.
func (s *Server) UpdateCartItem(w http.ResponseWriter, r *http.Request) {
	var q struct{ Quantity int }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	id, err := cartID(r.Context(), s.DB, claimsOf(r).UserID)
	if err == nil {
		_, err = s.DB.ExecContext(r.Context(),
			`UPDATE pharmacy_order_items SET quantity = $3 WHERE order_id = $1 AND product_id = $2`,
			id, pathID(r, "productId"), q.Quantity)
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.GetCart(w, r)
}

// RemoveCartItem — удаление позиции из корзины.
func (s *Server) RemoveCartItem(w http.ResponseWriter, r *http.Request) {
	id, err := cartID(r.Context(), s.DB, claimsOf(r).UserID)
	if err == nil {
		_, err = s.DB.ExecContext(r.Context(),
			`DELETE FROM pharmacy_order_items WHERE order_id = $1 AND product_id = $2`, id, pathID(r, "productId"))
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.GetCart(w, r)
}

// Checkout — оформление заказа в аптеку: фиксация цен и смена статуса в одной транзакции.
func (s *Server) Checkout(w http.ResponseWriter, r *http.Request) {
	var q struct{ Pharmacy, Currency, PaymentMethod string }
	decode(r, &q)
	if q.Currency == "" {
		q.Currency = "BYN"
	}
	tx, err := s.DB.BeginTx(r.Context(), &sql.TxOptions{Isolation: sql.LevelRepeatableRead})
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	var orderID, items int
	err = tx.QueryRow(`SELECT o.id, (SELECT count(*) FROM pharmacy_order_items i WHERE i.order_id = o.id)
		  FROM pharmacy_orders o WHERE o.created_by = $1 AND o.status = 'CART' FOR UPDATE`,
		claimsOf(r).UserID).Scan(&orderID, &items)
	if err != nil || items == 0 {
		writeError(w, http.StatusBadRequest, "корзина пуста")
		return
	}
	// скидка, сумма к оплате и пересчет в валюту выполняются функцией СУБД place_order()
	var pct, toPay, toPayCur float64
	err = tx.QueryRow(`SELECT discount_pct, to_pay, to_pay_currency FROM place_order($1, $2, $3, $4)`,
		orderID, q.Pharmacy, strings.ToUpper(q.Currency), strings.ToUpper(q.PaymentMethod)).Scan(&pct, &toPay, &toPayCur)
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "ORDER_PLACED", "pharmacy_orders", orderID,
		fmt.Sprintf("%s; скидка %.0f%%; к оплате %.2f BYN = %.2f %s", q.Pharmacy, pct, toPay, toPayCur, q.Currency))
	writeJSON(w, http.StatusOK, map[string]any{"orderId": orderID, "discountPct": pct, "toPay": toPay,
		"toPayCurrency": toPayCur, "currency": strings.ToUpper(q.Currency)})
}

var orderSort = map[string]string{"date": "o.created_at", "total": "o.total_amount", "status": "o.status", "topay": "o.to_pay"}

// ListOrders — история заказов (глава семьи — все в своей семье, член семьи — оформленные им или для него).
func (s *Server) ListOrders(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	user, pid := 0, 0
	if c.Role != "ADMIN" {
		user, pid = c.UserID, c.ProfileID
	}
	rows, err := s.DB.QueryContext(r.Context(), orderSelect+`
		 WHERE o.status <> 'CART'
		   AND (($1 = 0 AND u.family_id = $4)
		        OR ($1 <> 0 AND (o.created_by = $1 OR EXISTS (SELECT 1 FROM pharmacy_order_items i WHERE i.order_id = o.id AND i.patient_id = $3))))
		   AND ($2 = '' OR o.status::text = $2)
		 ORDER BY `+orderBy(r, orderSort, "date")+` LIMIT 200`, user, r.URL.Query().Get("status"), pid, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, scanOrders(rows))
}

// SubmitCart — отправка корзины члена семьи главе семьи на оформление и оплату.
func (s *Server) SubmitCart(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	var adminID int
	if err := s.DB.QueryRowContext(r.Context(),
		`SELECT id FROM users WHERE role = 'ADMIN' AND is_active AND family_id = $1 ORDER BY id LIMIT 1`,
		c.FamilyID).Scan(&adminID); err != nil {
		writeError(w, http.StatusConflict, "не найден активный глава семьи для оформления заказа")
		return
	}
	srcID, err := cartID(r.Context(), s.DB, c.UserID)
	if err != nil {
		dbError(w, err)
		return
	}
	dstID, err := cartID(r.Context(), s.DB, adminID)
	if err != nil {
		dbError(w, err)
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	res, err := tx.Exec(`
		INSERT INTO pharmacy_order_items(order_id, product_id, patient_id, quantity, unit_price)
		SELECT $2, product_id, COALESCE(patient_id, $3), quantity, unit_price
		  FROM pharmacy_order_items WHERE order_id = $1
		ON CONFLICT (order_id, product_id)
		DO UPDATE SET quantity = LEAST(pharmacy_order_items.quantity + EXCLUDED.quantity, 20),
		              patient_id = COALESCE(pharmacy_order_items.patient_id, EXCLUDED.patient_id)`, srcID, dstID, c.ProfileID)
	if err != nil {
		dbError(w, err)
		return
	}
	moved, _ := res.RowsAffected()
	if moved == 0 {
		writeError(w, http.StatusBadRequest, "корзина пуста")
		return
	}
	if _, err = tx.Exec(`DELETE FROM pharmacy_order_items WHERE order_id = $1`, srcID); err != nil {
		dbError(w, err)
		return
	}
	if err = tx.Commit(); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CART_SUBMIT", "pharmacy_orders", dstID, fmt.Sprintf("позиций: %d", moved))
	writeJSON(w, http.StatusOK, map[string]any{"ok": true, "submitted": moved})
}

// SetOrderStatus — «Получен» (триггер пополняет аптечку) или «Отменен».
func (s *Server) SetOrderStatus(w http.ResponseWriter, r *http.Request) {
	var q struct{ Status string }
	if err := decode(r, &q); err != nil || (q.Status != "RECEIVED" && q.Status != "CANCELLED") {
		writeError(w, http.StatusBadRequest, "допустимые статусы: RECEIVED, CANCELLED")
		return
	}
	c, id := claimsOf(r), pathID(r, "id")
	res, err := s.DB.ExecContext(r.Context(), `
		UPDATE pharmacy_orders SET status = $2::order_status,
		       received_at = CASE WHEN $2 = 'RECEIVED' THEN LOCALTIMESTAMP(0) END
		 WHERE id = $1 AND status = 'PLACED'
		   AND (($3 = 'ADMIN' AND EXISTS (SELECT 1 FROM users u WHERE u.id = pharmacy_orders.created_by AND u.family_id = $5))
		        OR created_by = $4)`,
		id, q.Status, c.Role, c.UserID, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusConflict, "недопустимый переход статуса")
		return
	}
	s.auditBy(r, "ORDER_"+q.Status, "pharmacy_orders", id, "")
	writeJSON(w, http.StatusOK, map[string]string{"status": q.Status})
}
