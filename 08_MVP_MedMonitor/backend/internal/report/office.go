package report

import (
	"archive/zip"
	"encoding/xml"
	"fmt"
	"io"
	"strconv"
	"strings"
)

func esc(s string) string {
	var b strings.Builder
	xml.EscapeText(&b, []byte(s))
	return b.String()
}

func zipFiles(w io.Writer, files [][2]string) error {
	z := zip.NewWriter(w)
	for _, f := range files {
		fw, err := z.Create(f[0])
		if err != nil {
			return err
		}
		if _, err := io.WriteString(fw, f[1]); err != nil {
			return err
		}
	}
	return z.Close()
}

// ---------------------------- DOCX (WordprocessingML) ----------------------------

const docxTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>`

const docxRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>`

func wPara(text string, size int, bold bool, align string) string {
	b := ""
	if bold {
		b = "<w:b/>"
	}
	return fmt.Sprintf(`<w:p><w:pPr><w:jc w:val="%s"/><w:spacing w:after="80"/></w:pPr>`+
		`<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>%s<w:sz w:val="%d"/></w:rPr>`+
		`<w:t xml:space="preserve">%s</w:t></w:r></w:p>`, align, b, size*2, esc(text))
}

func wCell(text string, twips int, header bool) string {
	shade := ""
	if header {
		shade = `<w:shd w:val="clear" w:color="auto" w:fill="D9E2F3"/>`
	}
	return fmt.Sprintf(`<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s</w:tcPr>%s</w:tc>`,
		twips, shade, wPara(text, 11, header, "left"))
}

// WriteDOCX формирует документ Word (Office Open XML).
func WriteDOCX(w io.Writer, d *Document) error {
	var b strings.Builder
	b.WriteString(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>`)
	b.WriteString(wPara(d.Title, 16, true, "center"))
	b.WriteString(wPara(d.Subtitle, 12, false, "center"))
	for _, f := range d.Fields {
		b.WriteString(wPara(f[0]+": "+f[1], 12, false, "left"))
	}
	const total = 9600 // ширина области текста, twips
	for _, t := range d.Tables {
		b.WriteString(wPara(t.Heading, 13, true, "left"))
		ws, sum := widths(t), 0.0
		for _, x := range ws {
			sum += x
		}
		b.WriteString(`<w:tbl><w:tblPr><w:tblW w:w="9600" w:type="dxa"/><w:tblBorders>`)
		for _, side := range []string{"top", "left", "bottom", "right", "insideH", "insideV"} {
			b.WriteString(`<w:` + side + ` w:val="single" w:sz="4" w:space="0" w:color="000000"/>`)
		}
		b.WriteString(`</w:tblBorders></w:tblPr>`)
		row := func(cells []string, header bool) {
			b.WriteString("<w:tr>")
			for i, c := range cells {
				b.WriteString(wCell(c, int(total*ws[i]/sum), header))
			}
			b.WriteString("</w:tr>")
		}
		row(t.Columns, true)
		for _, r := range t.Rows {
			row(r, false)
		}
		b.WriteString(`</w:tbl>`)
	}
	b.WriteString(wPara(d.Footer, 10, false, "right"))
	b.WriteString(`<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="850" w:bottom="1134" w:left="1418"/></w:sectPr></w:body></w:document>`)
	return zipFiles(w, [][2]string{
		{"[Content_Types].xml", docxTypes}, {"_rels/.rels", docxRels}, {"word/document.xml", b.String()},
	})
}

// ---------------------------- XLSX (SpreadsheetML) ----------------------------

const xlsxTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>`

const xlsxRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`

const xlsxWorkbookTpl = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="%s" sheetId="1" r:id="rId1"/></sheets></workbook>`

const xlsxWbRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`

// стили: 0 — обычный, 1 — полужирный заголовок с заливкой и рамкой, 2 — ячейка с рамкой, 3 — крупный заголовок
const xlsxStyles = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="14"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD9E2F3"/></patternFill></fill></fills>
<borders count="2"><border/><border><left style="thin"/><right style="thin"/><top style="thin"/><bottom style="thin"/></border></borders>
<cellStyleXfs count="1"><xf/></cellStyleXfs>
<cellXfs count="4"><xf/><xf fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"/><xf borderId="1" applyBorder="1"/><xf fontId="2" applyFont="1"/></cellXfs>
</styleSheet>`

func colName(i int) string {
	s := ""
	for i++; i > 0; i = (i - 1) / 26 {
		s = string(rune('A'+(i-1)%26)) + s
	}
	return s
}

// WriteXLSX формирует книгу Excel; числовые значения записываются как числа.
func WriteXLSX(w io.Writer, d *Document) error {
	var b strings.Builder
	rowNum := 0
	maxCols := 2
	addRow := func(cells []string, style int) {
		rowNum++
		fmt.Fprintf(&b, `<row r="%d">`, rowNum)
		for i, c := range cells {
			ref := colName(i) + strconv.Itoa(rowNum)
			if v, err := strconv.ParseFloat(strings.Replace(c, ",", ".", 1), 64); err == nil && style != 1 {
				fmt.Fprintf(&b, `<c r="%s" s="%d"><v>%g</v></c>`, ref, style, v)
			} else {
				fmt.Fprintf(&b, `<c r="%s" s="%d" t="inlineStr"><is><t>%s</t></is></c>`, ref, style, esc(c))
			}
		}
		b.WriteString(`</row>`)
	}
	addRow([]string{d.Title}, 3)
	addRow([]string{d.Subtitle}, 0)
	for _, f := range d.Fields {
		addRow([]string{f[0], f[1]}, 0)
	}
	for _, t := range d.Tables {
		rowNum++
		addRow([]string{t.Heading}, 3)
		addRow(t.Columns, 1)
		for _, r := range t.Rows {
			addRow(r, 2)
		}
		if len(t.Columns) > maxCols {
			maxCols = len(t.Columns)
		}
	}
	var cols strings.Builder
	cols.WriteString("<cols>")
	for i := 1; i <= maxCols; i++ {
		fmt.Fprintf(&cols, `<col min="%d" max="%d" width="%d" customWidth="1"/>`, i, i, 22)
	}
	cols.WriteString("</cols>")
	sheet := `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">` +
		cols.String() + `<sheetData>` + b.String() + `</sheetData></worksheet>`
	sheetName := d.SheetName
	if sheetName == "" {
		sheetName = "Отчет"
	}
	return zipFiles(w, [][2]string{
		{"[Content_Types].xml", xlsxTypes}, {"_rels/.rels", xlsxRels}, {"xl/workbook.xml", fmt.Sprintf(xlsxWorkbookTpl, esc(sheetName))},
		{"xl/_rels/workbook.xml.rels", xlsxWbRels}, {"xl/styles.xml", xlsxStyles},
		{"xl/worksheets/sheet1.xml", sheet},
	})
}
