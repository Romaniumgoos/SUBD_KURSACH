import xml.etree.ElementTree as ET
import re

tree_orig = ET.parse('lab3tppogotovoe.drawio')
tree_new = ET.parse('UseCase_diagram_unentangled.drawio')

def get_elements(tree):
    root = tree.getroot()
    id_to_name = {}
    nodes = {}
    edges = []
    for c in root.findall('.//mxCell'):
        val = c.attrib.get('value', '')
        clean = re.sub(r'<[^>]+>', ' ', val).replace('&#xa;', ' ').replace('&nbsp;', ' ').strip()
        clean = ' '.join(clean.split())
        cid = c.attrib.get('id')
        src = c.attrib.get('source')
        tgt = c.attrib.get('target')
        style = c.attrib.get('style', '')
        if src or tgt or c.attrib.get('edge') == '1':
            edges.append((cid, src, tgt, clean, style))
        elif clean:
            id_to_name[cid] = clean
            nodes[cid] = (clean, style)
    
    named_edges = []
    for cid, src, tgt, val, style in edges:
        sname = id_to_name.get(src, src)
        tname = id_to_name.get(tgt, tgt)
        if sname and tname and sname != 'None' and tname != 'None':
            named_edges.append((sname, tname, val))
    return nodes, named_edges

orig_nodes, orig_edges = get_elements(tree_orig)
new_nodes, new_edges = get_elements(tree_new)

orig_node_names = set(v[0] for v in orig_nodes.values())
new_node_names = set(v[0] for v in new_nodes.values())

with open('comparison_report.txt', 'w', encoding='utf-8') as f:
    f.write(f"Orig nodes count: {len(orig_node_names)}\n")
    f.write(f"New nodes count: {len(new_node_names)}\n\n")
    
    f.write("Nodes in orig but missing in new:\n")
    for n in sorted(orig_node_names):
        if n not in new_node_names:
            f.write(f"  - '{n}'\n")
            
    f.write("\nNodes in new but not in orig:\n")
    for n in sorted(new_node_names):
        if n not in orig_node_names:
            f.write(f"  - '{n}'\n")
            
    f.write(f"\nOrig edges count: {len(orig_edges)}\n")
    f.write(f"New edges count: {len(new_edges)}\n\n")
    
    orig_edge_set = set(orig_edges)
    new_edge_set = set(new_edges)
    
    f.write("Edges in orig but missing in new:\n")
    for e in orig_edge_set:
        if e not in new_edge_set:
            f.write(f"  - {e[0]} --> {e[1]} [{e[2]}]\n")
            
    f.write("\nEdges in new but not in orig:\n")
    for e in new_edge_set:
        if e not in orig_edge_set:
            f.write(f"  - {e[0]} --> {e[1]} [{e[2]}]\n")

print("Wrote comparison_report.txt successfully")
