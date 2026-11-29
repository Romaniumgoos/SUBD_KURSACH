"""Ведомость курсового проекта по образцу прошлой курсовой (шаблон template.docx).
Запуск: python make_ved.py <страниц_в_записке_с_ведомостью>"""
import re, sys, zipfile, shutil
PAGES = sys.argv[1] if len(sys.argv) > 1 else "81"
CODE = "БГУИР КП 6-05-0612-03 090"
NEW = {9: f"{CODE} ПЗ", 11: f"{PAGES} с.", 21: f"{CODE} ПЛ", 22: "Схемы БД и UML-диаграммы", 23: "Формат А1",
       101: f"{CODE} ПЗ", 120: "АИС управления процессом", 121: "мониторинга здоровья", 122: "пациентов",
       129: "Рогаль", 136: PAGES, 137: PAGES, 139: "Лаппо"}
z = zipfile.ZipFile("template.docx")
doc = z.read("word/document.xml").decode()
paras = list(re.finditer(r"<w:p[ >].*?</w:p>", doc, re.S))
out, pos = [], 0
for i, m in enumerate(paras):
    p = m.group(0)
    if i in NEW:
        runs = re.findall(r"<w:r[ >].*?</w:r>", p, re.S)
        runs = [r for r in runs if "<w:t" in r]
        first = runs[0]
        first = re.sub(r"<w:t(?: [^>]*)?>[^<]*</w:t>", f'<w:t xml:space="preserve">{NEW[i]}</w:t>', first, count=1)
        for r in runs:
            p = p.replace(r, "", 1)
        # вставить новую запись на место первого текстового прогона
        idx = m.group(0).find(runs[0])
        head = m.group(0)[:idx]
        rest = p[len(head):]
        p = head + first + rest
    out.append(doc[pos:m.start()]); out.append(p); pos = m.end()
out.append(doc[pos:])
doc = "".join(out)
dst = zipfile.ZipFile("Ведомость_курсового_проекта.docx", "w", zipfile.ZIP_DEFLATED)
for item in z.infolist():
    data = doc.encode() if item.filename == "word/document.xml" else z.read(item.filename)
    dst.writestr(item, data)
dst.close()
print("ok")
