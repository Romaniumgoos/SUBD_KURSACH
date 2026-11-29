package report

import (
	"bytes"
	"compress/zlib"
	_ "embed"
	"encoding/binary"
	"fmt"
	"io"
	"sort"
	"strings"
)

//go:embed fonts/DejaVuSans.ttf
var fontTTF []byte

// ttfFont — минимальный разбор TrueType: таблицы head, hhea, hmtx, cmap (формат 4).
type ttfFont struct {
	unitsPerEm uint16
	advances   []uint16
	cmap       map[rune]uint16
}

var font = parseTTF(fontTTF)

func parseTTF(b []byte) *ttfFont {
	u16 := func(o int) uint16 { return binary.BigEndian.Uint16(b[o:]) }
	u32 := func(o int) int { return int(binary.BigEndian.Uint32(b[o:])) }
	tables := map[string]int{}
	for i, n := 0, int(u16(4)); i < n; i++ {
		rec := 12 + 16*i
		tables[string(b[rec:rec+4])] = u32(rec + 8)
	}
	f := &ttfFont{unitsPerEm: u16(tables["head"] + 18), cmap: map[rune]uint16{}}
	nh := int(u16(tables["hhea"] + 34))
	for i := 0; i < nh; i++ {
		f.advances = append(f.advances, u16(tables["hmtx"]+4*i))
	}
	cm := tables["cmap"]
	for i, n := 0, int(u16(cm+2)); i < n; i++ {
		rec := cm + 4 + 8*i
		if u16(rec) != 3 || u16(rec+2) != 1 {
			continue
		}
		sub := cm + u32(rec+4)
		seg := int(u16(sub+6)) / 2
		ends, starts := sub+14, sub+16+2*seg
		deltas, ranges := starts+2*seg, starts+4*seg
		for s := 0; s < seg; s++ {
			start, end := int(u16(starts+2*s)), int(u16(ends+2*s))
			delta, ro := int(u16(deltas+2*s)), int(u16(ranges+2*s))
			for c := start; c <= end && c != 0xFFFF; c++ {
				g := 0
				if ro == 0 {
					g = (c + delta) & 0xFFFF
				} else if gi := int(u16(ranges + 2*s + ro + 2*(c-start))); gi != 0 {
					g = (gi + delta) & 0xFFFF
				}
				if g != 0 {
					f.cmap[rune(c)] = uint16(g)
				}
			}
		}
	}
	return f
}

func (f *ttfFont) width(g uint16) float64 {
	a := f.advances[len(f.advances)-1]
	if int(g) < len(f.advances) {
		a = f.advances[g]
	}
	return float64(a) * 1000 / float64(f.unitsPerEm)
}

// textWidth — ширина строки в пунктах при заданном кегле.
func textWidth(s string, size float64) float64 {
	w := 0.0
	for _, r := range s {
		w += font.width(font.cmap[r])
	}
	return w * size / 1000
}

// wrap разбивает текст на строки, не превышающие ширину max.
func wrap(s string, size, max float64) []string {
	var lines []string
	line := ""
	for _, word := range strings.Fields(s) {
		cand := strings.TrimSpace(line + " " + word)
		if textWidth(cand, size) > max && line != "" {
			lines = append(lines, line)
			cand = word
		}
		line = cand
	}
	return append(lines, line)
}

type pdfWriter struct {
	pages []*bytes.Buffer
	cur   *bytes.Buffer
	y     float64
	used  map[uint16]rune
}

const (
	pageW, pageH = 595.28, 841.89
	marginL      = 56.0
	marginR      = 42.0
	marginTop    = 50.0
	marginBottom = 50.0
	contentW     = pageW - marginL - marginR
)

func (p *pdfWriter) newPage() {
	p.cur = &bytes.Buffer{}
	p.pages = append(p.pages, p.cur)
	p.y = pageH - marginTop
}

func (p *pdfWriter) ensure(h float64) {
	if p.y-h < marginBottom {
		p.newPage()
	}
}

func (p *pdfWriter) text(x, y, size float64, s string, bold bool) {
	var hex strings.Builder
	for _, r := range s {
		g := font.cmap[r]
		p.used[g] = r
		fmt.Fprintf(&hex, "%04X", g)
	}
	mode := "0 Tr"
	if bold {
		mode = "2 Tr 0.35 w"
	}
	fmt.Fprintf(p.cur, "BT %s /F1 %.1f Tf %.2f %.2f Td <%s> Tj ET 0 Tr\n", mode, size, x, y, hex.String())
}

func (p *pdfWriter) paragraph(s string, size float64, bold bool, center bool) {
	for _, line := range wrap(s, size, contentW) {
		p.ensure(size * 1.5)
		x := marginL
		if center {
			x = marginL + (contentW-textWidth(line, size))/2
		}
		p.y -= size * 1.4
		p.text(x, p.y, size, line, bold)
	}
}

