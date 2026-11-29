import zipfile
import xml.etree.ElementTree as ET

with zipfile.ZipFile('Теория ЛР-2, 5 (3).docx') as z:
    xml_content = z.read('word/document.xml')
    root = ET.fromstring(xml_content)
    
    # namespaces
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    texts = []
    for p in root.findall('.//w:p', ns):
        p_texts = [t.text for t in p.findall('.//w:t', ns) if t.text]
        if p_texts:
            texts.append(''.join(p_texts))

with open('theory_extracted.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(texts))

print(f"Extracted {len(texts)} paragraphs to theory_extracted.txt")
