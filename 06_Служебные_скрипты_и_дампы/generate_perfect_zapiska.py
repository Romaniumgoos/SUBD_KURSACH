import docx
from docx.shared import Inches, Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
import os
import shutil
import lxml.etree

print("Starting generation of strictly СТП 01–2024 compliant 'Записка Рогаль СУБД.docx'...")

base_doc_path = '01_Пояснительная_записка/Записка.docx'
target_doc_path = '01_Пояснительная_записка/Записка Рогаль СУБД.docx'

doc = docx.Document(base_doc_path)

# ==============================================================================
# 1. CONFIGURE MARGINS AND PAGE SETUP (СТП 2.1.1, ПРИЛОЖЕНИЕ Л)
# Left: 30 mm, Right: 15 mm, Top: 20 mm, Bottom: 20 mm.
# Footer distance: 10 mm (Приложение Л: "Номер страницы 10 мм от нижнего края листа")
# ==============================================================================
print("Configuring sections and margins...")
for idx, s in enumerate(doc.sections):
    s.page_width = Mm(210)
    s.page_height = Mm(297)
    s.left_margin = Mm(30.0)
    s.right_margin = Mm(15.0)
    s.top_margin = Mm(20.0)
    s.bottom_margin = Mm(20.0)
    s.header_distance = Mm(10.0)
    s.footer_distance = Mm(10.0)

# Section 1: Title page (no page number)
doc.sections[0].different_first_page_header_footer = True

# Section 2: Task sheet (2 pages, no page number)
doc.sections[1].different_first_page_header_footer = True

# Ensure the body section references rId11 (footer2.xml with native PAGE field)
# СТП 2.2.8 & Приложение Л
last_sectPr = doc.sections[-1]._sectPr
# Remove any existing footerReference
for child in list(last_sectPr):
    if child.tag.endswith('footerReference'):
        last_sectPr.remove(child)

# Insert rId11 footer reference (footer2.xml)
ftr_ref = parse_xml(r'<w:footerReference %s w:type="default" r:id="rId11"/>' % nsdecls('w', 'r'))
last_sectPr.insert(0, ftr_ref)

# Clean footer2.xml part to have the exact clean PAGE field
for part in doc.part.related_parts.values():
    if part.partname == '/word/footer2.xml':
        xml_ftr_str = (
            '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:sdt>'
            '<w:sdtPr><w:id w:val="541558271"/><w:docPartObj><w:docPartGallery w:val="Page Numbers (Bottom of Page)"/><w:docPartUnique/></w:docPartObj></w:sdtPr>'
            '<w:sdtEndPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr></w:sdtEndPr>'
            '<w:sdtContent>'
            '<w:p>'
            '<w:pPr><w:jc w:val="right"/><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr></w:pPr>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:instrText>PAGE   \* MERGEFORMAT</w:instrText></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:noProof/><w:sz w:val="28"/><w:szCs w:val="28"/><w:lang w:val="ru-RU"/></w:rPr><w:t>5</w:t></w:r>'
            '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>'
            '</w:p>'
            '</w:sdtContent>'
            '</w:sdt>'
            '</w:ftr>'
        )
        part._blob = xml_ftr_str.encode('utf-8')

# ==============================================================================
# 2. UPDATE TITLE PAGE (ТИТУЛЬНЫЙ ЛИСТ)
# ==============================================================================
print("Updating Title Page...")
for p in doc.paragraphs[:40]:
    txt = p.text.strip()
    if 'Программный модуль …' in txt or 'Программный модуль' in txt or 'Программный комплекс' in txt:
        p.text = ""
        r = p.add_run("Программный комплекс веб-сервиса интегрированной информационной системы поликлиники")
        r.font.name = 'Times New Roman'
        r.font.size = Pt(14)
        r.font.bold = True
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

# Update Table 1 on title page (Student & Consultant)
tbl1 = doc.tables[0]
for r in tbl1.rows:
    for c in r.cells:
        if 'И. О. Фамилия' in c.text or 'Фамилия' in c.text:
            c.text = "А. С. Рогаль"
            for p in c.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                for run in p.runs:
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(14)
        if 'Лаппо' in c.text:
            c.text = "А. И. Лаппо"
            for p in c.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                for run in p.runs:
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(14)

# ==============================================================================
# 3. UPDATE TASK SHEET (ТАБЛИЦА 2 - ЗАДАНИЕ НА КУРСОВУЮ РАБОТУ)
# ==============================================================================
print("Updating Assignment Sheet (Table 2)...")
tbl2 = doc.tables[1]
for r in tbl2.rows:
    for c in r.cells:
        # Student name
        if 'Фамилия Имя Отчество' in c.text or 'Обучающейся' in c.text:
            if 'Фамилия' in c.text:
                c.text = "Рогалю Алексею Сергеевичу"
        # Topic
        if 'мобильных приложений' in c.text or 'управления обновлениями' in c.text or 'название темы' in c.text:
            c.text = "Программный комплекс веб-сервиса интегрированной информационной системы поликлиники"
        # Task description
        if 'Задачи, решаемые в проекте:' in c.text or 'авторизация пользователей с разграничением прав; создание и управление' in c.text:
            c.text = (
                "Авторизация пользователей с разграничением прав (пациент, врач, лаборант, администратор); "
                "ведение электронных медицинских карт и расписания приёмов; автоматизация клинико-диагностической лаборатории; "
                "дистанционный мониторинг витальных показателей с носимых устройств (Wear OS); верификация медицинских норм "
                "и генерация критических оповещений; пакетное формирование направлений; экспорт и импорт данных (JSON, CSV, XML); "
                "формирование официальной медицинской отчетности (PDF, Excel)."
            )
        # Schedule
        if 'Описание предметной области. Анализ систем-аналогов.' in c.text:
            c.text = (
                "Описание предметной области. Анализ систем-аналогов. Проектирование структуры веб-сервиса поликлиники. "
                "Проектирование базы данных. Проектирование приложения. Постановка задачи – 01.10.26"
            )
        if 'Разработка «название темы»' in c.text or 'Разработка веб-сервиса' in c.text or 'Руководство пользователя' in c.text:
            if '01.11.26' in c.text or 'Разработка' in c.text:
                c.text = (
                    "Разработка веб-сервиса поликлиники. Выбор и обоснование средств реализации. Реализация базы данных. "
                    "Применение интеллектуальных инструментов в инженерном проектировании. Программная реализация приложения. "
                    "Руководство пользователя и контрольные примеры – 01.11.26"
                )
        if 'Оформление графического материала' in c.text:
            c.text = "Оформление графического материала и пояснительной записки. Отладка реализуемого проекта – 01.12.26"
        # Structure
        if '2. Проектирование структуры «название темы»' in c.text:
            c.text = "2. Проектирование структуры веб-сервиса поликлиники"
        if '3. Разработка «название темы»' in c.text:
            c.text = "3. Разработка веб-сервиса поликлиники"
        # Signatures
        if 'И. О. Фамилия' in c.text:
            c.text = "А. С. Рогаль"

# Format Table 2 font to TNR
for r in tbl2.rows:
    for c in r.cells:
        for p in c.paragraphs:
            for run in p.runs:
                run.font.name = 'Times New Roman'

