import zipfile
import xml.etree.ElementTree as ET
import re

with zipfile.ZipFile('Веб-сервис для интегрированной системы поликлиники.docx') as z:
    xml_content = z.read('word/document.xml')
    root = ET.fromstring(xml_content)
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    texts = []
    for p in root.findall('.//w:p', ns):
        p_texts = [t.text for t in p.findall('.//w:t', ns) if t.text]
        if p_texts:
            texts.append(''.join(p_texts))

full_text = '\n'.join(texts)
with open('course_doc_text.txt', 'w', encoding='utf-8') as f:
    f.write(full_text)

matches = re.findall(r'.{0,60}(?:ER[- ]|сущност|диаграмм.{0,10}данных|баз.{1,3}данных).{0,60}', full_text, re.IGNORECASE)
print(f"Total paragraphs: {len(texts)}, Matches found: {len(matches)}")
for m in matches[:15]:
    print('  ->', m.strip().replace('\n', ' '))
