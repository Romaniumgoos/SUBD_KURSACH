import xml.etree.ElementTree as ET

def inspect():
    root = ET.parse('Диаграмма без названия.drawio').getroot()
    with open('06_Служебные_скрипты_и_дампы/drawio_inspected.txt', 'w', encoding='utf-8') as f:
        for i, d in enumerate(root.findall('.//diagram')):
            name = d.attrib.get('name')
            f.write(f"==================================================\n")
            f.write(f"Diagram {i+1}: Name = {name}, ID = {d.attrib.get('id')}\n")
            model = d.find('mxGraphModel')
            cells = model.findall('.//mxCell')
            f.write(f"Total cells: {len(cells)}\n")
            labels = [c.attrib.get('value') for c in cells if c.attrib.get('value')]
            f.write(f"Total non-empty labels: {len(labels)}\n")
            for j, val in enumerate(labels):
                clean_val = val.replace('\n', ' ').strip()
                f.write(f"  [{j+1}] {clean_val}\n")

if __name__ == '__main__':
    inspect()
