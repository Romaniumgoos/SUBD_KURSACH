import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

tree = ET.parse('diagram_db_schema.drawio')
root = tree.getroot()

with open('schema_complete_dump.txt', 'w', encoding='utf-8') as f:
    for c in root.findall('.//mxCell'):
        cid = c.attrib.get('id')
        parent = c.attrib.get('parent')
        val = c.attrib.get('value', '').replace('\n', '\\n')
        style = c.attrib.get('style', '')
        src = c.attrib.get('source')
        tgt = c.attrib.get('target')
        geom = c.find('mxGeometry')
        gstr = f"x={geom.attrib.get('x')}, y={geom.attrib.get('y')}, w={geom.attrib.get('width')}, h={geom.attrib.get('height')}" if geom is not None else ""
        f.write(f"ID={cid} | Parent={parent} | Src={src} | Tgt={tgt} | Val='{val}' | Geom=({gstr}) | Style='{style[:60]}'\n")

print("Dumped complete schema!")
