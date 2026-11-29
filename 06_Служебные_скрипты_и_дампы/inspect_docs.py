import docx
from docx.shared import Inches, Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

def inspect_docx(path):
    print(f"\n==================== INSPECTING: {path} ====================")
    try:
        doc = docx.Document(path)
    except Exception as e:
        print(f"Error opening {path}: {e}")
        return

    print(f"Number of sections: {len(doc.sections)}")
    for idx, s in enumerate(doc.sections):
        print(f"Section {idx+1}:")
        print(f"  Page width: {s.page_width.mm if s.page_width else 'None'} mm, height: {s.page_height.mm if s.page_height else 'None'} mm")
        print(f"  Margins (mm): Left={s.left_margin.mm if s.left_margin else 'None':.1f}, Right={s.right_margin.mm if s.right_margin else 'None':.1f}, Top={s.top_margin.mm if s.top_margin else 'None':.1f}, Bottom={s.bottom_margin.mm if s.bottom_margin else 'None':.1f}")
        print(f"  Footer distance: {s.footer_distance.mm if s.footer_distance else 'None':.1f} mm")
        print(f"  Different first page: {s.different_first_page_header_footer}")
        footer_paras = [p.text for p in s.footer.paragraphs if p.text.strip()]
        print(f"  Footer text: {footer_paras}")

    print(f"Number of paragraphs: {len(doc.paragraphs)}")
    print(f"Number of tables: {len(doc.tables)}")

    # Let's inspect headings and their styles
    headings = []
    figures = []
    tables = []
    
    for i, p in enumerate(doc.paragraphs):
        text = p.text.strip()
        if not text:
            continue
        # Check if heading
        if p.style.name.startswith('Heading') or text.isupper() or any(text.startswith(h) for h in ['ВВЕДЕНИЕ', 'ЗАКЛЮЧЕНИЕ', 'СПИСОК', 'ПРИЛОЖЕНИЕ', 'СОДЕРЖАНИЕ', '1 ', '2 ', '3 ', '4 ', '1.', '2.', '3.', '4.']):
            headings.append((i, p.style.name, p.alignment, text[:80]))
        if text.startswith('Рисунок') or 'Рисунок' in text[:20]:
            figures.append((i, p.alignment, text))
        if text.startswith('Таблица') or 'Таблица' in text[:20]:
            tables.append((i, p.alignment, text))

    print(f"\nFound {len(headings)} candidate headings:")
    for h in headings[:30]:
        print(f"  Para {h[0]}: [{h[1]} | align={h[2]}] {h[3]}")
    if len(headings) > 30:
        print(f"  ... and {len(headings)-30} more")

    print(f"\nFound {len(figures)} figure captions:")
    for f in figures:
        print(f"  Para {f[0]}: [align={f[1]}] {f[2]}")

    print(f"\nFound {len(tables)} table captions in paragraphs:")
    for t in tables:
        print(f"  Para {t[0]}: [align={t[1]}] {t[2]}")

inspect_docx('01_Пояснительная_записка/Записка Рогаль СУБД.docx')
inspect_docx('01_Пояснительная_записка/Записка.docx')
