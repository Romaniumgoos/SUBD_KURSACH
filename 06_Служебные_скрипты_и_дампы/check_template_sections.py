import docx

doc = docx.Document('01_Пояснительная_записка/Записка.docx')

print(f"Total sections: {len(doc.sections)}")

# To see which paragraph belongs to which section, we check sectPr elements
for idx, s in enumerate(doc.sections):
    print(f"\n--- Section {idx+1} ---")
    print(f"Margins (mm): L={s.left_margin.mm:.1f}, R={s.right_margin.mm:.1f}, T={s.top_margin.mm:.1f}, B={s.bottom_margin.mm:.1f}")
    print(f"Start type: {s.start_type}, diff_first={s.different_first_page_header_footer}")
    
# Let's search paragraphs for СОДЕРЖАНИЕ
found = False
for i, p in enumerate(doc.paragraphs):
    if "СОДЕРЖАНИЕ" in p.text.upper():
        print(f"Found СОДЕРЖАНИЕ at para {i}: '{p.text}'")
        found = True
if not found:
    print("No paragraph contains 'СОДЕРЖАНИЕ' in Записка.docx!")
