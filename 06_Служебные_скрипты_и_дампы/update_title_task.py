import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

# Open the cloned document
doc = docx.Document('Записка Рогаль СУБД.docx')

# Style helper: ensure Times New Roman 14pt, 1.5 line spacing, 1.25cm indent
def format_paragraph(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line_indent=Inches(0.49), space_after=Pt(0), line_spacing=1.5):
    p.alignment = align
    p.paragraph_format.first_line_indent = first_line_indent
    p.paragraph_format.space_after = space_after
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = line_spacing

def add_heading_1(doc, text):
    p = doc.add_paragraph()
    p.style = 'Heading 1'
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_heading_2(doc, text):
    p = doc.add_paragraph()
    p.style = 'Heading 2'
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0.49)
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_body_p(doc, text, bold_prefix=""):
    p = doc.add_paragraph()
    p.style = 'Normal'
    format_paragraph(p)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = 'Times New Roman'
        r_pre.font.size = Pt(14)
        r_pre.font.bold = True
        r_pre.font.color.rgb = RGBColor(0, 0, 0)
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_figure(doc, img_path, caption, width=Inches(6.2)):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.first_line_indent = Inches(0)
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(2)
        r_img = p_img.add_run()
        r_img.add_picture(img_path, width=width)
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.first_line_indent = Inches(0)
        p_cap.paragraph_format.space_before = Pt(2)
        p_cap.paragraph_format.space_after = Pt(8)
        p_cap.paragraph_format.keep_with_next = True
        r_cap = p_cap.add_run(caption)
        r_cap.font.name = 'Times New Roman'
        r_cap.font.size = Pt(12)
        r_cap.font.italic = False
        r_cap.font.color.rgb = RGBColor(0, 0, 0)

# ==============================================================
# 1. UPDATE TITLE PAGE AND TASK TABLE
# ==============================================================
print("Updating Title Page & Task Table...")

# Title page text
for p in doc.paragraphs:
    if 'Программный модуль …' in p.text:
        p.text = 'Программный комплекс веб-сервиса интегрированной информационной системы поликлиники'
        p.style = 'Body Text'
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.font.name = 'Times New Roman'
            r.font.size = Pt(14)
            r.font.bold = True

# Table 1: Signatures
t1 = doc.tables[0]
t1.rows[0].cells[2].paragraphs[0].text = 'А. С. Рогаль'
t1.rows[1].cells[2].paragraphs[0].text = 'А. И. Лаппо'
for r in t1.rows:
    for c in r.cells:
        for p in c.paragraphs:
            for run in p.runs:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(12)

# Table 2: Task Form
t2 = doc.tables[1]
# R10: Обучающейся -> Рогалю Алексею Сергеевичу
for c in t2.rows[10].cells[3:]:
    c.text = 'Рогалю Алексею Сергеевичу'

# R11: Курс 3, Группа 420601
t2.rows[11].cells[2].text = '3'
for c in t2.rows[11].cells[8:]:
    c.text = '420601'

# R12-13: Тема
for c in t2.rows[12].cells:
    if 'Тема' in c.text:
        c.text = 'Тема курсовой работы: Программный комплекс веб-сервиса интегрированной информационной системы поликлиники'
t2.rows[13].cells[0].text = ''

# R16-R19: Задачи
task_desc = (
    "Авторизация пользователей с разграничением прав (пациент, врач, лаборант, администратор); "
    "ведение электронных медицинских карт и расписания приёмов; автоматизация клинико-диагностической лаборатории; "
    "дистанционный мониторинг витальных показателей с носимых устройств (Wear OS); верификация медицинских норм и "
    "генерация критических оповещений; пакетное формирование направлений; экспорт и импорт данных (JSON, CSV, XML); "
    "формирование официальной медицинской отчетности (PDF, Excel)."
)
for c in t2.rows[16].cells:
    c.text = task_desc
for r_idx in [17, 18, 19]:
    for c in t2.rows[r_idx].cells:
        c.text = ''

# R23-24: Разделы
for c in t2.rows[23].cells:
    c.text = '2. Проектирование структуры веб-сервиса поликлиники'
for c in t2.rows[24].cells:
    c.text = '3. Разработка веб-сервиса поликлиники'

# R37-43: Календарный график
schedule_1 = (
    "Описание предметной области. Анализ систем-аналогов. Проектирование структуры веб-сервиса поликлиники. "
    "Проектирование базы данных. Проектирование приложения. Постановка задачи – 01.10.26"
)
schedule_2 = (
    "Разработка веб-сервиса поликлиники. Выбор и обоснование средств реализации. Реализация базы данных. "
    "Применение интеллектуальных инструментов в инженерном проектировании. Программная реализация приложения. "
    "Руководство пользователя и контрольные примеры – 01.11.26"
)
schedule_3 = (
    "Оформление графического материала и пояснительной записки. Отладка реализуемого проекта – 01.12.26"
)
for c in t2.rows[37].cells:
    c.text = schedule_1
for r_idx in [38, 39]:
    for c in t2.rows[r_idx].cells:
        c.text = ''
for c in t2.rows[40].cells:
    c.text = schedule_2
for r_idx in [41, 42, 43]:
    for c in t2.rows[r_idx].cells:
        c.text = ''
for c in t2.rows[44].cells:
    c.text = schedule_3
for c in t2.rows[45].cells:
    c.text = ''

# Signatures in Task Form
for c in t2.rows[49].cells[1:]:
    c.text = 'А. И. Лаппо'
for c in t2.rows[50].cells[1:]:
    c.text = 'А. С. Рогаль'

print("Title Page & Task Table updated successfully!")

doc.save('Записка Рогаль СУБД.docx')
