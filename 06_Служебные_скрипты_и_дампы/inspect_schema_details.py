import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

tree = ET.parse('diagram_db_schema.drawio')
root = tree.getroot()

print("=== TABLES IN diagram_db_schema.drawio ===")
for c in root.findall('.//mxCell'):
    if c.attrib.get('vertex') == '1' and 'swimlane' in c.attrib.get('style', ''):
        geom = c.find('mxGeometry')
        gx = geom.attrib.get('x') if geom is not None else '?'
        gy = geom.attrib.get('y') if geom is not None else '?'
        print(f"Table [{c.attrib.get('id')}]: '{c.attrib.get('value')}' at ({gx}, {gy})")

print("\n=== EDGES IN diagram_db_schema.drawio ===")
for e in root.findall('.//mxCell'):
    if e.attrib.get('source') or e.attrib.get('target'):
        src = e.attrib.get('source')
        tgt = e.attrib.get('target')
        eid = e.attrib.get('id')
        val = e.attrib.get('value', '')
        style = e.attrib.get('style', '')
        print(f"Edge [{eid}]: {src} -> {tgt} (val='{val}') style='{style[:40]}'")