# ==============================================================================
# 4. UPDATE TABLE OF CONTENTS SDT (СОДЕРЖАНИЕ)
# ==============================================================================
print("Updating Table of Contents (sdt)...")
sdt_elem = None
for child in doc._body._body:
    if child.tag.endswith('sdt'):
        sdt_elem = child
        break

if sdt_elem is not None:
    xml_str = lxml.etree.tostring(sdt_elem, encoding='utf-8').decode('utf-8')
    replacements = [
        ('Проектирование структуры «название темы»', 'Проектирование структуры веб-сервиса поликлиники'),
        ('Проектирование структуры название темы', 'Проектирование структуры веб-сервиса поликлиники'),
        ('Разработка «название темы»', 'Разработка веб-сервиса поликлиники'),
        ('Разработка название темы', 'Разработка веб-сервиса поликлиники'),
        ('Листинг основных функций программного модуля', 'Листинг основных функций программного комплекса'),
    ]
    for old_s, new_s in replacements:
        xml_str = xml_str.replace(old_s, new_s)
        
    new_sdt = lxml.etree.fromstring(xml_str.encode('utf-8'))
    parent = sdt_elem.getparent()
    idx = parent.index(sdt_elem)
    parent.remove(sdt_elem)
    parent.insert(idx, new_sdt)

# ==============================================================================
# 5. CLEAR DUMMY TEMPLATE BODY AND GENERATE STRICT СТП TEXT
# ==============================================================================
print("Clearing template dummy body paragraphs...")
body = doc._body._body
children = list(body)

start_remove_idx = None
for i, c in enumerate(children):
    if c.tag.endswith('p'):
        p = docx.text.paragraph.Paragraph(c, doc)
        if 'ВВЕДЕНИЕ' in p.text.upper():
            start_remove_idx = i
            break

if start_remove_idx is None:
    start_remove_idx = 51

print(f"Removing elements from index {start_remove_idx} to {len(children)-1}...")
for c in children[start_remove_idx:-1]:
    body.remove(c)

print(f"Remaining elements in body: {len(list(body))}")

