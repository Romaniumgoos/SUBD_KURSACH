import docx
import xml.etree.ElementTree as ET
import re

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx')
with open('verify_outlines.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        pPr = p._p.pPr
        if pPr is not None:
            xml_str = ET.tostring(pPr, encoding='unicode')
            m = re.search(r'outlineLvl[^>]+val="([^"]+)"', xml_str)
            if m:
                out.write(f"P{i} [Outline Level {m.group(1)}]: '{t[:60]}'\n")
print("Saved to verify_outlines.txt")
