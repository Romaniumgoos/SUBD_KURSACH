import zipfile
import re
import os

files = [
    '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная.docx',
    '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx',
    '01_Пояснительная_записка/Записка Рогаль СУБД.docx',
    'Записка Рогаль СУБД.docx'
]

for path in files:
    if not os.path.exists(path):
        print(f"File not found: {path}")
        continue
    try:
        with zipfile.ZipFile(path, 'r') as z:
            doc_xml = z.read('word/document.xml').decode('utf-8')
            rels_xml = z.read('word/_rels/document.xml.rels').decode('utf-8')
            print(f"=== {path} (size: {os.path.getsize(path)}, mtime: {os.path.getmtime(path)}) ===")
            footers = re.findall(r'<w:footerReference[^>]+/>', doc_xml)
            print("  Footers in doc:", footers)
            for f_match in footers:
                m = re.search(r'r:id="([^"]+)"', f_match)
                if m:
                    rid = m.group(1)
                    rel_match = re.search(r'Id="' + rid + r'"[^>]+Target="([^"]+)"', rels_xml)
                    if rel_match:
                        print(f"    {rid} -> {rel_match.group(1)}")
                    else:
                        print(f"    {rid} -> NOT FOUND IN RELS!")
    except Exception as e:
        print(f"Error {path}: {e}")
