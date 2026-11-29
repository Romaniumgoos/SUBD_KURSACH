import docx

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx')
with open('current_toc_dump.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs[:45]):
        out.write(f"P{i} [style={p.style.name}]: '{p.text}'\n")
        # check runs and hyperlinks
        for child in p._element:
            tag = child.tag.split('}')[-1]
            if tag in ['hyperlink', 'fldSimple', 'sdt']:
                out.write(f"   child: {tag} -> {child.attrib}\n")
print("Saved to current_toc_dump.txt")
