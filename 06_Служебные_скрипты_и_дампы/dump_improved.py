import xml.etree.ElementTree as ET
import re

tree = ET.parse('ER_diagram_DBMS_improved.drawio')
root = tree.getroot()

with open('er_improved_dump.txt', 'w', encoding='utf-8') as f:
    for c in root.findall('.//mxCell'):
        cid = c.attrib.get('id')
        val = re.sub(r'<[^>]+>', ' ', c.attrib.get('value', '')).strip()
        val = ' '.join(val.split())
        style = c.attrib.get('style', '')
        src = c.attrib.get('source')
        tgt = c.attrib.get('target')
        if src or tgt or c.attrib.get('edge') == '1':
            f.write(f"EDGE [{cid}] {src} --> {tgt} | {val}\n")
        elif c.attrib.get('vertex') == '1' and 'rhombus' in style:
            f.write(f"REL [{cid}] {val}\n")
        elif c.attrib.get('vertex') == '1' and ('shape=ext' in style or 'rounded=0' in style) and 'ellipse' not in style:
            if len(val) > 1 and len(val) < 80:
                f.write(f"ENT [{cid}] {val}\n")

print("Dumped er_improved_dump.txt")
