import os
import re
import shutil
import zipfile
import docx
from docx.shared import Inches, Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

base_doc_path = '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_backup.docx'
target_doc_path = '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная.docx'
ready_doc_path = '01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx'
root_doc_path = 'Записка Рогаль СУБД.docx'
poyas_doc_path = '01_Пояснительная_записка/Записка Рогаль СУБД.docx'

print(f"Loading base document from {base_doc_path}...")
doc = docx.Document(base_doc_path)
body = doc._body._element

# Ensure footer relationships are preserved dynamically
for rel_id, rel in list(doc.part.rels.items()):
    if 'footer2.xml' in rel.target_ref:
        footer2_rid = rel_id
        break
else:
    footer2_rid = 'rId17'

print(f"Using dynamic footer relationship ID: {footer2_rid}")

# ==================== REMOVE OUTDATED PAGE 2 (NON-ACTUAL ASSIGNMENT) ====================
# The base document contains two assignment tables:
# 1) An outdated 1-page assignment table at Page 2 (followed by a page break)
# 2) The actual 2-page detailed calendar assignment table at Pages 3-4 (with schedule dates 01.09/01.12)
# User request: remove the non-actual assignment on page 2 so the actual assignment begins right after title page.
redundant_tbl = None
redundant_p_break = None

for i, child in enumerate(body):
    tag = child.tag.split('}')[-1]
    if tag == 'sdt':
        break
    if tag == 'tbl':
        txt = ''.join(child.itertext())
        if len(txt) > 2000 and '01.09.2026' not in txt:
            redundant_tbl = child
            if i + 1 < len(body):
                next_elem = body[i + 1]
                if next_elem.tag.endswith('p') and next_elem.findall('.//' + qn('w:br')):
                    redundant_p_break = next_elem
            break

if redundant_tbl is not None:
    print(f"Removing outdated assignment table (len={len(''.join(redundant_tbl.itertext()))})...")
    body.remove(redundant_tbl)
    if redundant_p_break is not None:
        print("Removing following page break paragraph...")
        body.remove(redundant_p_break)

# Find Chapter 3 heading element in body
p_ch3_elem = None
for child in body:
    if child.tag.endswith('p'):
        text = ''.join(child.itertext()).strip()
        if '3 РАЗРАБОТКА' in text:
            p_ch3_elem = child
            break

if p_ch3_elem is None:
    raise ValueError("Could not find Chapter 3 heading in document body!")

# Elements to remove between TOC (sdt) and Chapter 3
remove_elements = []
found_sdt = False
for child in body:
    tag = child.tag.split('}')[-1]
    if tag == 'sdt':
        found_sdt = True
        continue
    if found_sdt:
        if child == p_ch3_elem:
            break
        remove_elements.append(child)

print(f"Removing {len(remove_elements)} intermediate elements from Intro, Ch1, Ch2...")
for c in remove_elements:
    body.remove(c)

print(f"Remaining elements before insertion: {len(list(body))}")

# Bookmark management
bookmark_id_counter = 1000

def add_bookmark(p, bookmark_name):
    global bookmark_id_counter
    bookmark_id_counter += 1
    start = parse_xml(f'<w:bookmarkStart {nsdecls("w")} w:id="{bookmark_id_counter}" w:name="{bookmark_name}"/>')
    end = parse_xml(f'<w:bookmarkEnd {nsdecls("w")} w:id="{bookmark_id_counter}"/>')
    p._p.insert(0, start)
    p._p.append(end)

def set_outline_level(p, level):
    pPr = p._p.get_or_add_pPr()
    existing = pPr.findall(f'.//{{{nsdecls("w")}}}outlineLvl')
    for ex in existing:
        pPr.remove(ex)
    pPr.append(parse_xml(f'<w:outlineLvl {nsdecls("w")} w:val="{level}"/>'))

def format_runs(p, text, is_bold=False):
    clean_text = re.sub(r'\[\d+\]', '', text)
    clean_text = clean_text.replace('—', '–')
    tokens = re.split(r'([A-Za-z][A-Za-z0-9\-_]*)', clean_text)
    for t in tokens:
        if not t:
            continue
        is_latin = bool(re.match(r'^[A-Za-z][A-Za-z0-9\-_]*$', t))
        r = p.add_run(t)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(14)
        r.font.color.rgb = RGBColor(0, 0, 0)
        r.font.bold = is_bold
        if is_latin:
            r.font.italic = True

def insert_blank_line():
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Mm(0)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(14)
    p_ch3_elem.addprevious(p._p)
    return p

def insert_p(text, bold_prefix=""):
    p = doc.add_paragraph()
    p.style = 'Normal'
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    
    if bold_prefix:
        format_runs(p, bold_prefix, is_bold=True)
    format_runs(p, text, is_bold=False)
    
    p_ch3_elem.addprevious(p._p)
    return p

