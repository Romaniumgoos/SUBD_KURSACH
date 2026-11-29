import xml.etree.ElementTree as ET
import re

tree = ET.parse('diagram_db_schema.drawio')
root = tree.getroot()

with open('schema_dump.txt', 'w', encoding='utf-8') as f:
    for c in root.findall('.//mxCell'):
        val = re.sub(r'<[^>]+>', ' ', c.attrib.get('value', '')).strip()
        val = ' '.join(val.split())
        style = c.attrib.get('style', '')
        src = c.attrib.get('source')
        tgt = c.attrib.get('target')
        
        if 'swimlane' in style or 'shape=table' in style:
            f.write(f"TABLE [{c.attrib.get('id')}]: {val}\n")
        elif src or tgt or c.attrib.get('edge') == '1':
            f.write(f"EDGE: {src} --> {tgt} | {val}\n")

print("Dumped schema_dump.txt")
