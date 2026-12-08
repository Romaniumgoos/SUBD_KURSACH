package api

import (
	"context"
	"database/sql"
	"encoding/csv"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"
)

// Product — позиция справочника лекарств и расходных материалов.
type Product struct {
	XMLName  xml.Name `json:"-" xml:"product"`
	ID       int      `json:"id" xml:"id,attr"`
	Code     string   `json:"code" xml:"code"`
	Name     string   `json:"name" xml:"name"`
	Category string   `json:"category" xml:"category"`
	Form     string   `json:"form" xml:"form"`
	Strength string   `json:"strength" xml:"strength"`
	PackSize int      `json:"packSize" xml:"packSize"`
	Unit     string   `json:"unit" xml:"unit"`
	AtcCode  string   `json:"atcCode" xml:"atc,omitempty"`
	Price    float64  `json:"price" xml:"price"`
	IsActive bool     `json:"isActive" xml:"active"`
}

type productsXML struct {
	XMLName xml.Name  `xml:"medicineCatalog"`
	Items   []Product `xml:"product"`
}

var productSort = map[string]string{"code": "code", "name": "name", "category": "category", "price": "price"}

const productCols = `id, code, name, category, form, strength, pack_size, unit, COALESCE(atc_code, ''), price, is_active`

func scanProducts(rows *sql.Rows) ([]Product, error) {
	defer rows.Close()
	list := []Product{}
	for rows.Next() {
		var p Product
		if err := rows.Scan(&p.ID, &p.Code, &p.Name, &p.Category, &p.Form, &p.Strength, &p.PackSize,
			&p.Unit, &p.AtcCode, &p.Price, &p.IsActive); err != nil {
			return nil, err
		}
		list = append(list, p)
	}
	return list, rows.Err()
}

// ListProducts — поиск по коду и названию, фильтр по категории, сортировка.
func (s *Server) ListProducts(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	rows, err := s.DB.QueryContext(r.Context(), `SELECT `+productCols+` FROM products
		 WHERE (name ILIKE '%' || $1 || '%' OR code ILIKE '%' || $1 || '%' OR atc_code ILIKE $1 || '%')
		   AND ($2 = '' OR category = $2) AND (is_active OR $3)
		 ORDER BY `+orderBy(r, productSort, "name"),
		q.Get("q"), q.Get("category"), claimsOf(r).Role == "ADMIN" || claimsOf(r).Role == "SUPERADMIN")
	if err != nil {
		dbError(w, err)
		return
	}
	list, err := scanProducts(rows)
	if err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, list)
}

const productUpsert = `INSERT INTO products(code, name, category, form, strength, pack_size, unit, atc_code, price)
	VALUES (upper(btrim($1)), $2, $3, $4, $5, $6, COALESCE(NULLIF($7, ''), 'шт.'), NULLIF(btrim($8), ''), $9)`

// CreateProduct — вставка новой позиции справочника лекарств.
func (s *Server) CreateProduct(w http.ResponseWriter, r *http.Request) {
	var p Product
	if err := decode(r, &p); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	p.Category = "Лекарство"
	err := s.DB.QueryRowContext(r.Context(), productUpsert+` RETURNING id`, p.Code, p.Name, p.Category, p.Form,
		p.Strength, p.PackSize, p.Unit, p.AtcCode, p.Price).Scan(&p.ID)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CREATE", "products", p.ID, p.Code)
	writeJSON(w, http.StatusCreated, p)
}

// UpdateProduct — изменение позиции справочника лекарств.
func (s *Server) UpdateProduct(w http.ResponseWriter, r *http.Request) {
	var p Product
	if err := decode(r, &p); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	p.ID = pathID(r, "id")
	p.Category = "Лекарство"
	_, err := s.DB.ExecContext(r.Context(), `UPDATE products
		   SET code = upper(btrim($2)), name = $3, category = $4, form = $5, strength = $6, pack_size = $7,
		       unit = COALESCE(NULLIF($8, ''), 'шт.'), atc_code = NULLIF(btrim($9), ''), price = $10, is_active = $11
		 WHERE id = $1`, p.ID, p.Code, p.Name, p.Category, p.Form, p.Strength, p.PackSize, p.Unit, p.AtcCode, p.Price, p.IsActive)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "UPDATE", "products", p.ID, p.Code)
	writeJSON(w, http.StatusOK, p)
}

// DeleteProduct — удаление; если позиция есть в аптечке или заказах, она архивируется.
func (s *Server) DeleteProduct(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	_, err := s.DB.ExecContext(r.Context(), `DELETE FROM products WHERE id = $1`, id)
	if err != nil && strings.Contains(err.Error(), "23503") {
		s.DB.ExecContext(r.Context(), `UPDATE products SET is_active = FALSE WHERE id = $1`, id)
		s.auditBy(r, "ARCHIVE", "products", id, "")
		writeJSON(w, http.StatusOK, map[string]string{"result": "archived"})
		return
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "DELETE", "products", id, "")
	w.WriteHeader(http.StatusNoContent)
}

