import docx

doc_path = '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая_самая.docx'
doc = docx.Document(doc_path)
sdt = doc._body._element[47]
ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
w_anchor = '{' + ns['w'] + '}anchor'
w_name = '{' + ns['w'] + '}name'

# Check bookmarks in doc._body._element
bookmarks = {}
for el in doc._body._element.findall('.//w:bookmarkStart', ns):
    name = el.attrib.get(w_name)
    parent = el.getparent()
    text = ''.join(parent.itertext()).strip() if parent is not None else ''
    bookmarks[name] = text

with open('06_Служебные_скрипты_и_дампы/toc_bookmarks_map.txt', 'w', encoding='utf-8') as out:
    for idx, p in enumerate(sdt.findall('.//w:p', ns)):
        hyperlink = p.find('.//w:hyperlink', ns)
        anchor = hyperlink.attrib.get(w_anchor) if hyperlink is not None else None
        t_nodes = [t.text for t in p.findall('.//w:t', ns)]
        full_text = ' '.join(t_nodes)
        bm_text = bookmarks.get(anchor, 'NOT FOUND')
        out.write(f"P{idx:02d}: anchor={anchor} | text={full_text} | target_heading={bm_text}\n")

print("Done mapping.")
