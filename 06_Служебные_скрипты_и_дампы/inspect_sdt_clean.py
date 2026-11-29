import docx

doc = docx.Document('01_Пояснительная_записка/Записка.docx')
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

sdts = list(doc.element.iter(f"{{{W_NS}}}sdt"))
print(f"Found {len(sdts)} sdt blocks")

with open('06_Служебные_скрипты_и_дампы/sdt_dump.txt', 'w', encoding='utf-8') as f:
    for s in sdts:
        paras = list(s.iter(f"{{{W_NS}}}p"))
        f.write(f"SDT block with {len(paras)} paragraphs:\n")
        for p in paras:
            texts = [t.text for t in p.iter(f"{{{W_NS}}}t") if t.text]
            instrs = [t.text for t in p.iter(f"{{{W_NS}}}instrText") if t.text]
            links = [l.attrib.get(f"{{{W_NS}}}anchor") for l in p.iter(f"{{{W_NS}}}hyperlink")]
            f.write(f"  P: {''.join(texts)} | instrs={instrs} | anchors={links}\n")

print("Dumped sdt paragraphs.")
