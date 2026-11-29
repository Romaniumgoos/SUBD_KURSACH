import xml.etree.ElementTree as ET
import re

tree = ET.parse('ER_Chen_notation_polyclinic.drawio')
root = tree.getroot()

with open('er_full_dump.txt', 'w', encoding='utf-8') as f:
    for c in root.findall('.//mxCell'):
        cid = c.attrib.get('id')
        val = re.sub(r'<[^>]+>', ' ', c.attrib.get('value', '')).strip()
        val = ' '.join(val.split())
        style = c.attrib.get('style', '')
        src = c.attrib.get('source')
        tgt = c.attrib.get('target')
        
        if src or tgt or c.attrib.get('edge') == '1':
            f.write(f"EDGE [{cid}]: {src} --> {tgt} | label='{val}'\n")
        elif c.attrib.get('vertex') == '1':
            f.write(f"VERTEX [{cid}]: '{val}' | style={style}\n")

print("Dumped er_full_dump.txt")
