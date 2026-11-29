import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

# 1. Читаем acyclic chen диаграмму из ER_Chen_notation_polyclinic.drawio
chen_tree = ET.parse('ER_Chen_notation_polyclinic.drawio')
chen_diagram_elem = chen_tree.getroot().find('.//diagram')

# 2. Читаем acyclic schema из diagram_db_schema.drawio
schema_tree = ET.parse('diagram_db_schema.drawio')
schema_diagram_elem = schema_tree.getroot().find('.//diagram')

# 3. Читаем ER_diagram_DBMS_improved.drawio и обновляем его
improved_tree = ET.parse('ER_diagram_DBMS_improved.drawio')
improved_root = improved_tree.getroot()

# Находим diagram с id 'chen_diagram_1' или первую страницу
diag_chen = None
diag_schema = None
for d in improved_root.findall('.//diagram'):
    if d.attrib.get('id') == 'chen_diagram_1' or 'Чен' in d.attrib.get('name', ''):
        diag_chen = d
    elif d.attrib.get('id') == '5Et32jwtV66bc59348N1' or 'Схема' in d.attrib.get('name', ''):
        diag_schema = d

if diag_chen is not None and chen_diagram_elem is not None:
    diag_chen.clear()
    diag_chen.attrib['name'] = 'Концептуальная ER (Чен, Ациклическая)'
    diag_chen.attrib['id'] = 'chen_diagram_1'
    for child in chen_diagram_elem:
        diag_chen.append(child)
    print("Page 1 (Chen) updated in ER_diagram_DBMS_improved.drawio")

if diag_schema is not None and schema_diagram_elem is not None:
    diag_schema.clear()
    diag_schema.attrib['name'] = 'Реляционная схема БД (Ациклическая)'
    diag_schema.attrib['id'] = '5Et32jwtV66bc59348N1'
    for child in schema_diagram_elem:
        diag_schema.append(child)
    print("Page 2 (Schema) updated in ER_diagram_DBMS_improved.drawio")

improved_tree.write('ER_diagram_DBMS_improved.drawio', encoding='utf-8', xml_declaration=True)
print("ER_diagram_DBMS_improved.drawio successfully synced!")
