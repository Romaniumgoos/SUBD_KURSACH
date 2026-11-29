import xml.etree.ElementTree as ET

# 1. Читаем ациклическую диаграмму Чена
tree_chen = ET.parse('ER_Chen_notation_polyclinic.drawio')
root_chen = tree_chen.getroot()
chen_diagram_elem = root_chen.find('.//diagram')

# 2. Читаем файл ER_diagram_DBMS_improved.drawio
tree_imp = ET.parse('ER_diagram_DBMS_improved.drawio')
root_imp = tree_imp.getroot()

# Заменяем первую страницу (Page 1) на новую ациклическую страницу Чена
pages = root_imp.findall('.//diagram')
p1 = pages[0]
p1.clear()
p1.attrib.update(chen_diagram_elem.attrib)
p1.attrib['name'] = "ER-модель Чена (Ациклическая)"
p1.attrib['id'] = "chen_diagram_1"

# Копируем mxGraphModel из chen_diagram_elem
graph_model = chen_diagram_elem.find('.//mxGraphModel')
if graph_model is not None:
    p1.append(graph_model)

# 3. Обновляем Page 2 (Реляционная схема БД): устраняем циклы
p2 = pages[1]
p2.attrib['name'] = "Схема БД (Ациклическая)"

# В p2 найдем ребра, создающие циклы:
# Удаляем rel-patients-pd, rel-doctors-pd (таблицу patient_doctor либо убираем, либо ребра перенаправляем)
# rel-doctors-thr, rel-patients-thr -> rel-thr-iot
# rel-patients-alerts -> rel-iot-alerts
for c in list(p2.findall('.//mxCell')):
    cid = c.attrib.get('id', '')
    if cid in ['rel-patients-pd', 'rel-doctors-pd', 'rel-doctors-thr', 'rel-patients-thr', 'rel-patients-alerts']:
        p2.find('.//root').remove(c)
    elif cid == 'tbl-pd': # если есть сама таблица pd, скроем/удалим ее или заменим
        p2.find('.//root').remove(c)

# Добавим чистые ациклические ребра на Page 2:
root2 = p2.find('.//root')

# Ребро: tbl-iot --> tbl-alerts (1 : 0..N)
edge_iot_alerts = ET.SubElement(root2, 'mxCell', {
    'id': 'rel-iot-alerts',
    'edge': '1',
    'parent': '1',
    'source': 'tbl-iot',
    'target': 'tbl-alerts',
    'style': 'edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=none;strokeWidth=2;strokeColor=#b85450;labelBackgroundColor=#ffffff;fontSize=11;fontStyle=1;',
    'value': '1 : 0..N'
})
ET.SubElement(edge_iot_alerts, 'mxGeometry', {'relative': '1', 'as': 'geometry'})

# Ребро: tbl-thr --> tbl-iot (1 : 0..N)
edge_thr_iot = ET.SubElement(root2, 'mxCell', {
    'id': 'rel-thr-iot',
    'edge': '1',
    'parent': '1',
    'source': 'tbl-thr',
    'target': 'tbl-iot',
    'style': 'edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=none;strokeWidth=2;strokeColor=#d6b656;labelBackgroundColor=#ffffff;fontSize=11;fontStyle=1;',
    'value': '1 : 0..N'
})
ET.SubElement(edge_thr_iot, 'mxGeometry', {'relative': '1', 'as': 'geometry'})

# Сохраняем обновленный файл
tree_imp.write('ER_diagram_DBMS_improved.drawio', encoding='utf-8', xml_declaration=True)

print("Updated ER_diagram_DBMS_improved.drawio with acyclic structure!")
