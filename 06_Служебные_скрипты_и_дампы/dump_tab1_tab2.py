import xml.etree.ElementTree as ET

def dump_tab1_and_tab2():
    root = ET.parse('Диаграмма без названия.drawio').getroot()
    diagrams = root.findall('.//diagram')
    
    with open('06_Служебные_скрипты_и_дампы/tab1_tab2_details.txt', 'w', encoding='utf-8') as f:
        # Tab 1: Sequence
        f.write("=== TAB 1: SEQUENCE / BCE ===\n")
        d1 = diagrams[0]
        for c in d1.findall('.//mxCell'):
            val = c.attrib.get('value', '').replace('\n', ' ')
            cid = c.attrib.get('id')
            geo = c.find('mxGeometry')
            src = c.attrib.get('source')
            tgt = c.attrib.get('target')
            gx = geo.attrib.get('x') if geo is not None else ''
            gy = geo.attrib.get('y') if geo is not None else ''
            gw = geo.attrib.get('width') if geo is not None else ''
            gh = geo.attrib.get('height') if geo is not None else ''
            f.write(f"[{cid}] val='{val}', src={src}, tgt={tgt}, x={gx}, y={gy}, w={gw}, h={gh}\n")
            
        f.write("\n=== TAB 2: USE CASE ===\n")
        d2 = diagrams[1]
        for c in d2.findall('.//mxCell'):
            val = c.attrib.get('value', '').replace('\n', ' ')
            cid = c.attrib.get('id')
            src = c.attrib.get('source')
            tgt = c.attrib.get('target')
            style = c.attrib.get('style', '')
            if val or src or tgt:
                f.write(f"[{cid}] val='{val}', src={src}, tgt={tgt}\n")

if __name__ == '__main__':
    dump_tab1_and_tab2()
    print("Dump completed.")
