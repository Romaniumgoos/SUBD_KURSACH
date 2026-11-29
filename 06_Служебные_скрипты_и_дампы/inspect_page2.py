import xml.etree.ElementTree as ET

tree = ET.parse('ER_diagram_DBMS_improved.drawio')
root = tree.getroot()

for p in root.findall('.//diagram'):
    pid = p.attrib.get('id')
    name = p.attrib.get('name')
    cells = p.findall('.//mxCell')
    edges = [c for c in cells if c.attrib.get('source') or c.attrib.get('target')]
    print(f"Page '{name}' (id={pid}): {len(cells)} cells, {len(edges)} edges")
    if pid == '5Et32jwtV66bc59348N1':
        print("  Page 2 edges:")
        for e in edges:
            val = e.attrib.get('value', '')
            src = e.attrib.get('source')
            tgt = e.attrib.get('target')
            print(f"    Edge [{e.attrib.get('id')}]: {src} --> {tgt} ({val})")
