import docx
import re

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

citations = []
for p_idx, p in enumerate(doc.paragraphs):
    matches = re.findall(r'\[(\d+)\]', p.text)
    if matches:
        for m in matches:
            citations.append((int(m), p_idx, p.text[:80]))

print(f"Total citation occurrences in text: {len(citations)}")
seen = []
for c in citations:
    if c[0] not in seen:
        seen.append(c[0])
print(f"Order of first appearances: {seen}")

for c in citations:
    print(f"  Source [{c[0]}] in P{c[1]}: \"{c[2]}...\"")
