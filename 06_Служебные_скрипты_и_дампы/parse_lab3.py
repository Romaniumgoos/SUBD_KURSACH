import xml.etree.ElementTree as ET
import re

tree = ET.parse('lab3tppogotovoe.drawio')
root = tree.getroot()

cells = root.findall('.//mxCell')
nodes = {}
edges = []

for c in cells:
    cid = c.attrib.get('id')
    val = c.attrib.get('value', '')
    source = c.attrib.get('source')
    target = c.attrib.get('target')
    style = c.attrib.get('style', '')
    
    clean_val = re.sub(r'<[^>]+>', ' ', val).replace('&#xa;', '\n').replace('&nbsp;', ' ').strip()
    
    if source or target or c.attrib.get('edge') == '1':
        edges.append((cid, source, target, clean_val, style))
    else:
        nodes[cid] = (clean_val, style, c.find('mxGeometry'))

with open('lab3_structure.txt', 'w', encoding='utf-8') as out:
    out.write(f"Total Nodes: {len(nodes)}\n")
    for cid, (val, style, geo) in nodes.items():
        if val or geo is not None:
            g_info = f"x={geo.attrib.get('x')}, y={geo.attrib.get('y')}, w={geo.attrib.get('width')}, h={geo.attrib.get('height')}" if geo is not None else ""
            out.write(f"Node [{cid}]: '{val}' | {g_info} | Style: {style[:60]}\n")

    out.write(f"\nTotal Edges: {len(edges)}\n")
    for cid, src, tgt, val, style in edges:
        src_val = nodes.get(src, ('None',))[0] if src in nodes else src
        tgt_val = nodes.get(tgt, ('None',))[0] if tgt in nodes else tgt
        out.write(f"Edge [{cid}]: '{src_val}' ({src}) --> '{tgt_val}' ({tgt}) | label='{val}' | style={style[:60]}\n")

print("Wrote lab3_structure.txt successfully!")
