// Package report формирует отчеты в форматах PDF, DOCX и XLSX
// без внешних зависимостей (только стандартная библиотека Go).
package report

import "io"

// Table — табличный раздел отчета.
type Table struct {
	Heading string
	Columns []string
	Widths  []float64 // относительные ширины колонок
	Rows    [][]string
}

// Document — независимая от формата модель отчета.
type Document struct {
	Title     string
	Subtitle  string
	SheetName string // имя листа для XLSX (по умолчанию «Отчет»)
	Fields    [][2]string // пары «показатель — значение»
	Tables    []Table
	Footer    string
}

// Writer — общий интерфейс генераторов отчетов.
type Writer func(w io.Writer, d *Document) error

// Formats сопоставляет формат файла генератору и MIME-типу.
var Formats = map[string]struct {
	Write Writer
	MIME  string
}{
	"pdf":  {WritePDF, "application/pdf"},
	"docx": {WriteDOCX, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
	"xlsx": {WriteXLSX, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
}

func widths(t Table) []float64 {
	if len(t.Widths) == len(t.Columns) {
		return t.Widths
	}
	w := make([]float64, len(t.Columns))
	for i := range w {
		w[i] = 1
	}
	return w
}
