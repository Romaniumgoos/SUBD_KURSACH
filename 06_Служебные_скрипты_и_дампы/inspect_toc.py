import docx
import xml.etree.ElementTree as ET

doc_path = '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая_самая.docx'
doc = docx.Document(doc_path)

ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}

sdt = doc._body._element[47]
with open('06_Служебные_скрипты_и_дампы/toc_dump.txt', 'w', encoding='utf-8') as out:
    for idx, p in enumerate(sdt.findall('.//w:p', ns)):
        text = ''.join(p.itertext())
        pstyle = p.find('.//w:pStyle', ns)
        sval = pstyle.attrib.get(f'{{{ns["w"]}}}val') if pstyle is not None else None
        
        # Check field codes
        instr = [t.text for t in p.findall('.//w:instrText', ns)]
        
        out.write(f"--- P {idx} (style={sval}, instr={instr}) ---\n")
        out.write(f"TEXT: {text}\n")
        
        # Check XML structure
        out.write(f"XML: {ET.tostring(p, encoding='unicode')}\n\n")

print("TOC dumped.")
