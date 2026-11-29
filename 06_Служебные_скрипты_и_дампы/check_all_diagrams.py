import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

def check_file(filename):
    print(f"=== {filename} ===")
    try:
        tree = ET.parse(filename)
        root = tree.getroot()
        for p in root.findall('.//diagram'):
            print(f"Diagram: {p.attrib.get('name')} (id={p.attrib.get('id')})")
            cells = p.findall('.//mxCell')
            edges = [c for c in cells if c.attrib.get('source') or c.attrib.get('target')]
            print(f"  Total cells: {len(cells)}, Total edges: {len(edges)}")
            for e in edges:
                src = e.attrib.get('source')
                tgt = e.attrib.get('target')
                val = e.attrib.get('value', '').replace('\n', ' ')
                eid = e.attrib.get('id')
                print(f"    [{eid}] {src} -> {tgt} : {val}")
    except Exception as ex:
        print(f"  Error: {ex}")

check_file("diagram_db_schema.drawio")
check_file("ER_Chen_notation_polyclinic.drawio")
