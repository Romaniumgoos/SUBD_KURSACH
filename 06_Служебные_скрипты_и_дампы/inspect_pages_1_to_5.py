import docx
import xml.etree.ElementTree as ET

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx')

with open('pages_1_to_5_dump.txt', 'w', encoding='utf-8') as out:
    body = doc._body._element
    page_count = 1
    for i, child in enumerate(body):
        tag = child.tag.split('}')[-1]
        text = ''.join(child.itertext()).strip()
        xml_str = ET.tostring(child, encoding='unicode')
        has_page_break = '<w:br w:type="page"/>' in xml_str or 'pageBreakBefore' in xml_str
        has_sectPr = '<w:sectPr' in xml_str
        
        out.write(f"Child {i} [{tag}]: text='{text[:70]}'\n")
        if has_page_break:
            page_count += 1
            out.write(f"   >>> PAGE BREAK (Now entering page ~{page_count}) <<<\n")
        if has_sectPr:
            out.write(f"   >>> SECTION BREAK (sectPr) <<<\n")
        if page_count > 6:
            break

print("Saved to pages_1_to_5_dump.txt")
