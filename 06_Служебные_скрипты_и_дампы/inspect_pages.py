import xml.etree.ElementTree as ET

tree = ET.parse('ER_diagram_DBMS_improved.drawio')
root = tree.getroot()
pages = root.findall('.//diagram')
print(f"Total pages: {len(pages)}")
for p in pages:
    print(f"Page: '{p.attrib.get('name')}', id: '{p.attrib.get('id')}'")