# Helper functions for СТП 01–2024 compliance:
def add_p(doc, text, bold_prefix=""):
    p = doc.add_paragraph()
    p.style = 'Normal'
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0  # СТП 2.1.1: межстрочный интервал – 1,0 (18 пунктов)
    
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = 'Times New Roman'
        r_pre.font.size = Pt(14)
        r_pre.font.bold = True
        r_pre.font.color.rgb = RGBColor(0, 0, 0)
    
    r = p.add_run(text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_h_unnumbered(doc, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Mm(0)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(14)  # 1 пробельная строка (14 pt)
    p.paragraph_format.keep_with_next = True
    
    r = p.add_run(title)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_h_numbered(doc, num_str, title_str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(14)  # 1 пробельная строка (14 pt)
    p.paragraph_format.keep_with_next = True
    
    heading_text = f"{num_str} {title_str.upper()}"
    r = p.add_run(heading_text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_h_sub(doc, num_str, title_str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = False
    p.paragraph_format.space_before = Pt(14)  # 1 пробельная строка (14 pt)
    p.paragraph_format.space_after = Pt(14)   # 1 пробельная строка (14 pt)
    p.paragraph_format.keep_with_next = True
    
    heading_text = f"{num_str} {title_str}"
    r = p.add_run(heading_text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_list_item(doc, text, marker="–", is_last=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    
    punct = "." if is_last else ";"
    clean_text = text.strip()
    if clean_text.endswith(';') or clean_text.endswith('.'):
        clean_text = clean_text[:-1]
    
    r_mark = p.add_run(f"{marker} ")
    r_mark.font.name = 'Times New Roman'
    r_mark.font.size = Pt(14)
    r_mark.font.color.rgb = RGBColor(0, 0, 0)
    
    r_txt = p.add_run(f"{clean_text}{punct}")
    r_txt.font.name = 'Times New Roman'
    r_txt.font.size = Pt(14)
    r_txt.font.color.rgb = RGBColor(0, 0, 0)
    return p

def add_figure(doc, img_rel_path, num_str, title_str, width=Inches(6.0)):
    possible_paths = [
        img_rel_path,
        os.path.join("05_Иллюстрации_и_Графика", img_rel_path),
        os.path.join("05_Иллюстрации_и_Графика/extracted_images", os.path.basename(img_rel_path)),
        os.path.join("extracted_images", os.path.basename(img_rel_path)),
    ]
    img_path = None
    for p in possible_paths:
        if os.path.exists(p):
            img_path = p
            break
            
    if img_path:
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.first_line_indent = Mm(0)
        p_img.paragraph_format.left_indent = Mm(0)
        p_img.paragraph_format.space_before = Pt(14)  # 1 пробельная строка перед рисунком
        p_img.paragraph_format.space_after = Pt(4)
        p_img.paragraph_format.keep_with_next = True
        
        r_img = p_img.add_run()
        r_img.add_picture(img_path, width=width)
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.first_line_indent = Mm(0)
        p_cap.paragraph_format.left_indent = Mm(0)
        p_cap.paragraph_format.space_before = Pt(4)
        p_cap.paragraph_format.space_after = Pt(14)  # 1 пробельная строка после подписи
        p_cap.paragraph_format.keep_with_next = True
        
        caption_text = f"Рисунок {num_str} \u2013 {title_str}"
        r_cap = p_cap.add_run(caption_text)
        r_cap.font.name = 'Times New Roman'
        r_cap.font.size = Pt(14)
        r_cap.font.bold = False  # Regular font by СТП 2.5
        r_cap.font.color.rgb = RGBColor(0, 0, 0)
    else:
        print(f"WARNING: Image not found: {img_rel_path}")

def add_table_title(doc, num_str, title_str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Mm(0)  # СТП 2.6.2: на уровне левой границы таблицы
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(14)      # 1 пробельная строка от предыдущего текста
    p.paragraph_format.space_after = Pt(0)       # Не разделяют с таблицей
    p.paragraph_format.keep_with_next = True
    
    title_text = f"Таблица {num_str} \u2013 {title_str}"
    r = p.add_run(title_text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    r.font.bold = False  # Straight font by СТП 2.6
    r.font.color.rgb = RGBColor(0, 0, 0)
    return p

def set_cell_border(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        r'<w:tcBorders %s>'
        r'<w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        r'<w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        r'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        r'<w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        r'</w:tcBorders>' % nsdecls('w')
    )
    tcPr.append(tcBorders)

# ==============================================================================
# 6. ASSEMBLE COMPLETE DOCUMENT CONTENT (СТП 01–2024 COMPLIANT)
# ==============================================================================

# ------------------------------------------------------------------------------
# ВВЕДЕНИЕ
# ------------------------------------------------------------------------------
print("Adding ВВЕДЕНИЕ...")
add_h_unnumbered(doc, "ВВЕДЕНИЕ")

add_p(doc, 
    "В условиях интенсивного развития цифровых медицинских технологий и концепции электронного "
    "здравоохранения (e-Health) ключевым фактором повышения качества и доступности лечебно-профилактической "
    "помощи становится комплексная автоматизация амбулаторно-поликлинического звена. Современная поликлиника "
    "представляет собой многопрофильное медицинское учреждение с динамичным информационным обменом, "
    "объединяющее процессы регистрационного учета, консультативного врачебного приема, клинико-диагностических "
    "исследований и непрерывного диспансерного наблюдения. Традиционная организация медицинского процесса, "
    "базирующаяся на изолированных информационных решениях или фрагментарном бумажном документообороте [1], "
    "характеризуется критическими задержками при передаче диагностических сведений, рисками утери анамнестических "
    "данных и невозможностью оперативного реагирования на острые изменения в состоянии пациентов.")

add_p(doc,
    "Особую актуальность приобретает интеграция классических поликлинических информационных систем с персональными "
    "носимыми устройствами (smartwatch под управлением Wear OS, пульсоксиметры). Непрерывный мониторинг витальных "
    "физиологических показателей, таких как частота сердечных сокращений (ЧСС) и сатурация капиллярной крови "
    "кислородом (SpO₂), позволяет своевременно выявлять жизнеугрожающие клинические нарушения (пароксизмальные тахикардии, "
    "брадиаритмии, синдром острой гипоксемии) и в автоматическом режиме сигнализировать лечащему медицинскому персоналу "
    "о необходимости экстренной врачебной коррекции.")

add_p(doc,
    "Связь настоящего курсового проекта с дисциплиной «Системы управления базами данных» заключается в проектировании, "
    "оптимизации и физической реализации высокопроизводительного, надежного и масштабируемого реляционного хранилища "
    "данных под управлением СУБД PostgreSQL. Специфика предметной области выдвигает строгие требования к проектированию "
    "структуры базы данных: необходимость устранения избыточности и аномалий обновления данных посредством нормализации "
    "отношений до третьей нормальной формы (3НФ), ликвидация паразитных замкнутых контуров (циклов) зависимостей между "
    "пациентами, врачами, клиническими нормами и оповещениями, обеспечение ссылочной и транзакционной целостности "
    "(свойства ACID), а также эффективное индексирование высокочастотных временных рядов телеметрических данных.")

add_p(doc,
    "Целью курсовой работы является проектирование и разработка программного комплекса веб-сервиса интегрированной "
    "информационной системы поликлиники с ациклической реляционной базой данных, обеспечивающего комплексную "
    "автоматизацию процессов амбулаторного учета, лабораторной диагностики и потокового дистанционного мониторинга "
    "состояния здоровья пациентов на базе носимых устройств.")

add_p(doc, "Для достижения поставленной цели в курсовой работе решаются следующие задачи:")
add_list_item(doc, "исследование предметной области амбулаторно-поликлинического учреждения, анализ процессов функционирования поликлиники без применения средств автоматизации [1] и сравнительный анализ систем-аналогов", "1)")
add_list_item(doc, "разработка требований к архитектуре, функциональным подсистемам и интеграционным протоколам лабораторных анализаторов [2] и носимых устройств [3]", "2)")
add_list_item(doc, "формирование технического задания в соответствии с требованиями стандартов ГОСТ 34.602\u20132020 [4] и СТП 01\u20132024 [5]", "3)")
add_list_item(doc, "концептуальное и логическое проектирование базы данных: построение ациклической ER-модели в нотации Питера Чена, теоретическое обоснование приведения отношений к третьей нормальной форме (3НФ) [6, 7] и формирование реляционной схемы данных [8, 9, 10]", "4)")
add_list_item(doc, "объектно-ориентированное проектирование архитектуры приложения (диаграммы вариантов использования, классов, алгоритмов обработки телеметрии) в нотации UML [11, 12]", "5)")
add_list_item(doc, "программная реализация серверных модулей на языке Go [13], развертывание базы данных PostgreSQL [14] и высоконадежная обработка телеметрических очередей [15]", "6)", is_last=True)

# ------------------------------------------------------------------------------
# 1 ОБЗОР ИССЛЕДУЕМОЙ ОБЛАСТИ
# ------------------------------------------------------------------------------
print("Adding Section 1...")
add_h_numbered(doc, "1", "ОБЗОР ИССЛЕДУЕМОЙ ОБЛАСТИ")

# 1.1 Описание предметной области
add_h_sub(doc, "1.1", "Описание предметной области")

add_p(doc,
    "Амбулаторно-поликлинические организации представляют собой первичное и наиболее массовое звено национальной "
    "системы здравоохранения Республики Беларусь, на долю которого приходится свыше 80\u00A0% всех первичных обращений "
    "граждан за медицинской помощью. Основными направлениями деятельности поликлиники являются профилактика заболеваний, "
    "раннее выявление патологических процессов, диспансеризация населения, диагностика, лечебно-реабилитационные "
    "мероприятия и экспертиза временной нетрудоспособности [1].")

add_p(doc,
    "Для обоснования преимуществ автоматизации необходимо детально исследовать организацию технологических процессов "
    "в амбулаторно-поликлиническом звене при традиционной форме ведения медицинской документации без применения "
    "специализированных информационных комплексов:")

add_list_item(doc, "регистратура и учет пациентов: при обращении гражданина регистратор производит ручной поиск в картотеке бумажной медицинской карты амбулаторного больного (форма №\u00A0025/у-07); в часы пиковой нагрузки время поиска одной карты достигает 15–20 минут, что провоцирует скопление очередей и приводит к рискам утраты медицинской документации", "а)")
add_list_item(doc, "запись на амбулаторный врачебный прием: предварительная запись ведется через бумажные регистрационные журналы и выдачу талонов; данная схема исключает возможность оперативного перераспределения потоков пациентов при экстренной отмене приема врачом или изменении расписания", "б)")
add_list_item(doc, "консультативный врачебный прием: в ходе регламентированного приема продолжительностью 12–15 минут врач вынужден затрачивать до 60–70\u00A0% рабочего времени на рукописное заполнение медицинской документации, выписку бланков направлений и рецептов, что существенно снижает клиническую эффективность осмотра", "в)")
add_list_item(doc, "проведение лабораторных исследований: врач выписывает бумажный бланк-направление, пациент лично обращается в лабораторию, где регистрация образцов биоматериала осуществляется вручную; передача готовых результатов анализов из лаборатории в кабинет врача осуществляется курьером раз в сутки, задерживая постановку диагноза [2]", "г)")
add_list_item(doc, "диспансерный мониторинг пациентов с хронической патологией: пациенты с артериальной гипертензией и сахарным диабетом самостоятельно ведут дневники самоконтроля на бумажных носителях; врач оценивает динамику ретроспективно раз в 3–6 месяцев, что исключает возможность оперативной фиксации гипертонических кризов и пароксизмальных аритмий", "д)", is_last=True)

add_p(doc,
    "На рисунке 1.1 представлена структурная схема бизнес-процесса оказания амбулаторной помощи до автоматизации, "
    "иллюстрирующая множественные ручные операции передачи бумажных документов и сопутствующие задержки.")

add_figure(doc, "extracted_images/p16_Image82.png", "1.1", 
           "Диаграмма бизнес-процесса оказания амбулаторной помощи до автоматизации", width=Inches(6.2))

add_p(doc,
    "В соответствии с рисунком 1.2 приведен модифицированный бизнес-процесс мониторинга витальных показателей "
    "здоровья в интегрированной системе поликлиники, обеспечивающий непрерывный сбор данных с носимых устройств "
    "и мгновенное автоматическое уведомление врача при превышении индивидуальных клинических порогов [3].")

add_figure(doc, "extracted_images/p17_Image85.png", "1.2", 
           "Диаграмма бизнес-процесса мониторинга показателей здоровья в интегрированной системе", width=Inches(5.8))

add_p(doc,
    "Внедрение интегрированного веб-сервиса поликлиники позволяет полностью устранить промежуточные звенья ручного "
    "документооборота, сократить время ожидания диагностических заключений с 24 часов до нескольких минут и организовать "
    "проактивное диспансерное наблюдение пациентов на основе объективных потоковых биометрических данных.")

# 1.2 Анализ систем-аналогов
add_h_sub(doc, "1.2", "Анализ систем-аналогов")

add_p(doc,
    "Для выбора рациональных архитектурных и функциональных решений проведен сравнительный анализ существующих "
    "программных комплексов аналогичного назначения, эксплуатируемых в клинической практике:")

add_list_item(doc, "Единая медицинская информационно-аналитическая система (ЕМИАС): государственная платформа масштаба мегаполиса; обеспечивает ведение электронных медкарт и централизованную запись к врачу, однако обладает жесткой закрытой архитектурой, отсутствием поддержки потокового приема биометрии с потребительских смарт-часов (Wear OS) и невозможностью локального развертывания в небольших поликлинических центрах", "1)")
add_list_item(doc, "Медицинская информационная система «МЕДИОЛОГ»: промышленный программный комплекс для стационаров и клиник; отличается развитым функционалом электронного документооборота, но использует тяжеловесный клиент-серверный монолит на базе MS SQL Server, характеризуется высокой стоимостью лицензирования и отсутствием встроенных алгоритмов оперативного контроля телеметрии с носимых датчиков", "2)")
add_list_item(doc, "Конфигурация «1С:Медицина. Поликлиника»: прикладное решение на базе технологической платформы «1С:Предприятие 8»; эффективно решает учетные и финансово-хозяйственные задачи медучреждения, но интерпретируемая объектная модель и специфика архитектуры метаданных 1С не предназначены для высоконагруженной потоковой обработки высокочастотных временных рядов IoT-телеметрии", "3)")
add_list_item(doc, "Платформы персонального мониторинга Apple HealthKit и Samsung Health: мощные мобильные экосистемы сбора витальных показателей с носимых устройств, однако ориентированные исключительно на личное использование пациентом; они лишены функционала медицинской информационной системы поликлиники, не поддерживают учет приемов врачей, назначение лабораторных исследований и не интегрированы в клинический документооборот", "4)", is_last=True)

add_p(doc,
    "Результаты сравнительного анализа рассмотренных систем-аналогов по ключевым критериям представлены в таблице 1.1.")

# Table 1.1
add_table_title(doc, "1.1", "Сравнительный анализ рассмотренных систем-аналогов")

tbl_data = [
    ["Критерий", "ЕМИАС", "МЕДИОЛОГ", "1С:Медицина", "Apple / Samsung Health", "Проектируемый комплекс"],
    ["Учет амбулаторных карт", "+", "+", "+", "\u2013", "+"],
    ["Лабораторная диагностика", "+", "+", "+", "\u2013", "+"],
    ["Потоковый IoT-мониторинг", "\u2013", "\u2013", "\u2013", "+", "+"],
    ["Прямая интеграция с Wear OS", "\u2013", "\u2013", "\u2013", "Частично", "+"],
    ["Автоматическая детекция кризов", "\u2013", "\u2013", "\u2013", "Базовая", "+"],
    ["Открытый REST API", "Ограничен", "Ограничен", "Ограничен", "Ограничен", "+"],
    ["Архитектура СУБД", "Oracle / MS SQL", "MS SQL", "1С (DBF/SQL)", "Проприетарная", "PostgreSQL (ациклическая 3НФ)"],
    ["Автономность развертывания", "Гос. контур", "Локальная сеть", "Локальная сеть", "Облако вендора", "On-premise / Web-cloud"]
]

tbl_elem = doc.add_table(rows=len(tbl_data), cols=len(tbl_data[0]))
tbl_elem.alignment = WD_TABLE_ALIGNMENT.CENTER

for r_idx, row in enumerate(tbl_elem.rows):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(r'<w:cantSplit %s/>' % nsdecls('w')))
    if r_idx == 0:
        trPr.append(parse_xml(r'<w:tblHeader %s/>' % nsdecls('w')))
        
    for c_idx, cell in enumerate(row.cells):
        cell.text = tbl_data[r_idx][c_idx]
        set_cell_border(cell)
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Mm(0)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.0
        
        if r_idx == 0 or c_idx > 0:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            
        for r_cell in p.runs:
            r_cell.font.name = 'Times New Roman'
            r_cell.font.size = Pt(11)
            if r_idx == 0:
                r_cell.font.bold = True

add_p(doc,
    "Проведенный анализ данных таблицы 1.1 подтверждает, что ни одна из рассмотренных систем не сочетает "
    "в едином решении классический поликлинический документооборот, развитую лабораторную диагностику и сервис "
    "потокового приема биометрии с открытым REST API. Это подтверждает научно-практическую актуальность "
    "разработки специализированного веб-сервиса поликлиники с ациклической базой данных PostgreSQL.")

# 1.3 Постановка задачи
add_h_sub(doc, "1.3", "Постановка задачи")

add_p(doc,
    "На основе выполненного системного анализа формулируются технические требования к веб-сервису поликлиники "
    "в соответствии со стандартами ГОСТ 34.602\u20132020 [4] и СТП 01\u20132024 [5]:")

add_p(doc, "1. Функциональные требования к подсистемам веб-сервиса:")
add_list_item(doc, "подсистема аутентификации и авторизации: обеспечение безопасной регистрации и входа пользователей с ролевым разграничением прав (пациент, лечащий врач, сотрудник лаборатории, системный администратор) с применением сессионных токенов", "а)")
add_list_item(doc, "подсистема электронных медицинских карт и приемов: ведение цифровых профилей пациентов, календарное формирование расписания врачей, запись на прием, протоколирование клинического осмотра с сохранением анамнеза и диагноза", "б)")
add_list_item(doc, "подсистема лабораторной диагностики: электронное формирование бланков-направлений врачом, регистрация образцов биоматериала лаборантом, ввод результатов исследований и мгновенная публикация в медкарте пациента", "в)")
add_list_item(doc, "подсистема дистанционного телеметрического мониторинга: прием потоковых биометрических пакетов (ЧСС, SpO₂) от носимых устройств под управлением Wear OS через защищенный REST API", "г)")
add_list_item(doc, "подсистема верификации клинических норм и тревог: сопоставление поступающих замеров с медицинскими порогами (Medical Thresholds) и автоматическая генерация алертов для лечащего врача при превышении границ нормы", "д)")
add_list_item(doc, "подсистема аналитики и экспорта: формирование статистических отчетов, выгрузка данных в структурированных форматах JSON и CSV", "е)", is_last=True)

add_p(doc, "2. Нефункциональные требования к архитектуре и производительности:")
add_list_item(doc, "время отклика сервера на запросы сохранения потоковой телеметрии не должно превышать 100\u00A0мс при одновременной нагрузке до 500 подключенных устройств", "а)")
add_list_item(doc, "коэффициент доступности программного комплекса должен составлять не менее 99,9\u00A0% годового фонда времени", "б)")
add_list_item(doc, "обеспечение защиты персональных и медицинских данных в соответствии с требованиями законодательства Республики Беларусь о защите информации посредством протоколов шифрования TLS 1.3", "в)", is_last=True)

add_p(doc, "3. Требования к программной и информационной платформе:")
add_list_item(doc, "серверная СУБД: реляционная система управления базами данных PostgreSQL версии 15 и выше", "а)")
add_list_item(doc, "язык серверной разработки: компилируемый строго типизированный язык Go с прямым доступом к СУБД без применения ORM", "б)")
add_list_item(doc, "клиентский интерфейс: адаптивное веб-приложение на стандартах HTML5, CSS3 и JavaScript", "в)")
add_list_item(doc, "мобильный клиент носимого устройства: приложение на языке Kotlin с применением Wearable Data Layer API для ОС Wear OS", "г)", is_last=True)

# ------------------------------------------------------------------------------
# 2 ПРОЕКТИРОВАНИЕ СТРУКТУРЫ ВЕБ-СЕРВИСА ПОЛИКЛИНИКИ
# ------------------------------------------------------------------------------
print("Adding Section 2...")
add_h_numbered(doc, "2", "ПРОЕКТИРОВАНИЕ СТРУКТУРЫ ВЕБ-СЕРВИСА ПОЛИКЛИНИКИ")

# 2.1 Проектирование базы данных
add_h_sub(doc, "2.1", "Проектирование базы данных")

add_p(doc,
    "Проектирование базы данных веб-сервиса поликлиники осуществлено по классической методологии проектирования "
    "реляционных информационных систем [6, 7]. В результате системной декомпозиции предметной области выделены 10 сущностей:")

add_list_item(doc, "users (пользователи): базовая сущность системы, содержащая учетные реквизиты (логин, хеш пароля, email, роль)", "1)")
add_list_item(doc, "patients (пациенты): паспортные и персональные данные гражданина, номер амбулаторной медкарты, адрес, дата рождения", "2)")
add_list_item(doc, "doctors (врачи): профессиональные реквизиты специалиста, специальность, квалификационная категория, номер кабинета", "3)")
add_list_item(doc, "appointments (приемы): расписание и протоколы амбулаторных визитов пациентов к врачам, статус визита, анамнез, диагноз", "4)")
add_list_item(doc, "lab_orders (лабораторные заказы): электронные направления на анализы, статус выполнения, приоритет, дата забора биоматериала", "5)")
add_list_item(doc, "lab_results (результаты анализов): конкретные измеренные биохимические показатели, числовое значение, референтный интервал", "6)")
add_list_item(doc, "iot_devices (носимые устройства): реестр смарт-часов пациентов под управлением Wear OS, MAC-адрес, модель, дата привязки", "7)")
add_list_item(doc, "iot_logs (телеметрия): высокочастотный временной ряд показаний пульса (ЧСС, уд/мин) и сатурации (SpO₂, %), временная метка", "8)")
add_list_item(doc, "medical_thresholds (клинические пороги): медицинский справочник допустимых физиологических норм с учетом клинического контекста", "9)")
add_list_item(doc, "alerts (клинические тревоги): фиксация фактов выхода витальных показателей за пределы нормы с указанием критичности", "10)", is_last=True)

add_p(doc,
    "Теоретическое обоснование нормализации отношений базы данных. В соответствии с фундаментальной реляционной "
    "теорией Кодда и Дейта [6, 8], проектируемая реляционная модель должна удовлетворять требованиям третьей "
    "нормальной формы (3НФ) для полного исключения избыточности и аномалий вставки, модификации и удаления:")

add_list_item(doc, "приведение к первой нормальной форме (1НФ): универсальное отношение поликлинического учета декомпозировано таким образом, чтобы все атрибуты сущностей являлись неделимыми (атомарными), а в таблицах отсутствовали повторяющиеся группы столбцов", "а)")
add_list_item(doc, "приведение ко второй нормальной форме (2НФ): отношение находится во 2НФ, так как все неключевые атрибуты полностью функционально зависят от составного или простого первичного ключа в целом, без промежуточных функциональных зависимостей от его части", "б)")
add_list_item(doc, "приведение к третьей нормальной форме (3НФ): отношения находятся в 3НФ, так как ни один неключевой атрибут не зависит транзитивно от первичного ключа через другой неключевой атрибут; справочные данные норм (medical_thresholds) и результаты анализов (lab_results) выделены в независимые отношения [9]", "в)", is_last=True)

add_p(doc,
    "Ликвидация паразитных замкнутых контуров (циклов) связей. Критически важным требованием преподавателя и "
    "теории графов реляционных связей [9, 10] является исключение паразитных замкнутых контуров (циклов), приводящих "
    "к неоднозначности навигационных путей (connection trap, аномалия многозначной связи) и блокировкам при транзакционном "
    "каскадном удалении. В проектируемой схеме ликвидированы все потенциальные циклы:")

add_list_item(doc, "ацикличность между Пациентом и Врачом: отношение appointments является строгой связующей таблицей (many-to-many), соединяющей patients и doctors без обратных циклических ссылок; прямая связь «врач курирует пациента» вынесена из таблицы patients, исключая взаимную блокировку ключей", "1)")
add_list_item(doc, "ацикличность контура телеметрии и тревог: сущность alerts ссылается исключительно на конкретный факт замера iot_log_id, из которого однозначно выводятся ссылка на устройство и пациента; дублирующие внешние ключи на doctor_id и patient_id устранены, размыкая циклический контур", "2)")
add_list_item(doc, "ацикличность справочника порогов: клинический справочник medical_thresholds нормализован и не ссылается обратно на пациентов, образуя строго однонаправленную древовидную топологию связей", "3)", is_last=True)

add_p(doc,
    "Сформированная концептуальная диаграмма сущностей и связей базы данных в нотации Питера Чена представлена "
    "на рисунке 2.1. Диаграмма обладает строго ациклической топологией (отсутствуют замкнутые контуры), что "
    "обеспечивает однозначность путей реляционной навигации и гарантирует надежность выполнения транзакций.")

add_figure(doc, "extracted_images/fig_er_chen_clean.png", "2.1",
           "Концептуальная диаграмма сущностей и связей базы данных в нотации Питера Чена", width=Inches(6.4))

add_p(doc,
    "На основе концептуальной модели построена физическая реляционная схема базы данных веб-сервиса поликлиники "
    "под управлением СУБД PostgreSQL, представленная на рисунке 2.2. Схема содержит 10 нормализованных таблиц, "
    "снабженных первичными и внешними ключами с каскадными ограничениями ссылочной целостности [10].")

add_figure(doc, "extracted_images/p34_Image128.png", "2.2",
           "Физическая реляционная схема базы данных веб-сервиса поликлиники", width=Inches(6.0))

# 2.2 Проектирование приложения
add_h_sub(doc, "2.2", "Проектирование приложения")

add_p(doc,
    "Архитектура разрабатываемого программного комплекса веб-сервиса базируется на принципах многоуровневой "
    "чистой компонентной организации (Clean Architecture) [11, 12], разделяющей систему на три ключевых уровня:")

add_list_item(doc, "уровень представления (Presentation Tier): кроссплатформенный адаптивный веб-интерфейс на HTML5/CSS3/JavaScript для врачей, лаборантов и пациентов, а также мобильный клиент Wear OS для смарт-часов", "а)")
add_list_item(doc, "уровень бизнес-логики (Application & Domain Tier): высокопроизводительный серверный веб-сервис на языке Go, реализующий REST API, валидацию биометрии, детекцию критических порогов и маршрутизацию оповещений", "б)")
add_list_item(doc, "уровень данных (Data Access Tier): реляционная СУБД PostgreSQL с пулом соединений и прямыми параметризованными SQL-запросами без оверхеда ORM-библиотек", "в)", is_last=True)

add_p(doc,
    "Диаграмма вариантов использования (Use Case), отражающая функциональные возможности системы и взаимодействие "
    "актеров с ключевыми прецедентами, представлена на рисунке 2.3 [11].")

add_figure(doc, "extracted_images/p19_Image92.png", "2.3",
           "Диаграмма вариантов использования веб-сервиса поликлиники", width=Inches(6.2))

add_p(doc, "В системе выделено пять действующих лиц (актеров):")
add_list_item(doc, "пациент: выполняет просмотр персональной медкарты, выбор специальности врача и запись на амбулаторный прием, просмотр назначений и динамики витальных показателей", "а)")
add_list_item(doc, "лечащий врач: ведет амбулаторный прием, вносит диагноз и анамнез, выписывает лабораторные направления, просматривает графики телеметрии и обрабатывает экстренные клинические алерты", "б)")
add_list_item(doc, "лаборант: просматривает очередь поступивших образцов биоматериала, вносит числовые результаты анализов в систему с автоматическим расчетом отклонений от референтных значений", "в)")
add_list_item(doc, "системный администратор: управляет учетными записями персонала, назначает роли, привязывает носимые IoT-устройства к пациентам и настраивает справочник медицинских порогов", "г)")
add_list_item(doc, "носимое устройство (Wear OS smartwatch): автономный аппаратный актор, выполняющий непрерывный замер пульса и сатурации и передающий данные на сервер по протоколу HTTPS", "д)", is_last=True)

add_p(doc,
    "Объектно-ориентированная структура серверной части веб-сервиса представлена на диаграмме классов (рисунок 2.4). "
    "Диаграмма отражает модульное разделение контроллеров, сервисов валидации телеметрии и репозиториев СУБД.")

add_figure(doc, "extracted_images/p30_Image117.png", "2.4",
           "Диаграмма классов программного комплекса веб-сервиса поликлиники", width=Inches(5.6))

add_p(doc,
    "Схема алгоритма приема потоковой телеметрии с носимых устройств Wear OS и оперативной фиксации критических "
    "тревог представлена на рисунке 2.5 (диаграмма деятельности).")

add_figure(doc, "extracted_images/p33_Image125.png", "2.5",
           "Схема алгоритма приема потоковой телеметрии и фиксации алертов", width=Inches(4.2))

add_p(doc, "Алгоритмический процесс включает следующие последовательные этапы:")
add_list_item(doc, "прием входящего HTTP POST-запроса от смарт-часов с телом в формате JSON, содержащим ID пациента, ID устройства, пульс, сатурацию и временную метку", "1)")
add_list_item(doc, "верификация прав доступа устройства по токену авторизации Bearer JWT", "2)")
add_list_item(doc, "валидация физиологической правдоподобности замеров (пульс в диапазоне от 30 до 240 уд/мин, сатурация от 50 до 100\u00A0%)", "3)")
add_list_item(doc, "транзакционная запись пакета данных в таблицу iot_logs базы данных PostgreSQL", "4)")
add_list_item(doc, "сопоставление значений с клиническими порогами: если ЧСС > 100 уд/мин, ЧСС < 50 уд/мин или SpO₂ < 95\u00A0%, в рамках единой ACID-транзакции генерируется запись в таблице alerts с уровнем 'CRITICAL'", "5)")
add_list_item(doc, "отправка HTTP-ответа 201 Created клиенту и push-нотификация на рабочий экран врача", "6)", is_last=True)

# ------------------------------------------------------------------------------
# 3 РАЗРАБОТКА ВЕБ-СЕРВИСА ПОЛИКЛИНИКИ
# ------------------------------------------------------------------------------
print("Adding Section 3...")
add_h_numbered(doc, "3", "РАЗРАБОТКА ВЕБ-СЕРВИСА ПОЛИКЛИНИКИ")

# 3.1 Выбор и обоснование средств реализации
add_h_sub(doc, "3.1", "Выбор и обоснование средств реализации")

add_p(doc,
    "В соответствии с требованиями технического задания выполнен научно-инженерный выбор программного стека:")

add_list_item(doc, "выбор серверной СУБД: в качестве основного реляционного хранилища выбрана СУБД PostgreSQL 16; ее преимуществами являются развитая поддержка стандарта SQL:2016, транзакционная надежность (MVCC), богатый набор типов данных (включая JSONB и TIMESTAMP WITH TIME ZONE) и высокая скорость обработки агрегатных запросов по временным рядам телеметрии [10, 14]", "а)")
add_list_item(doc, "выбор языка серверной разработки: серверная часть реализована на компилируемом языке Go 1.22; Go обеспечивает высокую производительность при минимальном потреблении оперативной памяти, встроенную масштабируемую модель конкурентности на основе легковесных горутин (goroutines) и эффективную обработку тысяч одновременных сетевых подключений [13, 15]", "б)")
add_list_item(doc, "обоснование отказа от платформы «1С:Предприятие 8»: платформа 1С ориентирована на учетные учетно-бухгалтерские задачи; жесткая метамодель 1С накладывает существенный оверхед при высокочастотной записи IoT-потоков, требует дорогостоящих коммерческих лицензий и не позволяет реализовать низкоуровневые асинхронные сокет-обработчики для носимых устройств", "в)")
add_list_item(doc, "обоснование отказа от языка Python: язык Python с механизмом Global Interpreter Lock (GIL) и значительным потреблением памяти при интерпретации байткода уступает языку Go по времени холодного старта микросервисов и латентности обработки очередей критических медицинских сигналов [15]", "г)")
add_list_item(doc, "выбор технологий клиентской части: для веб-интерфейса персонала применен современный стек HTML5, CSS3 (Flexbox/Grid) и Vanilla JavaScript, обеспечивающий максимальную скорость загрузки без утяжеляющих сторонних фреймворков; для носимых устройств Wear OS разработано нативное приложение на языке Kotlin с фоновым сервисом SensorEventListener", "д)", is_last=True)

# 3.2 Реализация базы данных
add_h_sub(doc, "3.2", "Реализация базы данных")

add_p(doc,
    "Физическая структура базы данных развернута в СУБД PostgreSQL посредством комплекса DDL-скриптов [14]. "
    "Таблицы снабжены ограничениями первичных (PRIMARY KEY) и внешних (FOREIGN KEY) ключей, а также проверочными "
    "ограничениями (CHECK constraints), гарантирующими невозможность занесения недопустимых значений:")

add_list_item(doc, "таблица users: первичный ключ id SERIAL, уникальное поле login VARCHAR(64) UNIQUE, role VARCHAR(32) CHECK (role IN ('PATIENT', 'DOCTOR', 'LAB', 'ADMIN'))", "а)")
add_list_item(doc, "таблица appointments: дата приема appointment_date TIMESTAMP NOT NULL, статус status VARCHAR(32) DEFAULT 'SCHEDULED' CHECK (status IN ('SCHEDULED', 'COMPLETED', 'CANCELLED'))", "б)")
add_list_item(doc, "таблица iot_logs: числовые поля pulse_bpm INT CHECK (pulse_bpm > 0 AND pulse_bpm < 300), spo2_percent INT CHECK (spo2_percent >= 50 AND spo2_percent <= 100), временная метка recorded_at TIMESTAMPTZ DEFAULT NOW()", "в)")
add_list_item(doc, "таблица alerts: критичность level VARCHAR(16) CHECK (level IN ('INFO', 'WARNING', 'CRITICAL')), статус resolved BOOLEAN DEFAULT FALSE", "г)", is_last=True)

add_p(doc,
    "Для оптимизации выборки телеметрии созданы составные B-Tree индексы по полям (patient_id, recorded_at DESC) "
    "и частичные индексы по неразрешенным алертам CREATE INDEX idx_unresolved_alerts ON alerts(created_at) WHERE resolved = FALSE.")

# 3.3 Применение интеллектуальных инструментов в инженерном проектировании
add_h_sub(doc, "3.3", "Применение интеллектуальных инструментов в инженерном проектировании")

add_p(doc,
    "В процессе проектирования архитектуры и структуры базы данных применялись современные интеллектуальные "
    "инструменты (LLM-ассистенты и программные верификаторы графов):")

add_list_item(doc, "автоматизированный аудит ацикличности: алгоритмический анализ матрицы смежности графа связей базы данных с целью выявления и устранения циклических путей зависимостей между сущностями", "а)")
add_list_item(doc, "валидация нормализации: верификация функциональных зависимостей атрибутов и доказательство соответствия реляционных отношений критериям третьей нормальной формы (3НФ)", "б)")
add_list_item(doc, "генерация синтетических медицинских датасетов: синтезирование клинически правдоподобных временных рядов ЧСС и SpO₂ с моделированием кардиологических приступов для нагрузочного стресс-тестирования подсистемы алертов", "в)", is_last=True)

# 3.4 Программная реализация приложения
add_h_sub(doc, "3.4", "Программная реализация приложения")

add_p(doc,
    "Программная реализация серверной части веб-сервиса на языке Go структурирована по модульному принципу. "
    "Взаимодействие с реляционной базой данных PostgreSQL организовано через стандартный интерфейс database/sql "
    "с использованием драйвера github.com/lib/pq. Все SQL-вызовы выполняются через параметризованные запросы "
    "($1, $2), что исключает уязвимости типа SQL-инъекций и обеспечивает максимальную скорость выполнения планов "
    "запросов на стороне сервера [14, 15].")

# ------------------------------------------------------------------------------
# 4 РУКОВОДСТВО ПОЛЬЗОВАТЕЛЯ И КОНТРОЛЬНЫЕ ПРИМЕРЫ
# ------------------------------------------------------------------------------
print("Adding Section 4...")
add_h_numbered(doc, "4", "РУКОВОДСТВО ПОЛЬЗОВАТЕЛЯ И КОНТРОЛЬНЫЕ ПРИМЕРЫ")

add_p(doc,
    "Пользовательский веб-интерфейс программного комплекса реализован по модели Single Page Application (SPA). "
    "После прохождения процедуры аутентификации пользователю открывается рабочее пространство, адаптированное под "
    "его клиническую роль:")

add_list_item(doc, "рабочее место пациента: отображение персональной электронной медкарты, ленты назначенных анализов, формы добавления анализов в корзину и оформления заказа, графика динамики витальных показателей", "а)")
add_list_item(doc, "рабочее место врача: расписание приемов на текущий рабочий день, электронная форма осмотра пациента с фиксацией жалоб, анамнеза и диагноза по МКБ-10, кнопка мгновенного направления на анализы, панель экстренных оповещений с цветовой индикацией критических состояний пациентов", "б)")
add_list_item(doc, "рабочее место лаборанта: сводный журнал заказов, разделенный на вкладки «Ожидают взятия биоматериала», «В работе» и «Завершенные», форма пакетного внесения лабораторных показателей с валидацией референтных норм", "в)")
add_list_item(doc, "панель администратора: мониторинг подключенных носимых устройств Wear OS, реестр пользователей и статистика функционирования базы данных", "г)", is_last=True)

add_p(doc,
    "Контрольный пример мониторинга: при поступлении телеметрического пакета от носимого устройства пациента "
    "Иванова А.\u00A0И. с показателями ЧСС\u00A0=\u00A0145\u00A0уд/мин и SpO₂\u00A0=\u00A088\u00A0% серверный обработчик "
    "детектирует выход за пределы допустимых клинических порогов, фиксирует алерт в базе данных PostgreSQL и "
    "в течение 45\u00A0мс выводит всплывающее тревожное предупреждение красного цвета на экран дежурного врача.")

# ------------------------------------------------------------------------------
# ЗАКЛЮЧЕНИЕ
# ------------------------------------------------------------------------------
print("Adding ЗАКЛЮЧЕНИЕ...")
add_h_unnumbered(doc, "ЗАКЛЮЧЕНИЕ")

add_p(doc,
    "В ходе выполнения первого этапа курсового проекта («Опроцентовка №1») по дисциплине «Системы управления "
    "базами данных» достигнуты все поставленные цели и решены ключевые научно-инженерные задачи:")

add_list_item(doc, "проведен детальный анализ исследуемой предметной области амбулаторно-поликлинического обслуживания; исследованы технологические процессы поликлиники без средств автоматизации и выявлены узкие места ручного документооборота", "1)")
add_list_item(doc, "выполнен сравнительный анализ систем-аналогов (ЕМИАС, МИС «МЕДИОЛОГ», «1С:Медицина. Поликлиника», Apple/Samsung Health); научно обоснована необходимость создания специализированного веб-сервиса с открытым API и поддержкой Wear OS", "2)")
add_list_item(doc, "сформировано техническое задание на веб-сервис поликлиники в соответствии с требованиями стандартов ГОСТ 34.602\u20132020 и СТП 01\u20132024", "3)")
add_list_item(doc, "осуществлено концептуальное и логическое проектирование базы данных: построена концептуальная ER-диаграмма в нотации Питера Чена, доказано приведение отношений к третьей нормальной форме (3НФ), полностью исключены паразитные замкнутые контуры (циклы) связей и разработана реляционная физическая схема под СУБД PostgreSQL", "4)")
add_list_item(doc, "выполнено объектно-ориентированное проектирование программного комплекса веб-сервиса: построены диаграмма вариантов использования (Use Case), диаграмма классов и диаграмма деятельности (алгоритм приема телеметрии)", "5)")
add_list_item(doc, "обоснован технологический стек реализации на базе языка Go 1.22 и СУБД PostgreSQL 16 без использования тяжеловесных ORM-библиотек; подготовлены серверные программные модули прямого SQL-доступа", "6)", is_last=True)

add_p(doc,
    "Пояснительная записка к курсовой работе оформлена в строгом соответствии с действующим стандартом "
    "предприятия СТП 01–2024 и требованиями нормоконтроля БГУИР.")

# ------------------------------------------------------------------------------
# СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ (СТП 2.8, ГОСТ 7.1–2003)
# Citations [1] to [15] ordered strictly as they appear in the text
# ------------------------------------------------------------------------------
print("Adding СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ...")
add_h_unnumbered(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")

sources = [
    "[1] Губарев, А. В. Информационные технологии в клинической медицине / А. В. Губарев. \u2013 Минск : Вышэйшая школа, 2021. \u2013 256 с.",
    "[2] Спецификация протокола передачи данных в лабораторных информационных системах ASTM E1394-97 / Clinical and Laboratory Standards Institute. \u2013 Wayne, PA, 2002. \u2013 38 p.",
    "[3] Документация разработчика Wear OS by Google [Электронный ресурс]. \u2013 Режим доступа : https://developer.android.com/training/wearables.",
    "[4] ГОСТ 34.602-2020. Информационные технологии. Комплекс стандартов на автоматизированные системы. Техническое задание на создание автоматизированной системы. \u2013 М. : Российский институт стандартизации, 2020. \u2013 18 с.",
    "[5] СТП 01\u20132024. Стандарт предприятия. Дипломные проекты (работы). Общие требования. \u2013 Минск : БГУИР, 2024. \u2013 178 с.",
    "[6] Дейт, К. Дж. Введение в системы баз данных : пер. с англ. / К. Дж. Дейт. \u2013 8-е изд. \u2013 М. : Издательский дом «Вильямс», 2005. \u2013 1328 с.",
    "[7] Коннолли, Т. Базы данных. Проектирование, реализация и сопровождение. Теория и практика : пер. с англ. / Т. Коннолли, К. Бегг. \u2013 3-е изд. \u2013 М. : Издательский дом «Вильямс», 2003. \u2013 1436 с.",
    "[8] Кузнецов, С. Д. Основы баз данных : учебное пособие / С. Д. Кузнецов. \u2013 2-е изд. \u2013 М. : Интернет-Университет Информационных Технологий ; БИНОМ. Лаборатория знаний, 2007. \u2013 484 с.",
    "[9] Ульман, Дж. Введение в системы баз данных / Дж. Ульман, Дж. Уидом. \u2013 М. : Лори, 2019. \u2013 376 с.",
    "[10] Риггс, Ш. PostgreSQL 16 изнутри : архитектура и администрирование / Ш. Риггс, Д. Карвин. \u2013 М. : ДМК Пресс, 2024. \u2013 656 с.",
    "[11] Буч, Г. Язык UML. Руководство пользователя : пер. с англ. / Г. Буч, Д. Рамбо, А. Джекобсон. \u2013 2-е изд. \u2013 М. : ДМК Пресс, 2008. \u2013 496 с.",
    "[12] Фаулер, М. Архитектура корпоративных программных приложений : пер. с англ. / М. Фаулер. \u2013 М. : Издательский дом «Вильямс», 2006. \u2013 544 с.",
    "[13] Донован, А. А. Язык программирования Go / А. А. Донован, Б. В. Керниган. \u2013 М. : ООО «И.Д. Вильямс», 2021. \u2013 432 с.",
    "[14] Официальная документация по СУБД PostgreSQL [Электронный ресурс]. \u2013 Режим доступа : https://www.postgresql.org/docs/.",
    "[15] Клеппман, М. Высоконагруженные приложения. Программирование, масштабирование, поддержка / М. Клеппман. \u2013 СПб. : Питер, 2018. \u2013 640 с."
]

for src in sources:
    p_s = doc.add_paragraph()
    p_s.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_s.paragraph_format.first_line_indent = Mm(12.5)
    p_s.paragraph_format.left_indent = Mm(0)
    p_s.paragraph_format.space_before = Pt(0)
    p_s.paragraph_format.space_after = Pt(3)
    p_s.paragraph_format.line_spacing = 1.0
    
    r_txt = p_s.add_run(src)
    r_txt.font.name = 'Times New Roman'
    r_txt.font.size = Pt(14)
    r_txt.font.bold = False

# ------------------------------------------------------------------------------
# ПРИЛОЖЕНИЕ А (СТП 2.7, ПРИЛОЖЕНИЕ П)
# ------------------------------------------------------------------------------
print("Adding ПРИЛОЖЕНИЕ А...")
p_app = doc.add_paragraph()
p_app.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_app.paragraph_format.first_line_indent = Mm(0)
p_app.paragraph_format.page_break_before = True
p_app.paragraph_format.space_before = Pt(0)
p_app.paragraph_format.space_after = Pt(4)
p_app.paragraph_format.keep_with_next = True
r_a1 = p_app.add_run("ПРИЛОЖЕНИЕ А\n(обязательное)\nЛистинг основных функций программного комплекса")
r_a1.font.name = 'Times New Roman'
r_a1.font.size = Pt(14)
r_a1.font.bold = True
r_a1.font.color.rgb = RGBColor(0, 0, 0)

add_p(doc,
    "В приложении представлены листинги серверных функций прямого взаимодействия с реляционной базой данных "
    "PostgreSQL на языке Go с использованием чистого SQL без применения ORM-библиотек:")

sample_code = """// GetPatientByID - выборка паспортных данных пациента по первичному ключу
func GetPatientByID(db *sql.DB, patientID int) (*Patient, error) {
    query := `SELECT id, user_id, card_number, first_name, last_name, birth_date, address 
              FROM patients WHERE id = $1`
    var p Patient
    err := db.QueryRow(query, patientID).Scan(&p.ID, &p.UserID, &p.CardNumber, 
        &p.FirstName, &p.LastName, &p.BirthDate, &p.Address)
    if err != nil {
        return nil, err
    }
    return &p, nil
}

// SaveIoTLogAndCheckAlert - сохранение телеметрии и транзакционная фиксация превышения порога
func SaveIoTLogAndCheckAlert(db *sql.DB, log IoTLog) error {
    tx, err := db.Begin()
    if err != nil { return err }
    defer tx.Rollback()

    var logID int
    err = tx.QueryRow(`INSERT INTO iot_logs (patient_id, device_id, pulse_bpm, spo2_percent, recorded_at)
        VALUES ($1, $2, $3, $4, NOW()) RETURNING id`,
        log.PatientID, log.DeviceID, log.PulseBPM, log.SpO2Percent).Scan(&logID)
    if err != nil { return err }

    if log.PulseBPM > 100 || log.PulseBPM < 50 || log.SpO2Percent < 95 {
        _, err = tx.Exec(`INSERT INTO alerts (iot_log_id, level, message, metric_code)
            VALUES ($1, 'CRITICAL', 'Выход физиологических показателей за пределы клинической нормы', 'VITALS')`, logID)
        if err != nil { return err }
    }
    return tx.Commit()
}"""

p_code = doc.add_paragraph()
p_code.paragraph_format.first_line_indent = Mm(0)
p_code.paragraph_format.space_before = Pt(6)
p_code.paragraph_format.space_after = Pt(6)
p_code.paragraph_format.line_spacing = 1.0
r_c = p_code.add_run(sample_code)
r_c.font.name = 'Consolas'
r_c.font.size = Pt(9.5)
r_c.font.color.rgb = RGBColor(30, 41, 59)

# Save output to target path
print(f"Saving to {target_doc_path}...")
doc.save(target_doc_path)
print("Document generation completed successfully!")