// ExportProducts — выгрузка справочника в JSON, XML или CSV на выбранном языке.
func (s *Server) ExportProducts(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT `+productCols+` FROM products ORDER BY code`)
	if err != nil {
		dbError(w, err)
		return
	}
	list, err := scanProducts(rows)
	if err != nil {
		dbError(w, err)
		return
	}
	lang := reportLang(r)
	if lang == "en" {
		for i := range list {
			list[i].Name = trDrug(list[i].Name, "en")
			list[i].Category = "Medicine"
			list[i].Form = trFormText(list[i].Form, "en")
			list[i].Strength = strings.TrimSpace(trUnitText(" "+list[i].Strength, "en"))
			list[i].Unit = strings.TrimSpace(trUnitText(" "+list[i].Unit, "en"))
		}
	}
	format := r.URL.Query().Get("format")
	if format != "xml" && format != "csv" {
		format = "json"
	}
	w.Header().Set("Content-Disposition", fmt.Sprintf("attachment; filename=medicines_%s.%s", lang, format))
	switch format {
	case "xml":
		w.Header().Set("Content-Type", "application/xml; charset=utf-8")
		io.WriteString(w, xml.Header)
		enc := xml.NewEncoder(w)
		enc.Indent("", "  ")
		enc.Encode(productsXML{Items: list})
	case "csv":
		w.Header().Set("Content-Type", "text/csv; charset=utf-8")
		writeProductsCSV(w, list)
	default:
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		enc := json.NewEncoder(w)
		enc.SetIndent("", "  ")
		enc.Encode(list)
	}
}

var productCSVHeader = []string{"code", "name", "category", "form", "strength", "pack_size", "unit", "atc_code", "price"}

func writeProductsCSV(w io.Writer, list []Product) {
	io.WriteString(w, "\xEF\xBB\xBF") // BOM для корректного открытия в Excel
	cw := csv.NewWriter(w)
	cw.Comma = ';'
	cw.Write(productCSVHeader)
	for _, p := range list {
		priceStr := strings.ReplaceAll(strconv.FormatFloat(p.Price, 'f', 2, 64), ".", ",")
		cw.Write([]string{p.Code, p.Name, p.Category, p.Form, p.Strength, strconv.Itoa(p.PackSize), p.Unit,
			p.AtcCode, priceStr})
	}
	cw.Flush()
}

// ImportProducts — загрузка справочника из файла JSON/XML/CSV в одной транзакции.
func (s *Server) ImportProducts(w http.ResponseWriter, r *http.Request) {
	file, hdr, err := r.FormFile("file")
	if err != nil {
		writeError(w, http.StatusBadRequest, "файл не передан")
		return
	}
	defer file.Close()
	items, err := parseProducts(file, hdr.Filename)
	if err != nil {
		writeError(w, http.StatusBadRequest, "ошибка разбора файла: "+err.Error())
		return
	}
	n, err := s.upsertProducts(r.Context(), items)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "IMPORT", "products", 0, fmt.Sprintf("%s: %d записей", hdr.Filename, n))
	writeJSON(w, http.StatusOK, map[string]int{"imported": n})
}

func parseProducts(r io.Reader, name string) ([]Product, error) {
	var items []Product
	low := strings.ToLower(name)
	switch {
	case strings.HasSuffix(low, ".json"):
		return items, json.NewDecoder(r).Decode(&items)
	case strings.HasSuffix(low, ".xml"):
		var doc productsXML
		err := xml.NewDecoder(r).Decode(&doc)
		return doc.Items, err
	case strings.HasSuffix(low, ".csv"):
		raw, err := io.ReadAll(r)
		if err != nil {
			return nil, err
		}
		txt := strings.TrimPrefix(string(raw), "\uFEFF")
		firstLine, _, _ := strings.Cut(txt, "\n")
		cr := csv.NewReader(strings.NewReader(txt))
		if strings.Count(firstLine, ";") >= strings.Count(firstLine, ",") {
			cr.Comma = ';'
		} else {
			cr.Comma = ','
		}
		recs, err := cr.ReadAll()
		if err != nil || len(recs) < 1 {
			return nil, fmt.Errorf("пустой или поврежденный CSV")
		}
		for i, rec := range recs[1:] {
			if len(rec) < len(productCSVHeader) {
				return nil, fmt.Errorf("строка %d: ожидается %d полей", i+2, len(productCSVHeader))
			}
			pack, err1 := strconv.Atoi(strings.TrimSpace(rec[5]))
			price, err2 := strconv.ParseFloat(strings.Replace(strings.TrimSpace(rec[8]), ",", ".", 1), 64)
			if err1 != nil || err2 != nil {
				return nil, fmt.Errorf("строка %d: некорректное число в упаковке или цена", i+2)
			}
			items = append(items, Product{Code: strings.TrimPrefix(rec[0], "\uFEFF"), Name: rec[1], Category: rec[2],
				Form: rec[3], Strength: rec[4], PackSize: pack, Unit: rec[6], AtcCode: rec[7], Price: price})
		}
		return items, nil
	}
	return nil, fmt.Errorf("поддерживаются форматы .json, .xml, .csv")
}

// upsertProducts вставляет или обновляет позиции по уникальному коду.
func (s *Server) upsertProducts(ctx context.Context, items []Product) (int, error) {
	tx, err := s.DB.BeginTx(ctx, nil)
	if err != nil {
		return 0, err
	}
	defer tx.Rollback()
	for _, p := range items {
		p.Category = "Лекарство"
		_, err := tx.ExecContext(ctx, productUpsert+` ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name,
			  category = EXCLUDED.category, form = EXCLUDED.form, strength = EXCLUDED.strength,
			  pack_size = EXCLUDED.pack_size, unit = EXCLUDED.unit, atc_code = EXCLUDED.atc_code,
			  price = EXCLUDED.price, is_active = TRUE`,
			p.Code, p.Name, p.Category, p.Form, p.Strength, p.PackSize, p.Unit, p.AtcCode, p.Price)
		if err != nil {
			return 0, err
		}
	}
	return len(items), tx.Commit()
}
