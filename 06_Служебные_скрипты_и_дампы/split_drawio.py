import os
import xml.etree.ElementTree as ET

def split_drawio():
    source_file = 'Диаграмма без названия.drawio'
    tree = ET.parse(source_file)
    root = tree.getroot()

    diagrams = root.findall('.//diagram')
    print(f"Found {len(diagrams)} diagrams in {source_file}")

    # Targets:
    # 0: Sequence (Страница-2)
    # 1: UseCase (Страница-3)
    # 2: ER Chen (Страница-4)

    mapping = [
        {
            'index': 0,
            'name': 'Диаграмма последовательности (BCE)',
            'files': [
                '03_Диаграммы_UML_и_BPMN/Диаграмма_последовательности_BCE.drawio',
                'Диаграмма_последовательности_BCE.drawio'
            ]
        },
        {
            'index': 1,
            'name': 'Диаграмма вариантов использования (Use Case)',
            'files': [
                '03_Диаграммы_UML_и_BPMN/Диаграмма_вариантов_использования.drawio',
                'Диаграмма_вариантов_использования.drawio'
            ]
        },
        {
            'index': 2,
            'name': 'ER-диаграмма Чена',
            'files': [
                '02_База_данных_ER_и_реляционная_схема/ER_диаграмма_Чена.drawio',
                'ER_диаграмма_Чена.drawio'
            ]
        }
    ]

    for item in mapping:
        idx = item['index']
        diag = diagrams[idx]
        diag_name = diag.attrib.get('name')
        print(f"Processing diagram index {idx} ({diag_name}) -> {item['name']}")

        # Create a new mxfile XML root
        new_root = ET.Element('mxfile', attrib={
            'host': root.attrib.get('host', 'Electron'),
            'agent': root.attrib.get('agent', 'Mozilla/5.0'),
            'version': root.attrib.get('version', '21.0.0'),
            'type': 'device'
        })
        new_root.append(diag)

        new_tree = ET.ElementTree(new_root)
        ET.indent(new_tree, space='  ')

        for target_path in item['files']:
            os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
            new_tree.write(target_path, encoding='utf-8', xml_declaration=True)
            print(f"  Wrote: {target_path}")

if __name__ == '__main__':
    split_drawio()
