import xml.etree.ElementTree as ET
import re

tree = ET.parse('ER_Chen_notation_polyclinic.drawio')
root = tree.getroot()

id_to_cell = {}
for c in root.findall('.//mxCell'):
    cid = c.attrib.get('id')
    val = c.attrib.get('value', '')
    clean = re.sub(r'<[^>]+>', ' ', val).replace('&#xa;', ' ').strip()
    clean = ' '.join(clean.split())
    style = c.attrib.get('style', '')
    id_to_cell[cid] = {'val': clean, 'style': style, 'source': c.attrib.get('source'), 'target': c.attrib.get('target')}

entities = {}
relationships = {}
attributes = {}
edges = []

for cid, info in id_to_cell.items():
    style = info['style']
    val = info['val']
    if 'rhombus' in style:
        relationships[cid] = val
    elif 'ellipse' in style:
        attributes[cid] = val
    elif 'rounded=0' in style and not info['source'] and not info['target'] and val:
        entities[cid] = val
    elif info['source'] or info['target']:
        edges.append((cid, info['source'], info['target'], val))

with open('er_analysis.txt', 'w', encoding='utf-8') as f:
    f.write("=== ENTITIES ===\n")
    for cid, val in entities.items():
        f.write(f"[{cid}] {val}\n")
        
    f.write("\n=== RELATIONSHIPS (RHOMBUS) ===\n")
    for cid, val in relationships.items():
        f.write(f"[{cid}] {val}\n")
        
    f.write("\n=== CONNECTIONS BETWEEN ENTITIES & RELATIONSHIPS ===\n")
    # In Chen notation, Entity -- Edge -- Rhombus -- Edge -- Entity
    rel_connections = {}
    for cid, src, tgt, val in edges:
        s_ent = entities.get(src)
        s_rel = relationships.get(src)
        t_ent = entities.get(tgt)
        t_rel = relationships.get(tgt)
        
        ent = s_ent or t_ent
        rel = s_rel or t_rel
        if ent and rel:
            rel_id = src if s_rel else tgt
            card = val
            rel_connections.setdefault(rel_id, []).append((ent, card))

    for rel_id, conns in rel_connections.items():
        rel_name = relationships.get(rel_id, rel_id)
        f.write(f"Relation [{rel_name}]: connects " + " <--> ".join([f"{e} ({c})" for e, c in conns]) + "\n")

print("Wrote er_analysis.txt successfully!")