func (p *pdfWriter) table(t Table) {
	const size, pad = 8.5, 3.0
	ws, sum := widths(t), 0.0
	for _, x := range ws {
		sum += x
	}
	colW := make([]float64, len(ws))
	for i := range ws {
		colW[i] = contentW * ws[i] / sum
	}
	drawRow := func(cells []string, header bool) {
		wrapped, lines := make([][]string, len(cells)), 1
		for i, c := range cells {
			wrapped[i] = wrap(c, size, colW[i]-2*pad)
			lines = max(lines, len(wrapped[i]))
		}
		h := float64(lines)*size*1.25 + 2*pad
		p.ensure(h)
		top, x := p.y, marginL
		if header {
			fmt.Fprintf(p.cur, "0.85 0.89 0.95 rg %.2f %.2f %.2f %.2f re f 0 g\n", marginL, top-h, contentW, h)
		}
		for i := range cells {
			fmt.Fprintf(p.cur, "0.5 w %.2f %.2f %.2f %.2f re S\n", x, top-h, colW[i], h)
			for j, line := range wrapped[i] {
				p.text(x+pad, top-pad-size*(1.0+1.25*float64(j)), size, line, header)
			}
			x += colW[i]
		}
		p.y = top - h
	}
	drawRow(t.Columns, true)
	for _, r := range t.Rows {
		drawRow(r, false)
	}
}

// WritePDF формирует PDF 1.4 со встроенным шрифтом DejaVu Sans (Identity-H, кириллица).
func WritePDF(w io.Writer, d *Document) error {
	p := &pdfWriter{used: map[uint16]rune{}}
	p.newPage()
	p.paragraph(d.Title, 15, true, true)
	p.paragraph(d.Subtitle, 10.5, false, true)
	p.y -= 8
	for _, f := range d.Fields {
		p.paragraph(f[0]+": "+f[1], 10.5, false, false)
	}
	for _, t := range d.Tables {
		p.y -= 10
		p.ensure(60)
		p.paragraph(t.Heading, 12, true, false)
		p.y -= 4
		p.table(t)
	}
	p.y -= 12
	p.paragraph(d.Footer, 9, false, false)
	return p.output(w)
}

func (p *pdfWriter) output(w io.Writer) error {
	for i, pg := range p.pages {
		fmt.Fprintf(pg, "BT /F1 8 Tf %.2f 25 Td <%s> Tj ET\n", pageW/2-6, p.hex(fmt.Sprintf("%d", i+1)))
	}
	var out bytes.Buffer
	var offsets []int
	obj := func(body string) {
		offsets = append(offsets, out.Len())
		fmt.Fprintf(&out, "%d 0 obj\n%s\nendobj\n", len(offsets), body)
	}
	stream := func(dict string, data []byte) {
		var z bytes.Buffer
		zw := zlib.NewWriter(&z)
		zw.Write(data)
		zw.Close()
		obj(fmt.Sprintf("<< %s /Filter /FlateDecode /Length %d >>\nstream\n%s\nendstream", dict, z.Len(), z.Bytes()))
	}
	out.WriteString("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n")
	n := len(p.pages)
	kids := make([]string, n)
	for i := range kids {
		kids[i] = fmt.Sprintf("%d 0 R", 8+2*i)
	}
	obj("<< /Type /Catalog /Pages 2 0 R >>")
	obj(fmt.Sprintf("<< /Type /Pages /Kids [%s] /Count %d >>", strings.Join(kids, " "), n))
	obj("<< /Type /Font /Subtype /Type0 /BaseFont /DejaVuSans /Encoding /Identity-H /DescendantFonts [4 0 R] /ToUnicode 7 0 R >>")
	gids := make([]int, 0, len(p.used))
	for g := range p.used {
		gids = append(gids, int(g))
	}
	sort.Ints(gids)
	var wArr, bf strings.Builder
	for _, g := range gids {
		fmt.Fprintf(&wArr, "%d [%.0f] ", g, font.width(uint16(g)))
		fmt.Fprintf(&bf, "<%04X> <%04X>\n", g, p.used[uint16(g)])
	}
	obj("<< /Type /Font /Subtype /CIDFontType2 /BaseFont /DejaVuSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor 5 0 R /CIDToGIDMap /Identity /DW 600 /W [" + wArr.String() + "] >>")
	obj("<< /Type /FontDescriptor /FontName /DejaVuSans /Flags 32 /FontBBox [-1021 -463 1793 1232] /ItalicAngle 0 /Ascent 928 /Descent -236 /CapHeight 729 /StemV 80 /FontFile2 6 0 R >>")
	stream(fmt.Sprintf("/Length1 %d", len(fontTTF)), fontTTF)
	cmap := "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def /CMapName /Adobe-Identity-UCS def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n" +
		fmt.Sprintf("%d beginbfchar\n%sendbfchar\n", len(gids), bf.String()) + "endcmap CMapName currentdict /CMap defineresource pop end end"
	stream("", []byte(cmap))
	for i, pg := range p.pages {
		obj(fmt.Sprintf("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>", pageW, pageH, 9+2*i))
		stream("", pg.Bytes())
	}
	xref := out.Len()
	fmt.Fprintf(&out, "xref\n0 %d\n0000000000 65535 f \n", len(offsets)+1)
	for _, o := range offsets {
		fmt.Fprintf(&out, "%010d 00000 n \n", o)
	}
	fmt.Fprintf(&out, "trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n", len(offsets)+1, xref)
	_, err := w.Write(out.Bytes())
	return err
}

func (p *pdfWriter) hex(s string) string {
	var b strings.Builder
	for _, r := range s {
		g := font.cmap[r]
		p.used[g] = r
		fmt.Fprintf(&b, "%04X", g)
	}
	return b.String()
}
