import xml.etree.ElementTree as ET

tree = ET.parse('03_Диаграммы_UML_и_BPMN/4labtppogotovo.drawio')
with open('4lab_pages_dump.txt', 'w', encoding='utf-8') as out:
    for i, d in enumerate(tree.findall('.//diagram')):
        name = d.attrib.get('name', f'Page-{i}')
        out.write(f"=== Page {i}: {name} ===\n")
        model = d.find('mxGraphModel')
        if model is not None:
            cells = model.findall('.//mxCell')
            out.write(f"Total cells: {len(cells)}\n")
            for c in cells:
                val = c.attrib.get('value', '').strip()
                if val:
                    clean_val = val.replace('\n', ' | ').replace('&nbsp;', ' ')[:80]
                    out.write(f"  [{c.attrib.get('id')}]: {clean_val}\n")
print("Saved to 4lab_pages_dump.txt")
