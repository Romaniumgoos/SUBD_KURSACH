import xml.etree.ElementTree as ET

tree = ET.parse('03_Диаграммы_UML_и_BPMN/4labtppogotovo.drawio')
root = tree.getroot()
for i, d in enumerate(root.findall('.//diagram')):
    name = d.attrib.get('name')
    print(f"Index {i}: {name}")
    if name == 'Диаграмма активности':
        # Create a single page drawio file
        new_root = ET.Element('mxfile', {'host': 'app.diagrams.net'})
        new_root.append(d)
        new_tree = ET.ElementTree(new_root)
        new_tree.write('Схема_алгоритма_активность.drawio', encoding='utf-8', xml_declaration=True)
        print("Written Схема_алгоритма_активность.drawio successfully!")
