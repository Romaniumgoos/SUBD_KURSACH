import docx
import re
import os

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_backup.docx')
with open('backup_images_info.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if 'graphic' in p._element.xml:
            blips = re.findall(r'embed="([^"]+)"', p._element.xml)
            caption = doc.paragraphs[i+1].text.strip() if i+1 < len(doc.paragraphs) else ''
            out.write(f"P{i} [GRAPHIC]: blips={blips}, next_p='{caption}'\n")
            # extract image file from rels
            for b in blips:
                rel = doc.part.rels.get(b)
                if rel:
                    out.write(f"   Rel {b} -> target={rel.target_ref}\n")
print("Saved to backup_images_info.txt")
