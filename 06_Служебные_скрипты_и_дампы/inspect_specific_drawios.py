import xml.etree.ElementTree as ET
import zlib, base64, urllib.parse

def inspect_file(fname):
    print(f"=== {fname} ===")
    try:
        tree = ET.parse(fname)
        root = tree.getroot()
        for diagram in root.findall('.//diagram'):
            name = diagram.attrib.get('name', 'Unnamed')
            print(f"Page: {name}")
            # check if compressed or raw xml
            text = diagram.text
            if text:
                try:
                    data = base64.b64decode(text)
                    xml_str = zlib.decompress(data, -15).decode('utf-8')
                    xml_str = urllib.parse.unquote(xml_str)
                    print(f"  Length decompressed: {len(xml_str)}")
                    # print first 300 chars
                    m_labels = ET.fromstring(xml_str)
                    cells = m_labels.findall('.//mxCell')
                    labels = [c.attrib.get('value', '') for c in cells if c.attrib.get('value')]
                    clean_labels = [l.replace('&nbsp;', ' ').replace('<br>', ' ')[:30] for l in labels[:10]]
                    print(f"  Sample elements ({len(cells)} total cells):", clean_labels)
                except Exception as e:
                    print(f"  Decompress error: {e}")
            else:
                mxGraphModel = diagram.find('mxGraphModel')
                if mxGraphModel is not None:
                    cells = mxGraphModel.findall('.//mxCell')
                    labels = [c.attrib.get('value', '') for c in cells if c.attrib.get('value')]
                    clean_labels = [l.replace('&nbsp;', ' ').replace('<br>', ' ')[:30] for l in labels[:10]]
                    print(f"  Raw XML ({len(cells)} total cells):", clean_labels)
    except Exception as e:
        print(f"Error {fname}: {e}")

inspect_file('02_Диаграммы_ER_и_Схема_БД/diagram_db_schema.drawio')
inspect_file('03_Диаграммы_UML_и_BPMN/4labtppogotovo.drawio')
inspect_file('Диаграмма без названия.drawio')
