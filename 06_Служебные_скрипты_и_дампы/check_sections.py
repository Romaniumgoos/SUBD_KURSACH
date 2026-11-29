import docx

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

print(f"Total sections: {len(doc.sections)}")
for i, s in enumerate(doc.sections):
    print(f"\n--- Section {i+1} ---")
    print(f"Start type: {s.start_type}")
    print(f"Page size: {s.page_width.mm:.1f} x {s.page_height.mm:.1f} mm")
    print(f"Margins (mm): L={s.left_margin.mm:.1f}, R={s.right_margin.mm:.1f}, T={s.top_margin.mm:.1f}, B={s.bottom_margin.mm:.1f}")
    print(f"Header dist: {s.header_distance.mm:.1f} mm, Footer dist: {s.footer_distance.mm:.1f} mm")
    print(f"Different first page: {s.different_first_page_header_footer}")
    
    # Check headers
    for h_name, h in [('header', s.header), ('first_page_header', s.first_page_header)]:
        paras = [p.text for p in h.paragraphs if p.text.strip()]
        if paras:
            print(f"  {h_name}: {paras}")
            
    # Check footers
    for f_name, f in [('footer', s.footer), ('first_page_footer', s.first_page_footer)]:
        paras = [p.text for p in f.paragraphs if p.text.strip()]
        xmls = [p._p.xml for p in f.paragraphs if 'w:fldSimple' in p._p.xml or 'PAGE' in p._p.xml]
        print(f"  {f_name}: paras={paras}, has_PAGE_field={len(xmls) > 0}")
