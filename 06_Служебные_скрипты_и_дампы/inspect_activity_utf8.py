import xml.etree.ElementTree as ET

tree = ET.parse('Схема_алгоритма_активность.drawio')
with open('activity_nodes.txt', 'w', encoding='utf-8') as out:
    for c in tree.findall('.//mxCell'):
        v = c.attrib.get('value', '').strip()
        geom = c.find('mxGeometry')
        style = c.attrib.get('style', '')
        if v or geom is not None:
            g_str = f"x={geom.attrib.get('x')}, y={geom.attrib.get('y')}, w={geom.attrib.get('width')}, h={geom.attrib.get('height')}" if geom is not None else ""
            out.write(f"ID={c.attrib.get('id')}: '{v}' [{g_str}] style={style[:40]}\n")
print("Saved to activity_nodes.txt")
