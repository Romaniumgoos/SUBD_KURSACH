import docx
import re

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

print("Searching for brackets or citations in body paragraphs 48 to 137:")
for i in range(48, 137):
    p = doc.paragraphs[i]
    if '[' in p.text or ']' in p.text or 'источник' in p.text.lower() or 'литератур' in p.text.lower():
        print(f"P{i}: {p.text}")
