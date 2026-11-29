import docx
from docx.shared import Mm, Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

def analyze_full(path, out_file):
    doc = docx.Document(path)
    out_file.write(f"\n{'='*70}\nANALYSIS OF: {path}\n{'='*70}\n")
    
    # Sections
    out_file.write(f"Sections count: {len(doc.sections)}\n")
    for i, s in enumerate(doc.sections):
        out_file.write(f"--- Section {i+1} ---\n")
        out_file.write(f"  Page size: {s.page_width.mm:.1f} x {s.page_height.mm:.1f} mm\n")
        out_file.write(f"  Margins: Left={s.left_margin.mm:.1f}mm, Right={s.right_margin.mm:.1f}mm, Top={s.top_margin.mm:.1f}mm, Bottom={s.bottom_margin.mm:.1f}mm\n")
        out_file.write(f"  Header dist={s.header_distance.mm:.1f}mm, Footer dist={s.footer_distance.mm:.1f}mm\n")
        out_file.write(f"  Different first page: {s.different_first_page_header_footer}\n")
        out_file.write(f"  Header paragraphs: {[p.text for p in s.header.paragraphs if p.text.strip()]}\n")
        out_file.write(f"  Footer paragraphs: {[p.text for p in s.footer.paragraphs if p.text.strip()]}\n")
        
        # Check XML for page numbering in footer
        for p in s.footer.paragraphs:
            xml = p._p.xml
            if 'w:fldSimple' in xml or 'w:instrText' in xml or 'PAGE' in xml:
                out_file.write(f"    [Footer contains PAGE field! XML has page number]\n")

    out_file.write(f"\nTotal paragraphs: {len(doc.paragraphs)}\n")
    out_file.write(f"Total tables: {len(doc.tables)}\n\n")

    for idx, p in enumerate(doc.paragraphs):
        txt = p.text.strip()
        if not txt:
            continue
        
        # Format details
        align = p.alignment
        pf = p.paragraph_format
        left_indent = pf.left_indent.mm if pf.left_indent else 0
        first_line = pf.first_line_indent.mm if pf.first_line_indent else 0
        sp_before = pf.space_before.pt if pf.space_before else 0
        sp_after = pf.space_after.pt if pf.space_after else 0
        line_sp = pf.line_spacing
        
        # Runs font info
        fonts = set()
        sizes = set()
        bolds = set()
        for r in p.runs:
            if r.font.name:
                fonts.add(r.font.name)
            if r.font.size:
                sizes.add(r.font.size.pt)
            if r.bold:
                bolds.add(True)
                
        out_file.write(f"P{idx:03d} [{p.style.name} | align={align} | 1st_ind={first_line:.1f}mm | L_ind={left_indent:.1f}mm | bef={sp_before}pt | aft={sp_after}pt | lsp={line_sp} | fonts={list(fonts)} | sizes={list(sizes)} | bold={list(bolds)}]:\n")
        out_file.write(f"     \"{txt[:120]}\"\n")

with open('06_Служебные_скрипты_и_дампы/docs_comparison.txt', 'w', encoding='utf-8') as f:
    analyze_full('01_Пояснительная_записка/Записка Рогаль СУБД.docx', f)
    analyze_full('01_Пояснительная_записка/Записка.docx', f)

print("Comparison written to docs_comparison.txt")