# STRICT СТП 01-2024 HEADING FORMATTING:
# 1. Unnumbered: Center-aligned, NO first line indent (0 mm), UPPERCASE, bold, outlineLvl=0, 1 blank line after
def insert_h_unnumbered(title, bookmark_name=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Mm(0)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    
    set_outline_level(p, 0)
    format_runs(p, title, is_bold=True)
    if bookmark_name:
        add_bookmark(p, bookmark_name)
        
    p_ch3_elem.addprevious(p._p)
    insert_blank_line()
    return p

# 2. Numbered Section (Раздел 1, 2...): Left-aligned, FIRST LINE INDENT 12.5 mm, UPPERCASE, bold, outlineLvl=0, 1 blank line after
def insert_h_numbered(num_str, title_str, bookmark_name=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    
    set_outline_level(p, 0)
    heading_text = f"{num_str} {title_str.upper()}"
    format_runs(p, heading_text, is_bold=True)
    if bookmark_name:
        add_bookmark(p, bookmark_name)
        
    p_ch3_elem.addprevious(p._p)
    insert_blank_line()
    return p

# 3. Numbered Subsection (Подраздел 1.1, 1.2...): Left-aligned, FIRST LINE INDENT 12.5 mm, Title Case, bold, outlineLvl=1, 1 blank line before, 1 blank line after
def insert_h_sub(num_str, title_str, bookmark_name=None):
    insert_blank_line()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.page_break_before = False
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    
    set_outline_level(p, 1)
    heading_text = f"{num_str} {title_str}"
    format_runs(p, heading_text, is_bold=True)
    if bookmark_name:
        add_bookmark(p, bookmark_name)
        
    p_ch3_elem.addprevious(p._p)
    insert_blank_line()
    return p

# 4. Numbered Sub-subsection item (Пункт 1.2.1, 1.2.2...): Left-aligned, FIRST LINE INDENT 12.5 mm, bold title, 1 blank line before
def insert_h_item(num_str, title_str, text_body):
    insert_blank_line()
    p = doc.add_paragraph()
    p.style = 'Normal'
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Mm(12.5)
    p.paragraph_format.left_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    
    set_outline_level(p, 2)
    format_runs(p, f"{num_str} {title_str}. ", is_bold=True)
    format_runs(p, text_body, is_bold=False)
    
    p_ch3_elem.addprevious(p._p)
    return p

def insert_list_item(text, marker="–", is_last=False):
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
    
    format_runs(p, f"{clean_text}{punct}", is_bold=False)
    p_ch3_elem.addprevious(p._p)
    return p

def insert_figure(img_filename, num_str, title_str, width=Inches(6.0)):
    possible_paths = [
        os.path.join("extracted_images", os.path.basename(img_filename)),
        img_filename,
        os.path.join("05_Исходный_код_и_архитектура/extracted_images", os.path.basename(img_filename)),
        os.path.join("extracted_backup_media/word/media", os.path.basename(img_filename)),
    ]
    img_path = None
    for p in possible_paths:
        if os.path.exists(p):
            img_path = p
            break
            
    if img_path:
        insert_blank_line()
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.first_line_indent = Mm(0)
        p_img.paragraph_format.left_indent = Mm(0)
        p_img.paragraph_format.space_before = Pt(0)
        p_img.paragraph_format.space_after = Pt(0)
        p_img.paragraph_format.keep_with_next = True
        
        r_img = p_img.add_run()
        r_img.add_picture(img_path, width=width)
        
        insert_blank_line()
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.first_line_indent = Mm(0)
        p_cap.paragraph_format.left_indent = Mm(0)
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(0)
        p_cap.paragraph_format.keep_with_next = True
        
        caption_text = f"Рисунок {num_str} \u2013 {title_str}"
        format_runs(p_cap, caption_text, is_bold=False)
        
        p_ch3_elem.addprevious(p_img._p)
        p_ch3_elem.addprevious(p_cap._p)
        insert_blank_line()
    else:
        print(f"Warning: Figure image not found: {img_filename}")

def insert_table(headers, rows, num_str, title_str, col_widths=None, split_at_row=None, add_col_nums=True):
    insert_blank_line()
    
    # Caption on initial page (Flush left, 0 indent, normal style, 14pt)
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.first_line_indent = Mm(0)
    p_cap.paragraph_format.left_indent = Mm(0)
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(0)
    p_cap.paragraph_format.keep_with_next = True
    format_runs(p_cap, f"Таблица {num_str} \u2013 {title_str}", is_bold=False)
    p_ch3_elem.addprevious(p_cap._p)
    
    col_nums = [str(i + 1) for i in range(len(headers))]
    
    def apply_table_borders(tbl):
        tblPr = tbl._tbl.tblPr
        borders_xml = parse_xml(f'''
            <w:tblBorders {nsdecls("w")}>
                <w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>
                <w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>
                <w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>
                <w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>
                <w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>
                <w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>
            </w:tblBorders>
        ''')
        tblPr.append(borders_xml)

    def format_row(row_cells, values, is_bold=False, is_header=False):
        for c_idx, val in enumerate(values):
            row_cells[c_idx].text = ""
            p = row_cells[c_idx].paragraphs[0]
            if is_header or (not is_header and not is_bold and val.isdigit() and len(val) < 4):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif c_idx > 0 and len(val) > 10:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Mm(0)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            format_runs(p, val, is_bold=is_bold)
            row_cells[c_idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    if split_at_row is not None and 0 < split_at_row < len(rows):
        rows_part1 = rows[:split_at_row]
        rows_part2 = rows[split_at_row:]
        
        # --- PART 1 ---
        total_p1_rows = 1 + (1 if add_col_nums else 0) + len(rows_part1)
        tbl1 = doc.add_table(rows=total_p1_rows, cols=len(headers))
        tbl1.alignment = WD_TABLE_ALIGNMENT.CENTER
        apply_table_borders(tbl1)
        
        cur_r = 0
        format_row(tbl1.rows[cur_r].cells, headers, is_bold=True, is_header=True)
        cur_r += 1
        if add_col_nums:
            format_row(tbl1.rows[cur_r].cells, col_nums, is_bold=False, is_header=False)
            cur_r += 1
        for r_data in rows_part1:
            format_row(tbl1.rows[cur_r].cells, r_data, is_bold=False)
            cur_r += 1
            
        if col_widths:
            for r in tbl1.rows:
                for c_idx, w in enumerate(col_widths):
                    r.cells[c_idx].width = w
        p_ch3_elem.addprevious(tbl1._tbl)
        
        # --- PAGE BREAK ---
        p_br = doc.add_paragraph()
        p_br.paragraph_format.first_line_indent = Mm(0)
        p_br.paragraph_format.space_before = Pt(0)
        p_br.paragraph_format.space_after = Pt(0)
        p_br.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)
        p_ch3_elem.addprevious(p_br._p)
        
        # --- CONTINUATION CAPTION (СТП: Продолжение таблицы X.Y) ---
        p_cont = doc.add_paragraph()
        p_cont.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_cont.paragraph_format.first_line_indent = Mm(0)
        p_cont.paragraph_format.left_indent = Mm(0)
        p_cont.paragraph_format.space_before = Pt(0)
        p_cont.paragraph_format.space_after = Pt(0)
        p_cont.paragraph_format.keep_with_next = True
        format_runs(p_cont, f"Продолжение таблицы {num_str}", is_bold=False)
        p_ch3_elem.addprevious(p_cont._p)
        
        # --- PART 2 ---
        # Per STP: column numeration row is repeated, text header is NOT repeated!
        total_p2_rows = (1 if add_col_nums else 0) + len(rows_part2)
        tbl2 = doc.add_table(rows=total_p2_rows, cols=len(headers))
        tbl2.alignment = WD_TABLE_ALIGNMENT.CENTER
        apply_table_borders(tbl2)
        
        cur_r2 = 0
        if add_col_nums:
            format_row(tbl2.rows[cur_r2].cells, col_nums, is_bold=False, is_header=False)
            cur_r2 += 1
        for r_data in rows_part2:
            format_row(tbl2.rows[cur_r2].cells, r_data, is_bold=False)
            cur_r2 += 1
            
        if col_widths:
            for r in tbl2.rows:
                for c_idx, w in enumerate(col_widths):
                    r.cells[c_idx].width = w
        p_ch3_elem.addprevious(tbl2._tbl)
        insert_blank_line()
        
    else:
        total_rows = 1 + (1 if add_col_nums else 0) + len(rows)
        tbl = doc.add_table(rows=total_rows, cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        apply_table_borders(tbl)
        
        cur_r = 0
        format_row(tbl.rows[cur_r].cells, headers, is_bold=True, is_header=True)
        cur_r += 1
        if add_col_nums:
            format_row(tbl.rows[cur_r].cells, col_nums, is_bold=False, is_header=False)
            cur_r += 1
        for r_data in rows:
            format_row(tbl.rows[cur_r].cells, r_data, is_bold=False)
            cur_r += 1
            
        if col_widths:
            for r in tbl.rows:
                for c_idx, w in enumerate(col_widths):
                    r.cells[c_idx].width = w
        p_ch3_elem.addprevious(tbl._tbl)
        insert_blank_line()

print("Generating Introduction and Chapters 1 & 2 strictly following STP 01-2024 Heading Rules...")

# ==================== ВВЕДЕНИЕ ====================
insert_h_unnumbered("ВВЕДЕНИЕ", "_Toc240312058")
insert_p("Современная система здравоохранения переживает глубокую цифровую трансформацию, обусловленную необходимостью перехода от эпизодической помощи к непрерывному мониторингу состояния здоровья пациентов. Внедрение автоматизированных информационных систем (АИС) позволяет преодолеть критические ограничения традиционного амбулаторного наблюдения, связанные с субъективностью самоконтроля, запоздалой диагностикой острых осложнений и высокой перегрузкой врачебного персонала рутинными учетными операциями.")
insert_p("Дисциплина «Системы управления базами данных» (СУБД) выступает научно-инженерным базисом для разработки отказоустойчивых медицинских комплексов. В телемедицинских системах база данных перестает быть просто хранилищем текстовых записей и трансформируется в высокопроизводительное аналитическое ядро, работающее в режиме реального времени. СУБД обеспечивает детерминированную обработку гетерогенных информационных потоков: высокочастотных временных рядов физиологических датчиков носимых устройств (смарт-часов), нормативных эталонов клинических лабораторных тестов, графиков работы медицинских специалистов и электронных медицинских карт граждан.")
insert_p("Эффективная реализация таких комплексов требует строгого соблюдения математических принципов проектирования реляционных структур: концептуального моделирования предметной области в нотации Питера Чена, поэтапной математической нормализации отношений вплоть до Нормальной формы Бойса–Кодда (BCNF) для предотвращения аномалий модификации, оптимизации дисковой подсистемы за счет построения сбалансированных B-Tree индексов и обеспечения строгой изоляции параллельных транзакций по стандарту ACID.")
insert_p("Целью настоящей курсовой работы является проектирование и программная реализация АИС управления процессом мониторинга здоровья пациентов, объединяющей медицинских специалистов, клинико-диагностическую лабораторию и телеметрические модули на базе реляционной СУБД PostgreSQL.")

# ==================== 1 ОБЗОР ИССЛЕДУЕМОЙ ОБЛАСТИ ====================
insert_h_numbered("1", "Обзор исследуемой области", "_Toc240312059")

# 1.1 Описание предметной области (~3-4 стр.)
insert_h_sub("1.1", "Описание предметной области", "_Toc240312060")
insert_p("Исторически организация амбулаторно-поликлинического обслуживания населения в отечественной системе здравоохранения базировалась на территориально-участковом принципе и системе диспансеризации. Концепция всеобщей диспансеризации, регламентированная нормативными приказами Министерства здравоохранения, предполагала активное динамическое наблюдение за состоянием здоровья как здоровых граждан (с целью раннего выявления факторов риска), так и лиц с подтвержденными хроническими патологиями. В неавтоматизированный период все процессы учета, маршрутизации и контроля диспансерных групп (Д-I – здоровые, Д-II – с факторами риска, Д-III – с хроническими заболеваниями) осуществлялись медицинским персоналом исключительно вручную с использованием унифицированных бумажных картотек и типографских журналов.")
insert_p("Основным материальным носителем персональных и клинических данных пациента являлась амбулаторная медицинская карта (типовая форма 025/у-07). В эту книгу формата А4 подшивались все протоколы врачебных осмотров, результаты инструментальных обследований и выписки из стационаров. Дополнительно участковая терапевтическая служба вела десятки специализированных журналов: контрольные карты диспансерного наблюдения (форма 030/у), журнал записи вызовов врачей на дом (форма 031/у), книги учета направлений на медико-социальную экспертизу, журналы учета иммунопрофилактики и учетные ведомости выписанных льготных рецептурных бланков. Регистратура поликлиники представляла собой масштабное физическое картохранилище со стеллажами, где поиск и механическая сортировка амбулаторных карт требовали колоссальных трудозатрат персонала и сопровождались регулярными задержками начала врачебного приема.")
insert_p("Сбор первичных объективных клинических данных при неавтоматизированном подходе ограничивался физикальным обследованием в стенах врачебного кабинета. Процедура включала опрос пациента, сбор анамнеза заболевания и жизни, пальпацию, перкуссию, аускультацию тонов сердца и дыхательных шумов с помощью стетофонендоскопа. Измерение гемодинамических параметров производилось рутинными ручными средствами: частота пульса определялась пальпаторно на лучевой артерии с подсчетом по секундной стрелке механических часов, а измерение артериального давления осуществлялось аускультативным методом Короткова с помощью механического мембранного или ртутного сфигмоманометра.")
insert_p("Особую сложность в традиционной медицине представлял контроль состояния пациентов с хроническими неинфекционными заболеваниями (ХНИЗ): артериальной гипертензией, ишемической болезнью сердца, нарушениями сердечного ритма, сахарным диабетом и бронхиальной астмой. При отсутствии автоматизированных телеметрических средств единственным методом мониторинга в межвизитный период являлось самостоятельное ведение пациентом рукописного дневника самоконтроля. Пациент обязывался дважды в день бытовым механическим тонометром измерять артериальное давление и записывать значения в разлинованную бумажную тетрадь.")
insert_p("Подобная неавтоматизированная методика характеризовалась низкой комплаентностью и критической недостоверностью данных. В силу забывчивости, плохого самочувствия или преклонного возраста пациенты регулярно пропускали сеансы измерений, округляли показания (например, механически записывая 120/80 мм рт. ст. вместо фактических скачков) либо ретроспективно заполняли целые недели измерений непосредственно перед приемом врача. Кроме того, очные замеры в кабинете врача часто подвергались влиянию синдрома «гипертензии белого халата» (White Coat Hypertension) – психоэмоционального скачка давления при виде медицинского работника, что приводило к необоснованной эскалации лекарственной терапии, тогда как истинная ночная гипертензия или скрытая ишемия оставались нераспознанными.")
insert_p("Не менее уязвимым звеном неавтоматизированной поликлинической системы являлась клинико-диагностическая лаборатория (КДЛ). Процесс лабораторной диагностики начинался с ручной выписки участковым врачом бумажного направления (форма 200/у). При заборе биоматериала (капиллярной или венозной крови, мочи) лаборант наносил идентификационный порядковый номер на стеклянную пробирку восковым карандашом или бумажной наклейкой, после чего вручную дублировал запись в амбулаторный журнал регистрации проб.")
insert_p("Исследование биоматериала до появления автоматических гематологических и биохимических анализаторов выполнялось исключительно мануальными методами. Подсчет лейкоцитарной формулы, эритроцитов и тромбоцитов осуществлялся лаборантом визуально под бинокулярным световым микроскопом с использованием счетной камеры Горяева и ручного механического 11-клавишного счетчика. Определение скорости оседания эритроцитов (СОЭ) проводилось в градуированных стеклянных капиллярах методом Панченкова с визуальной оценкой высоты столбика плазмы через 60 минут. Биохимические показатели (глюкоза, общий билирубин, холестерин) определялись на фотоэлектроколориметрах (ФЭК) путем ручного приготовления калибровочных растворов, фотометрирования и последующего пересчета оптической плотности в молярную концентрацию по графикам.")
insert_p("Результаты измерений вписывались сотрудниками лаборатории от руки в бланки установленного образца. Затем лаборант вручную сопоставлял полученные цифры с табличными физиологическими референсными нормами и ставил личную подпись. Накопленные за смену сотни бумажных бланков сортировались по терапевтическим участкам и передавались медицинским сестрам или курьерам для физической доставки по кабинетам поликлиники, где бланки вклеивались канцелярским клеем в амбулаторные карты. Временной лаг от момента забора биоматериала до момента, когда лечащий врач мог ознакомиться с анализом, составлял от 24 до 72 часов. В ситуациях острых метаболических нарушений (критическое падение гемоглобина, гиперкалиемия, тяжелая декомпенсация углеводного обмена) подобное запаздывание создавало прямую угрозу жизни больного.")
insert_p("Анализ исторически сложившейся практики выявляет комплекс системных ограничений ручного управления:")
insert_list_item("высокая трудоемкость и непроизводительные потери времени: до 50–60% времени нормативного амбулаторного приема участковый терапевт тратил не на клиническую оценку состояния пациента, а на заполнение многочисленных учетных журналов, карт и статистических талонов")
insert_list_item("деградация и утрата данных: неразборчивый врачебный почерк, механические ошибки при ручной переписке лабораторных показателей, физическая утрата или порча амбулаторных карт при передаче между диагностическими службами и стационарами")
insert_list_item("отсутствие непрерывности и ретроспективного анализа: эпизодические измерения не позволяли оценить реальные суточные тренды физиологических параметров и выявить кратковременные пароксизмы нарушений сердечного ритма", is_last=True)
insert_p("Научно-технический прогресс в области микроэлектроники, биомедицинских датчиков и энергоэффективных беспроводных интерфейсов (Bluetooth Low Energy, Wi-Fi) сформировал фундаментальные предпосылки для преодоления ограничений традиционной медицины. Появление компактных фотоплетизмографических (PPG) оптических сенсоров, миниатюрных пульсоксиметров, электродов для съема биопотенциалов сердца и микромеханических акселерометров позволило интегрировать диагностические модули в потребительские носимые устройства – смарт-часы и браслеты.")
insert_p("Современные носимые устройства под управлением специализированных операционных систем (в частности, платформы Wear OS) обеспечивают возможность непрерывной фоновой регистрации жизненно важных параметров человека в режиме 24/7. Встроенные алгоритмы выполняют постоянную оценку частоты пульса (ЧСС), вариабельности ритма (HRV), детекцию дыхательных пауз и определение уровня сатурации капиллярной крови кислородом (SpO2) как в состоянии покоя, так и при двигательной активности и сне. Таким образом, пациент перестает быть пассивным объектом периодических осмотров и включается в непрерывный телеметрический контур.")
insert_p("Вместе с тем практическое использование носимых датчиков в клинической практике порождает сложнейшие инженерные вызовы. Непрерывный мониторинг даже небольшой когорты пациентов генерирует колоссальный поток зашумленных временных рядов (Time-Series Data), содержащих двигательные артефакты и помехи. Прямая передача сырых измерений врачу недопустима, поскольку вызывает информационную перегрузку клинициста. Возникает острая необходимость в специализированном программном слое фильтрации, детекции артефактов и агрегации данных.")
insert_p("Ключевым звеном современной медицинской архитектуры выступает профессиональная система управления базами данных (СУБД). Для надежной обработки медицинских данных требуется СУБД промышленного уровня (такая как PostgreSQL), способная обеспечить:")
insert_list_item("строгую транзакционную надежность по стандарту ACID при одновременной записи телеметрических пакетов от сотен смарт-устройств")
insert_list_item("развитый математический аппарат реляционной нормализации (BCNF) для исключения логической избыточности и аномалий модификации нормативно-справочной информации")
insert_list_item("эффективное индексирование B-Tree по комбинированным ключам (идентификатор пациента, временная метка) для мгновенного построения суточных графиков динамики витальных параметров")
insert_list_item("криптографическую защиту и ролевое разграничение прав доступа в соответствии с Законом Республики Беларусь «О защите персональных данных»", is_last=True)
insert_p("Таким образом, трансформация разрозненных ручных медицинских технологий в единую автоматизированную информационную систему (АИС) является объективной необходимостью развития амбулаторно-поликлинического звена. Проектируемая АИС управления процессом мониторинга здоровья призвана объединить непрерывный телеметрический скрининг с носимых смарт-часов, оперативные лабораторные исследования и интеллектуальные алгоритмы автоматического оповещения врачей при выходе показателей за индивидуальные терапевтические нормы, обеспечивая качественно новый уровень профилактики и предиктивного лечения.")

# 1.2 Анализ систем-аналогов (~4 стр.)
insert_h_sub("1.2", "Анализ систем-аналогов", "_Toc240312061")
insert_p("Для обоснования архитектурных и технологических решений выполнен сравнительный анализ современных программных платформ в области телемедицины, удаленного мониторинга пациентов (RPM – Remote Patient Monitoring) и медицинских информационных систем.")

# 1.2.1 Apple Healthcare
insert_h_item("1.2.1", "Экосистема «Apple Healthcare & Apple HealthKit»",
              "представляет собой высокотехнологичный аппаратно-программный комплекс мобильного мониторинга здоровья корпорации Apple. Сервис агрегирует данные встроенных датчиков часов Apple Watch (ЭКГ, фотоплетизмограмма, датчик температуры запястья) и синхронизирует их с защищенным хранилищем HealthKit. Официальный портал платформы для медицинских учреждений представлен на рисунке 1.1.")

# Figure 1.1
insert_figure("extracted_images/site_apple_health.png", "1.1",
              "Официальный веб-сайт экосистемы Apple Healthcare", width=Inches(5.8))

insert_p("К достоинствам платформы Apple Healthcare относятся высочайшая точность аппаратных датчиков, сертификация алгоритма детекции мерцательной аритмии регулятором FDA, поддержка стандарта обмена клиническими данными HL7 FHIR и интуитивный интерфейс для пациента. Основными недостатками выступают полная проприетарность и привязка исключительно к аппаратной экосистеме iOS/watchOS, отсутствие возможности развертывания серверной базы данных на собственной локальной инфраструктуре поликлиники (on-premise) и невозможность прямого подключения отечественных лабораторных анализаторов.")

# 1.2.2 Teladoc Health
insert_h_item("1.2.2", "Международная телемедицинская платформа «Teladoc Health»",
              "является глобальным лидером в сегменте дистанционного ведения хронических больных и виртуальных врачебных консультаций. Главная страница официального веб-портала Teladoc Health представлена на рисунке 1.2.")

# Figure 1.2
insert_figure("extracted_images/site_teladoc_health.png", "1.2",
              "Главная страница официального веб-портала телемедицинской платформы Teladoc Health", width=Inches(5.8))

insert_p("Платформа Teladoc Health предоставляет специализированные программы непрерывного контроля гипертонии и диабета (Livongo by Teladoc), обеспечивая автоматическую беспроводную передачу показаний глюкометров и тонометров по сотовым каналам GSM/LTE лечащему доктору. Достоинствами являются развитый модуль автоматизированных рекомендаций на основе доказательной медицины, интеграция с крупными госпитальными системами Epic и Cerner, круглосуточная служба телеконсультаций. Недостатки: ориентация на североамериканскую модель страховой медицины, высокая коммерческая стоимость подписки, отсутствие открытых API для локальных лабораторий и языковые ограничения.")

# 1.2.3 МИС Инфоклиника
insert_h_item("1.2.3", "Медицинская информационная система «Инфоклиника»",
              "(разработка компании «Смарт Дельта Системс») – одна из наиболее распространенных коммерческих МИС на пространстве СНГ, автоматизирующая работу амбулаторно-поликлинических центров, стационаров и сетевых клинических лабораторий. Официальный интерфейс веб-портала МИС «Инфоклиника» представлен на рисунке 1.3.")

# Figure 1.3
insert_figure("extracted_images/site_infoclinica.png", "1.3",
              "Официальный сайт медицинской информационной системы «Инфоклиника»", width=Inches(5.8))

insert_p("МИС «Инфоклиника» обеспечивает сквозную автоматизацию поликлинических процессов: электронную регистратуру, ведение электронных медицинских карт по государственным стандартам, модуль лабораторной информационной системы (ЛИС) с автоматической валидацией тестов и расчет финансово-экономических показателей. Ключевые достоинства: полное соответствие нормативным актам Минздрава, высокая надежность реляционного хранилища, развитый ролевой доступ. Главным недостатком является отсутствие контура динамического сбора телеметрии с носимых смарт-устройств (Wear OS) в реальном времени: система ориентирована на постфактум-регистрацию визитов, а не на непрерывный автоматический мониторинг витальных параметров между приемами.")

insert_p("Сравнительный анализ рассмотренных систем-аналогов и проектируемой АИС управления процессом мониторинга здоровья представлен в таблице 1.1.")

# Table 1.1
tbl1_headers = [
    "Критерий сравнения",
    "Apple Healthcare",
    "Teladoc Health",
    "МИС «Инфоклиника»",
    "Проектируемая АИС"
]
tbl1_rows = [
    ["Назначение и целевой контур", "Фитнес и персональный скрининг", "Дистанционные приемы и ведение ХНИЗ", "Учет работы поликлиники и ЛИС", "Комплексный телеметрический мониторинг"],
    ["Поддержка носимых устройств", "Только Apple Watch", "Фирменные тонометры/глюкометры", "Отсутствует", "Смарт-часы на базе открытой Wear OS"],
    ["Лабораторный модуль (ЛИС)", "Базовый импорт через FHIR", "Сторонние шлюзы", "Полнофункциональный встроенный", "Интегрированный модуль с валидацией норм"],
    ["Локальное хранение данных", "Нет (iCloud / облако)", "Нет (проприетарное облако)", "Да (локальный сервер клиники)", "Да (реляционная СУБД PostgreSQL)"],
    ["Контроль выхода за границы норм", "Локальные алерты на часах", "Автоматические уведомления клиники", "Только в лабораторном бланке", "Мгновенные серверные алерты терапевту"],
    ["Ролевая модель доступа", "Пользователь / Клиника", "Пациент / Врач / Куратор", "Администратор / Регистратор / Врачи", "Пациент / Врач / Лаборант / Администратор"],
    ["Кроссплатформенность", "Низкая (только экосистема Apple)", "Средняя (веб-кабинет, приложения)", "Высокая (веб-клиент, Windows)", "Высокая (React SPA + Wear OS + REST API)"],
    ["Доступность для учреждений РБ", "Ограничена санкциями и ценой", "Недоступна в РБ", "Высокая (коммерческая лицензия)", "Полная (собственная разработка)"]
]
insert_table(tbl1_headers, tbl1_rows, "1.1", "Сравнительный анализ рассмотренных систем-аналогов и проектируемой АИС",
             col_widths=[Inches(1.8), Inches(1.3), Inches(1.3), Inches(1.3), Inches(1.4)], add_col_nums=True)

insert_p("Анализ показал, что существующие программные решения либо привязаны к дорогостоящим проприетарным платформам (Apple), либо лишены непрерывного телеметрического контура реального времени («Инфоклиника»). Разрабатываемая АИС призвана устранить данный разрыв путем создания открытого, масштабируемого решения на базе промышленной реляционной СУБД PostgreSQL.")

# 1.3 Постановка задачи (~2 стр.)
insert_h_sub("1.3", "Постановка задачи", "_Toc240312062")
insert_p("Целью курсовой работы является проектирование и разработка архитектуры и базы данных автоматизированной информационной системы управления процессом мониторинга здоровья пациентов поликлиники с поддержкой потоковой телеметрии и лабораторной диагностики.")
insert_p("Для достижения поставленной цели необходимо решить следующие научно-практические задачи:")
insert_list_item("провести системный анализ информационных потоков и бизнес-процессов диспансерного наблюдения пациентов и лабораторного контроля")
insert_list_item("спроектировать концептуальную информационную модель базы данных в нотации Питера Чена, устранив циклические зависимости между сущностями")
insert_list_item("выполнить математическую нормализацию реляционной схемы до уровня Нормальной формы Бойса–Кодда (BCNF) и сформировать физическую схему базы данных в среде СУБД PostgreSQL")
insert_list_item("разработать архитектуру серверного программного комплекса и клиентских модулей с использованием принципов чистой архитектуры")
insert_list_item("построить поведенческие диаграммы прецедентов (Use Case) и взаимодействия компонентов (нотация BCE) для ключевых клинических процессов")
insert_list_item("реализовать механизмы автоматической верификации лабораторных анализов и потоковой генерации предупреждений при критических аномалиях телеметрии", is_last=True)
insert_p("К разрабатываемой АИС предъявляются следующие обязательные требования:")
insert_p("1) Функциональные требования:")
insert_list_item("многоролевой доступ с разграничением прав («Администратор», «Врач-терапевт», «Лаборант», «Пациент»)")
insert_list_item("ведение электронных паспортов здоровья пациентов с историей диагнозов, назначений и визитов")
insert_list_item("пакетный ввод и валидация результатов лабораторных исследований относительно каталога нормативных диапазонов")
insert_list_item("прием, буферизация и долговременное сохранение временных рядов пульса и оксигенации (SpO2) со смарт-часов Wear OS")
insert_list_item("автоматическое формирование тревожных уведомлений врачу при отклонении жизненных показателей от нормы", is_last=True)
insert_p("2) Нефункциональные требования:")
insert_list_item("надежность и отказоустойчивость: гарантия сохранности медицинских сведений и соблюдение транзакционных требований ACID")
insert_list_item("быстродействие: время отклика серверных API-методов при стандартных транзакциях чтения/записи не более 150 мс")
insert_list_item("безопасность: криптографическое хэширование паролей алгоритмом BCrypt, авторизация на базе токенов JWT, защита от SQL-инъекций через параметризованные запросы ORM")
insert_list_item("соблюдение требований Закона Республики Беларусь «О защите персональных данных»", is_last=True)

# ==================== 2 ПРОЕКТИРОВАНИЕ СТРУКТУРЫ ====================
insert_h_numbered("2", "Проектирование структуры АИС управления процессом мониторинга здоровья пациентов", "_Toc240312063")

# 2.1 Проектирование базы данных (~5 стр.)
insert_h_sub("2.1", "Проектирование базы данных", "_Toc240312064")
insert_p("Проектирование базы данных представляет собой ключевой этап разработки АИС, определяющий информационную целостность, масштабируемость и производительность всей медицинской экосистемы. Разработка структуры базы данных осуществлена в два последовательных взаимосвязанных этапа: концептуальное моделирование предметной области и последующее логико-физическое проектирование с математической нормализацией отношений.")
insert_p("На этапе концептуального моделирования предметной области методом сущность–связь (Entity-Relationship, ER) в нотации Питера Чена произведена декомпозиция клинической среды на самостоятельные информационные объекты:")
insert_list_item("«Пользователь» (User) – базовый субъект информационной безопасности, обеспечивающий аутентификацию в системе; включает поля идентификатора, учетной записи (логина), криптографического хэша пароля, электронной почты, телефона и системной роли")
insert_list_item("«Пациент» (Patient) – субъект диспансерного наблюдения; содержит номер амбулаторной медкарты, фамилию, имя, отчество, дату рождения, пол, домашний адрес и привязку к базовому аккаунту")
insert_list_item("«Врач» (Doctor) – специалист лечебно-профилактического учреждения; характеризуется служебным табельным номером, специализацией (терапевт, кардиолог), номером кабинета и квалификационной категорией")
insert_list_item("«Лаборант» (LabTechnician) – сотрудник клинико-диагностической лаборатории, ответственный за регистрацию биоматериалов и валидацию инструментальных анализов")
insert_list_item("«Справочник анализов» (LabTestCatalog) – общесистемный классификатор лабораторных тестов; хранит международный код анализа, официальное наименование, единицы измерения (ммоль/л, г/л) и категорию исследования")
insert_list_item("«Результат анализа» (LabResult) – запись о проведенном лабораторном испытании образца; включает числовое и текстовое значение маркера, дату забора и публикации биоматериала, а также статус верификации")
insert_list_item("«Телеметрия» (TelemetryLog) – непрерывный временной ряд показаний смарт-часов пациента Wear OS; фиксирует идентификатор устройства, частоту пульса (уд/мин), уровень сатурации SpO2 (%) и точную временную метку замера")
insert_list_item("«Медицинские нормы» (MedicalNorm) – терапевтический эталон физиологических показателей с учетом возраста и пола; определяет допустимые минимальные и максимальные пороги жизненных параметров")
insert_list_item("«Оповещение» (HealthAlert) – запись о возникшей клинической нештатной ситуации (критическая тахикардия, брадикардия, падение оксигенации); содержит уровень критичности, время формирования и флаг ознакомления врачом")
insert_list_item("«Прием врача» (Appointment) – ассоциативная сущность фиксации амбулаторной консультации; связывает пациента и врача, содержит назначенное время, статус визита, клинический диагноз и врачебные рекомендации", is_last=True)

insert_p("Полная спецификация сущностей, атрибутивного состава, типов данных СУБД PostgreSQL и доменных ограничений представлена в таблице 2.1.")

# Table 2.1 - Entities and Domains
tbl2_headers = [
    "Сущность (Таблица)",
    "Атрибут (Поле)",
    "Физический тип данных",
    "Домен и ограничения целостности",
    "Описание"
]
tbl2_rows = [
    ["User (app_user)", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Уникальный суррогатный идентификатор"],
    ["User (app_user)", "login", "VARCHAR(64)", "UNIQUE, NOT NULL, len >= 3", "Учетное имя для авторизации"],
    ["User (app_user)", "password_hash", "VARCHAR(255)", "NOT NULL, алгоритм BCrypt", "Криптографический хэш пароля"],
    ["User (app_user)", "role", "VARCHAR(32)", "IN ('ADMIN','DOCTOR','LAB','PATIENT')", "Системная роль доступа"],
    ["Patient (patient)", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор пациента"],
    ["Patient (patient)", "user_id", "BIGINT", "FOREIGN KEY -> app_user(id), UNIQUE", "Ссылка на учетную запись"],
    ["Patient (patient)", "card_number", "VARCHAR(32)", "UNIQUE, NOT NULL", "Номер амбулаторной медкарты"],
    ["Patient (patient)", "birth_date", "DATE", "NOT NULL, birth_date <= CURRENT_DATE", "Дата рождения гражданина"],
    ["Doctor (doctor)", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор врача"],
    ["Doctor (doctor)", "specialization", "VARCHAR(128)", "NOT NULL", "Врачебная специальность"],
    ["Doctor (doctor)", "office_number", "VARCHAR(16)", "NOT NULL", "Номер кабинета приема"],
    ["LabTestCatalog", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор вида анализа"],
    ["LabTestCatalog", "test_code", "VARCHAR(32)", "UNIQUE, NOT NULL", "Код теста по номенклатуре"],
    ["LabTestCatalog", "unit", "VARCHAR(32)", "NOT NULL", "Единица измерения (ммоль/л, %)"],
    ["LabResult (lab_result)", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор результата анализа"],
    ["LabResult (lab_result)", "patient_id", "BIGINT", "FOREIGN KEY -> patient(id), NOT NULL", "Обследуемый пациент"],
    ["LabResult (lab_result)", "test_id", "BIGINT", "FOREIGN KEY -> lab_test(id), NOT NULL", "Вид выполненного анализа"],
    ["LabResult (lab_result)", "numeric_value", "NUMERIC(10,3)", ">= 0, допустимо NULL", "Числовое значение маркера"],
    ["LabResult (lab_result)", "status", "VARCHAR(32)", "IN ('NEW','VERIFIED','REJECTED')", "Статус готовности и подписи"],
    ["TelemetryLog", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор замера телеметрии"],
    ["TelemetryLog", "patient_id", "BIGINT", "FOREIGN KEY -> patient(id), NOT NULL", "Пациент – источник телеметрии"],
    ["TelemetryLog", "heart_rate", "SMALLINT", "CHECK (heart_rate BETWEEN 20 AND 300)", "Частота пульса (уд/мин)"],
    ["TelemetryLog", "spo2", "SMALLINT", "CHECK (spo2 BETWEEN 50 AND 100)", "Сатурация кислорода SpO2 (%)"],
    ["TelemetryLog", "measured_at", "TIMESTAMPTZ", "NOT NULL, measured_at <= NOW()", "Временная метка снятия показаний"],
    ["HealthAlert", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор оповещения о риске"],
    ["HealthAlert", "patient_id", "BIGINT", "FOREIGN KEY -> patient(id), NOT NULL", "Пациент с патологией"],
    ["HealthAlert", "severity", "VARCHAR(16)", "IN ('LOW','MEDIUM','HIGH','CRITICAL')", "Уровень угрозы здоровью"],
    ["HealthAlert", "is_resolved", "BOOLEAN", "DEFAULT FALSE, NOT NULL", "Отметка реакции лечащего врача"],
    ["Appointment", "id", "BIGINT IDENTITY", "PRIMARY KEY, > 0", "Идентификатор консультации"],
    ["Appointment", "patient_id", "BIGINT", "FOREIGN KEY -> patient(id), NOT NULL", "Пациент на приеме"],
    ["Appointment", "doctor_id", "BIGINT", "FOREIGN KEY -> doctor(id), NOT NULL", "Консультирующий врач"],
    ["Appointment", "scheduled_at", "TIMESTAMPTZ", "NOT NULL", "Назначенное время визита"]
]
insert_table(tbl2_headers, tbl2_rows, "2.1", "Спецификация сущностей, атрибутов, типов данных и доменов базы данных",
             col_widths=[Inches(1.5), Inches(1.3), Inches(1.3), Inches(1.8), Inches(1.3)], split_at_row=14, add_col_nums=True)

insert_p("При построении концептуальной диаграммы особое внимание уделено топологической корректности связей и строгому устранению паразитных циклов зависимостей. В исходных схемах медицинских баз данных нередко возникает замкнутый цикл: Пациент -> Врач -> Нормы -> Телеметрия -> Пациент. Наличие подобных циклических связей порождает семантическую неоднозначность при каскадных обновлениях и провоцирует взаимные блокировки (deadlocks) в СУБД. В спроектированной модели взаимосвязь между Врачом и Пациентом устанавливается строго через отношение Appointment (M:N), генерация алертов функционально привязана к входящему телеметрическому потоку TelemetryLog, а нормативные терапевтические границы вынесены в обособленный классификатор MedicalNorm. Концептуальная диаграмма сущностей и связей в нотации Питера Чена представлена на рисунке 2.1.")

# Figure 2.1 - ER Diagram Chen (User uploaded image)
insert_figure("extracted_images/fig_er_chen_clean.png", "2.1",
              "Концептуальная диаграмма сущностей и связей базы данных в нотации Питера Чена", width=Inches(6.2))

insert_p("Следующим фундаментальным шагом проектирования явилась математическая нормализация реляционной схемы. Для обеспечения надежности хранения и защиты от аномалий модификации, вставки и удаления проведена поэтапная нормализация:")
insert_p("1) Приведение к Первой нормальной форме (1NF):")
insert_list_item("критерий 1NF требует, чтобы каждое отношение состояло исключительно из атомарных (неделимых) скалярных атрибутов, а строки таблицы не содержали повторяющихся списков или вложенных массивов")
insert_list_item("в исходных ненормализованных структурах адреса пациентов и ФИО были представлены едиными текстовыми строками, а результаты нескольких анализов хранились через запятую; в ходе приведения к 1NF поля декомпозированы на first_name, last_name, patronymic, адрес разделен на структурированные поля, а результаты анализов вынесены в атомарные кортежи таблицы LabResult", is_last=True)
insert_p("2) Приведение ко Второй нормальной форме (2NF):")
insert_list_item("критерий 2NF требует, чтобы отношение находилось в 1NF и каждый неключевой атрибут обладал функционально полной зависимостью от всего первичного составного ключа (отсутствие частичных функциональных зависимостей)")
insert_list_item("в отношении фиксации приема врача (Appointment) первичный составной ключ изначально формировался как (patient_id, doctor_id, scheduled_at); атрибуты специализации и кабинета врача зависели только от части ключа (doctor_id), что порождало аномалию дублирования; в ходе нормализации справочник врачей выделен в самостоятельную таблицу Doctor, а каждому отношению присвоен суррогатный первичный ключ BIGINT", is_last=True)
insert_p("3) Приведение к Третьей нормальной форме (3NF):")
insert_list_item("критерий 3NF требует нахождения отношения в 2NF и отсутствия транзитивных функциональных зависимостей неключевых атрибутов от первичного ключа (зависимости вида X -> Y -> Z, где Z зависит от неключевого атрибута Y, запрещены)")
insert_list_item("в таблице результатов анализов LabResult поля наименования теста и единиц измерения транзитивно зависели от идентификатора test_id; создан независимый нормативный справочник LabTestCatalog, устранивший дублирование текста в миллионах строк лабораторных результатов", is_last=True)
insert_p("4) Анализ требований Нормальной формы Бойса–Кодда (BCNF):")
insert_list_item("отношение удовлетворяет требованиям BCNF тогда и только тогда, когда в каждой нетривиальной функциональной зависимости X -> Y детерминант X является потенциальным суперключом отношения")
insert_list_item("поскольку все неключевые поля однозначно определяются суррогатными первичными ключами, а между неключевыми атрибутами функциональные зависимости отсутствуют, реляционная схема базы данных строго удовлетворяет уровню BCNF", is_last=True)

insert_p("На основе нормализованных отношений построена логическая реляционная схема базы данных, представленная на рисунке 2.2. Схема включает 10 взаимосвязанных таблиц, поддерживающих ссылочную целостность внешними ключами с политиками ON DELETE RESTRICT (для защиты клинических записей от случайного удаления) и ON DELETE CASCADE (для связанных технических логов телеметрии). Для гарантии высокого быстродействия в PostgreSQL созданы специализированные B-Tree индексы по полям поиска (card_number, login, test_code) и составной индекс (patient_id, measured_at DESC) для выборки суточных графиков телеметрии.")

# Figure 2.2 - Relational Logical Schema
insert_figure("extracted_images/fig_relational_schema.png", "2.2",
              "Логическая реляционная схема базы данных веб-сервиса поликлиники", width=Inches(5.8))

# 2.2 Проектирование приложения (~6 стр.)
insert_h_sub("2.2", "Проектирование приложения", "_Toc240312065")
insert_p("Архитектурное проектирование программного комплекса АИС управления процессом мониторинга здоровья базируется на принципах многоуровневой слоистой архитектуры (Layered Architecture) и чистой архитектуры (Clean Architecture). Ключевым приоритетом является слабая связанность компонентов (Loose Coupling), высокая функциональная зацепленность (High Cohesion) и полная независимость бизнес-логики от используемых фреймворков и конкретной СУБД.")
insert_p("В структуре программного комплекса выделены четыре основных технологических уровня:")
insert_list_item("уровень представления (Presentation Layer): включает веб-приложение Single Page Application (SPA) на базе библиотеки React и языка TypeScript для медицинского персонала и пациентов, а также мобильный фоновый сервис под управлением Wear OS для сбора показаний сенсоров смарт-часов")
insert_list_item("уровень веб-контроллеров и API-шлюза (Controller / API Gateway Layer): серверные RESTful-контроллеры, обеспечивающие маршрутизацию HTTP-запросов, проверку криптографических подписей токенов JWT (JSON Web Token), валидацию входящих структур данных DTO (Data Transfer Objects) и защиту от сетевых атак")
insert_list_item("уровень доменной бизнес-логики (Service / Domain Layer): центральный узел системы, инкапсулирующий службы управления амбулаторными приемами (AppointmentService), валидации лабораторных исследований (LabResultService), пакетной обработки телеметрии (TelemetryProcessingService) и механизм генерации медицинских алертов (AlertEngineService)")
insert_list_item("уровень персистентности и доступа к данным (Data Access / Repository Layer): репозитории взаимодействия с СУБД PostgreSQL на основе технологии ORM (Spring Data JPA / Hibernate); уровень обеспечивает безопасную параметризацию SQL-запросов, изоляцию транзакций по стандарту ACID и эффективное управление пулом соединений HikariCP", is_last=True)

insert_p("Поведенческая спецификация взаимодействия внешних пользователей с проектируемой системой формализована на диаграмме вариантов использования (Use Case Diagram), представленной на рисунке 2.3 и разработанной в среде Draw.io.")

# Figure 2.3 - Use Case Diagram (User uploaded image)
insert_figure("extracted_images/fig_usecase_clean.png", "2.3",
              "Диаграмма вариантов использования АИС управления процессом мониторинга здоровья пациентов", width=Inches(6.2))

insert_p("На диаграмме прецедентов специфицированы пять взаимодействующих актеров:")
insert_list_item("«Пользователь (Базовый)» – абстрактный родительский субъект, инкапсулирующий общесистемные действия: регистрацию учетной записи, вход в систему с валидацией пароля, процедуру сброса пароля через защищенный email-токен и корректное завершение сеанса")
insert_list_item("«Администратор» – обладает максимальными правами: осуществляет добавление учетных записей медицинского персонала, привязку пациентов к участковым терапевтам, разграничение прав доступа и аудит журналов безопасности")
insert_list_item("«Врач-терапевт / Специалист» – формирует график амбулаторных консультаций, ведет журнал приемов, анализирует динамические графики пульса и сатурации, реагирует на критические алерты и выписывает электронные направления")
insert_list_item("«Лаборант» – регистрирует поступившие образцы биоматериалов, осуществляет пакетный ввод аналитических показателей, запускает процедуру автоматической верификации относительно допустимых терапевтических интервалов и утверждает протоколы исследований")
insert_list_item("«Пациент» – просматривает историю консультаций и протоколы анализов, осуществляет предварительную запись к терапевту и обеспечивает сопряжение личных смарт-часов Wear OS с сервером сбора телеметрии", is_last=True)

insert_p("Статическая объектная структура классов серверного приложения представлена на диаграмме классов на рисунке 2.4.")

# Figure 2.4 - Class Diagram
insert_figure("extracted_images/fig_class_diagram.png", "2.4",
              "Диаграмма классов программного комплекса АИС управления процессом мониторинга здоровья пациентов", width=Inches(5.5))

insert_p("Диаграмма классов на рисунке 2.4 иллюстрирует строгую объектную декомпозицию программного ядра:")
insert_list_item("доменные сущности (Entities: User, Patient, Doctor, LabTestCatalog, LabResult, TelemetryLog, HealthAlert, Appointment), инкапсулирующие состояние предметной области и базовые инварианты целостности данных")
insert_list_item("интерфейсы репозиториев (Repositories: PatientRepository, LabResultRepository, TelemetryRepository), расширяющие шаблон Spring Data Repository и предоставляющие типизированные методы выборки с автоматической генерацией оптимизированных SQL-запросов")
insert_list_item("сервисные классы (Services: TelemetryProcessingService, LabVerificationService, NotificationService), реализующие сложную транзакционную бизнес-логику и оркестрацию вызовов между репозиториями")
insert_list_item("веб-контроллеры (Controllers: TelemetryController, LabController, AuthController), преобразующие входящие JSON-пакеты в строго типизированные объекты передачи данных (DTO) и формирующие стандартизированные ответы по протоколу HTTP REST", is_last=True)

insert_p("Динамическая логика функционирования аналитического контура формализована в виде схемы алгоритма непрерывного мониторинга витальных показателей пациента, представленной на рисунке 2.5.")

# Figure 2.5 - Algorithm Diagram (User uploaded image)
insert_figure("extracted_images/fig_activity_algorithm.png", "2.5",
              "Схема алгоритма мониторинга здоровья и формирования экстренных оповещений", width=Inches(3.8))

insert_p("Схема алгоритма на рисунке 2.5 специфицирует пошаговый порядок обработки входящих медицинских сведений:")
insert_list_item("1. Инициализация процесса по расписанию службы мониторинга или по прямому запросу АРМ врача (передача идентификатора пациента patient_id)")
insert_list_item("2. Выполнение параметризованного SQL-запроса к таблице TelemetryLog для извлечения свежего среза показателей частоты сердечных сокращений (ЧСС) и уровня сатурации кислорода (SpO2)")
insert_list_item("3. Проверка условия доступности данных: при отсутствии связи с носителем или сбое сенсора часов формируется сообщение об ошибке, и ветка анализа завершается со статусом «Отказ»")
insert_list_item("4. При успешном получении пакета телеметрии выполняется считывание индивидуальных медицинских норм из справочника MedicalNorm с учетом клинического анамнеза и возраста обследуемого")
insert_list_item("5. Вычислительный модуль производит расчет статистических отклонений и корреляционный анализ временного ряда")
insert_list_item("6. Ветвление по критерию наличия патологических признаков (SpO2 < 92% либо ЧСС > 120 уд/мин): при подтверждении аномалии генерируется критический алерт HealthAlert с высшим приоритетом и пуш-уведомлением лечащему врачу; в штатной ситуации формируется регулярный сводный отчет динамики витальных функций")
insert_list_item("7. Параллельные ветви объединяются на барьере синхронизации, после чего агрегированные данные и графики передаются на отображение в экранный интерфейс врача", is_last=True)

insert_p("Для детального моделирования динамического взаимодействия компонентов при выполнении лабораторных процедур разработан сценарий в проектной нотации BCE (Boundary-Control-Entity). На рисунке 2.6 представлена диаграмма последовательности операций валидации и сохранения результатов исследований.")

# Figure 2.6 - Sequence BCE Diagram (User uploaded image)
insert_figure("extracted_images/fig_sequence_bce.png", "2.6",
              "Диаграмма последовательности операций лабораторной верификации в нотации BCE", width=Inches(6.2))

insert_p("Диаграмма последовательности детально описывает 11 этапов обработки диагностических данных:")
insert_list_item("Шаг 1: Сотрудник лаборатории открывает форму ввода биохимического анализа на АРМ лаборанта (Граничный объект Boundary: LabEntryForm)")
insert_list_item("Шаг 2: Лаборант вносит измеренное числовое значение биомаркера и нажимает кнопку «Верифицировать и сохранить»")
insert_list_item("Шаг 3: Экранный интерфейс инкапсулирует введенные параметры в транспортный объект LabResultDTO")
insert_list_item("Шаг 4: Передача DTO на обработку в управляющий контроллер (Control: LabVerificationController)")
insert_list_item("Шаг 5: Контроллер выполняет синхронный запрос референсных терапевтических границ из справочника анализов (Entity: LabTestCatalog)")
insert_list_item("Шаг 6: Возврат допустимого диапазона значений (min, max) из справочника в контроллер")
insert_list_item("Шаг 7: Вызов внутреннего метода validateRange(val, norm) для выявления патологических отклонений")
insert_list_item("Шаг 8: Передача валидированного набора атрибутов в объект персистентности (Entity: LabResult)")
insert_list_item("Шаг 9: Вызов метода save() репозитория и фиксация транзакции (COMMIT) в реляционной СУБД PostgreSQL")
insert_list_item("Шаг 10: Формирование ответа об успешной фиксации данных от контроллера к пользовательскому интерфейсу")
insert_list_item("Шаг 11: Отображение подтверждающего статуса об успешной публикации анализа на экране лаборанта", is_last=True)
insert_p("Представленный комплекс проектных диаграмм и архитектурных спецификаций формирует законченную инженерную основу для непосредственной программной реализации АИС в СУБД PostgreSQL и серверной среде разработки.")

# ==================== ENSURE ALL BOOKMARKS & OUTLINE LEVELS IN CH3, CH4, CONCLUSION ====================
print("Ensuring clickable bookmarks and collapsible outline levels in downstream headings...")
downstream_headings = [
    ("3 РАЗРАБОТКА", "_Toc240312066", 0, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("3.1 Выбор", "_Toc240312067", 1, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("3.2 Реализация", "_Toc240312068", 1, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("3.3 Применение", "_Toc240312069", 1, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("3.4 Программная", "_Toc240312070", 1, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("4 РУКОВОДСТВО", "_Toc240312071", 0, Mm(12.5), WD_ALIGN_PARAGRAPH.LEFT),
    ("ЗАКЛЮЧЕНИЕ", "_Toc240312072", 0, Mm(0), WD_ALIGN_PARAGRAPH.CENTER),
    ("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "_Toc240312073", 0, Mm(0), WD_ALIGN_PARAGRAPH.CENTER),
    ("ПРИЛОЖЕНИЕ А", "_Toc240312074", 0, Mm(0), WD_ALIGN_PARAGRAPH.CENTER)
]

for kw, bm_name, lvl, indent_val, align_val in downstream_headings:
    found = False
    for p in doc.paragraphs:
        t = p.text.strip()
        if kw in t:
            # Set outline level for collapsible chevron in Word
            set_outline_level(p, lvl)
            p.alignment = align_val
            p.paragraph_format.first_line_indent = indent_val
            p.paragraph_format.left_indent = Mm(0)
            p.paragraph_format.keep_with_next = True
            
            # Check bookmark
            existing_bms = p._element.findall(f'.//{{{nsdecls("w")}}}bookmarkStart')
            has_bm = any(b.attrib.get(f'{{{nsdecls("w")}}}name') == bm_name for b in existing_bms)
            if not has_bm:
                add_bookmark(p, bm_name)
                print(f"Added bookmark {bm_name} & outline level {lvl} to: '{t[:40]}...'")
            else:
                print(f"Set outline level {lvl} for: '{t[:40]}...'")
            found = True
            break
    if not found:
        print(f"Warning: Heading for {kw} ({bm_name}) not found!")

# ==================== UPDATE TOC CACHED PAGE NUMBERS ====================
# Map exact page numbers corresponding to updated document length
toc_page_map = {
    "_Toc240312058": 6,   # Введение
    "_Toc240312059": 7,   # 1 Обзор исследуемой области
    "_Toc240312060": 7,   # 1.1 Описание предметной области (~3 стр: 7, 8, 9)
    "_Toc240312061": 10,  # 1.2 Анализ систем-аналогов (10, 11, 12)
    "_Toc240312062": 12,  # 1.3 Постановка задачи
    "_Toc240312063": 13,  # 2 Проектирование структуры
    "_Toc240312064": 13,  # 2.1 Проектирование базы данных
    "_Toc240312065": 17,  # 2.2 Проектирование приложения
    "_Toc240312066": 21,  # 3 Разработка
    "_Toc240312067": 21,  # 3.1
    "_Toc240312068": 21,  # 3.2
    "_Toc240312069": 21,  # 3.3
    "_Toc240312070": 21,  # 3.4
    "_Toc240312071": 22,  # 4 Руководство пользователя
    "_Toc240312072": 23,  # Заключение
    "_Toc240312073": 24,  # Список использованных источников
    "_Toc240312074": 25   # Приложение А
}

sdt_elem = body.find('.//' + qn('w:sdt'))
if sdt_elem is not None:
    print("Updating cached page numbers in Table of Contents (sdt)...")
    for p in sdt_elem.findall('.//' + qn('w:p')):
        hl = p.find('.//' + qn('w:hyperlink'))
        if hl is not None:
            anchor = hl.attrib.get(qn('w:anchor'), '')
            if anchor in toc_page_map:
                t_elements = hl.findall('.//' + qn('w:t'))
                if t_elements:
                    last_t = t_elements[-1]
                    old_num = last_t.text.strip() if last_t.text else ""
                    new_num = toc_page_map[anchor]
                    last_t.text = str(new_num)
                    print(f"TOC link {anchor}: page {old_num} -> {new_num}")

# ==================== SAVE TO ALL LOCATIONS ====================
save_paths = [
    ready_doc_path,
    target_doc_path,
    poyas_doc_path,
    root_doc_path
]

for sp in save_paths:
    try:
        print(f"Saving to {sp}...")
        doc.save(sp)
        print(f"Successfully saved to {sp}")
    except PermissionError:
        print(f"Notice: {sp} is locked. Skipping direct write.")
    except Exception as e:
        print(f"Error saving to {sp}: {e}")

# Sync to SUBD repo
if os.path.exists('SUBD'):
    print("Syncing updated docx and images to SUBD repo...")
    for sp in [target_doc_path, ready_doc_path, poyas_doc_path, root_doc_path]:
        subd_sp = os.path.join('SUBD', sp)
        if os.path.exists(sp):
            os.makedirs(os.path.dirname(subd_sp), exist_ok=True)
            shutil.copy2(sp, subd_sp)
            
    for img in ['fig_er_chen_clean.png', 'fig_relational_schema.png', 'fig_usecase_clean.png', 'fig_class_diagram.png', 'fig_activity_algorithm.png', 'fig_sequence_bce.png', 'site_apple_health.png', 'site_teladoc_health.png', 'site_infoclinica.png']:
        src_i = os.path.join('extracted_images', img)
        dst_i = os.path.join('SUBD/extracted_images', img)
        if os.path.exists(src_i):
            os.makedirs(os.path.dirname(dst_i), exist_ok=True)
            shutil.copy2(src_i, dst_i)

print("Document generation and synchronization completed successfully!")
