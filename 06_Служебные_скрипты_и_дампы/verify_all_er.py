import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

def test_er(file_path):
    print(f"Testing {file_path}...")
    tree = ET.parse(file_path)
    root = tree.getroot()
    for d in root.findall('.//diagram'):
        name = d.attrib.get('name')
        cells = d.findall('.//mxCell')
        edges = [c for c in cells if c.attrib.get('source') and c.attrib.get('target')]
        print(f"  Diagram: '{name}', total cells={len(cells)}, edges={len(edges)}")
        
test_er('ER_Chen_notation_polyclinic.drawio')
test_er('diagram_db_schema.drawio')
test_er('ER_diagram_DBMS_improved.drawio')
