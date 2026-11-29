import html

class ChenDiagramBuilder:
    def __init__(self):
        self.cells = []
        self.counter = 100

    def next_id(self, prefix="elem"):
        self.counter += 1
        return f"{prefix}_{self.counter}"

    def add_title(self, text, x=50, y=20, w=1700, h=60):
        cid = self.next_id("title")
        escaped = html.escape(text).replace("\n", "&lt;br&gt;")
        xml = f'''<mxCell id="{cid}" parent="1" style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=1;fillColor=#f8f9fa;strokeColor=#495057;strokeWidth=2;fontSize=17;fontColor=#212529;fontStyle=1;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_legend(self, x=50, y=95, w=1700, h=45):
        cid = self.next_id("legend")
        text = "АЦИКЛИЧЕСКАЯ МОДЕЛЬ (БЕЗ ЦИКЛОВ): • Одинарный прямоугольник — независимая сущность • Двойной прямоугольник — зависимая сущность • Ромб — связь • Овал — атрибут (подчеркнутый — первичный ключ [PK]) • 1 : 1, 1 : N, M : N — кардинальность • Все паразитные циклы между Пациентом, Врачом, Нормами и Тревогами устранены"
        escaped = html.escape(text)
        xml = f'''<mxCell id="{cid}" parent="1" style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=1;fillColor=#ffffff;strokeColor=#ced4da;strokeWidth=1;fontSize=11;fontColor=#495057;spacing=6;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_entity(self, name, x, y, w=200, h=55, is_weak=False, fill_color="#dae8fc", stroke_color="#4a90e2"):
        cid = self.next_id("ent")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        if is_weak:
            style = f"shape=ext;double=1;whiteSpace=wrap;html=1;align=center;verticalAlign=middle;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=2;fontSize=12;fontColor=#1f2937;fontStyle=1;"
        else:
            style = f"rounded=0;whiteSpace=wrap;html=1;align=center;verticalAlign=middle;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=2;fontSize=12;fontColor=#1f2937;fontStyle=1;"
        xml = f'''<mxCell id="{cid}" parent="1" style="{style}" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_relationship(self, name, x, y, w=140, h=60, is_identifying=False, fill_color="#ffe6cc", stroke_color="#d79b00"):
        cid = self.next_id("rel")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        if is_identifying:
            style = f"shape=rhombus;double=1;html=1;align=center;verticalAlign=middle;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=2;fontSize=11;fontColor=#374151;fontStyle=1;"
        else:
            style = f"shape=rhombus;html=1;align=center;verticalAlign=middle;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=2;fontSize=11;fontColor=#374151;fontStyle=1;"
        xml = f'''<mxCell id="{cid}" parent="1" style="{style}" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_attribute(self, name, x, y, w=130, h=36, is_key=False):
        cid = self.next_id("attr")
        escaped = html.escape(name)
        if is_key:
            escaped = f"&lt;u&gt;&lt;b&gt;{escaped}&lt;/b&gt;&lt;/u&gt;"
        style = "ellipse;whiteSpace=wrap;html=1;align=center;verticalAlign=middle;fillColor=#ffffff;strokeColor=#64748b;strokeWidth=1.2;fontSize=10;fontColor=#1e293b;"
        xml = f'''<mxCell id="{cid}" parent="1" style="{style}" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def connect(self, src_id, tgt_id, label=""):
        eid = self.next_id("edge")
        lbl_escaped = html.escape(label)
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{src_id}" target="{tgt_id}" style="endArrow=none;html=1;rounded=0;strokeWidth=1.4;strokeColor=#334155;fontSize=12;fontStyle=1;fontColor=#0f172a;labelBackgroundColor=#ffffff;" value="{lbl_escaped}">
  <mxGeometry relative="1" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return eid

    def build_xml(self):
        all_cells = "\n".join(self.cells)
        return f'''<mxfile host="app.diagrams.net" agent="Mozilla/5.0">
  <diagram name="Ациклическая ER-диаграмма (Чен)" id="acyclic_chen_er">
    <mxGraphModel dx="2200" dy="1800" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="2400" pageHeight="1800" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
{all_cells}
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>'''

builder = ChenDiagramBuilder()

# Заголовок и Легенда
builder.add_title("КОНЦЕПТУАЛЬНАЯ МОДЕЛЬ БАЗЫ ДАННЫХ (НОТАЦИЯ ПИТЕРА ЧЕНА)\nИнформационная система поликлиники и телеметрии — Ациклическая структура (без замкнутых контуров)", 100, 20, 2000, 60)
builder.add_legend(100, 95, 2000, 45)

# ==============================================================
# 1. ВЕРХНИЙ УРОВЕНЬ: ПОЛЬЗОВАТЕЛЬ (USER) И ПРОФИЛИ РОЛЕЙ
# ==============================================================
# Сущность ПОЛЬЗОВАТЕЛЬ (по центру вверху)
ent_user = builder.add_entity("ПОЛЬЗОВАТЕЛЬ\n(USER)", 980, 180, 210, 55, is_weak=False, fill_color="#dae8fc", stroke_color="#4a90e2")

# Атрибуты пользователя
u_pk = builder.add_attribute("id_пользователя", 770, 150, 130, 34, is_key=True)
u_log = builder.add_attribute("логин", 770, 190, 130, 34)
u_pwd = builder.add_attribute("пароль_хэш", 770, 230, 130, 34)
u_em = builder.add_attribute("email", 1250, 150, 130, 34)
u_ph = builder.add_attribute("телефон", 1250, 190, 130, 34)
u_rl = builder.add_attribute("роль", 1250, 230, 130, 34)
u_dt = builder.add_attribute("дата_создания", 980, 260, 130, 34)

for a in [u_pk, u_log, u_pwd, u_em, u_ph, u_rl, u_dt]:
    builder.connect(ent_user, a)

# Роли-наследники (1:1 профили)
# Врач (слева вверху), Пациент (в центре), Лаборант (справа вверху)
rel_u_doc = builder.add_relationship("Является\n(профиль)", 550, 310, 120, 50, is_identifying=True)
rel_u_pat = builder.add_relationship("Является\n(профиль)", 1025, 330, 120, 50, is_identifying=True)
rel_u_lab = builder.add_relationship("Является\n(профиль)", 1600, 310, 120, 50, is_identifying=True)

builder.connect(ent_user, rel_u_doc, "1")
builder.connect(ent_user, rel_u_pat, "1")
builder.connect(ent_user, rel_u_lab, "1")

# ==============================================================
# 2. СУЩНОСТИ РОЛЕЙ: ВРАЧ, ПАЦИЕНТ, СОТРУДНИК ЛАБОРАТОРИИ
# ==============================================================
# ВРАЧ (слева: x=490, y=410)
ent_doc = builder.add_entity("ВРАЧ\n(DOCTOR)", 505, 410, 210, 55, is_weak=True, fill_color="#d5e8d4", stroke_color="#82b366")
builder.connect(rel_u_doc, ent_doc, "1")

d_pk = builder.add_attribute("id_врача", 310, 370, 130, 34, is_key=True)
d_fn = builder.add_attribute("имя", 310, 410, 130, 34)
d_ln = builder.add_attribute("фамилия", 310, 450, 130, 34)
d_sp = builder.add_attribute("специализация", 310, 490, 130, 34)
d_lic = builder.add_attribute("номер_лицензии", 505, 490, 130, 34)
d_hd = builder.add_attribute("дата_найма", 650, 490, 130, 34)

for a in [d_pk, d_fn, d_ln, d_sp, d_lic, d_hd]:
    builder.connect(ent_doc, a)

# ПАЦИЕНТ (по центру: x=980, y=440)
ent_pat = builder.add_entity("ПАЦИЕНТ\n(PATIENT)", 980, 440, 210, 55, is_weak=True, fill_color="#d5e8d4", stroke_color="#82b366")
builder.connect(rel_u_pat, ent_pat, "1")

p_pk = builder.add_attribute("id_пациента", 790, 420, 130, 34, is_key=True)
p_card = builder.add_attribute("номер_медкарты", 790, 460, 130, 34)
p_fn = builder.add_attribute("имя", 790, 500, 130, 34)
p_ln = builder.add_attribute("фамилия", 920, 520, 130, 34)
p_mn = builder.add_attribute("отчество", 1060, 520, 130, 34)
p_bd = builder.add_attribute("дата_рождения", 1210, 500, 130, 34)
p_addr = builder.add_attribute("адрес", 1210, 460, 130, 34)

for a in [p_pk, p_card, p_fn, p_ln, p_mn, p_bd, p_addr]:
    builder.connect(ent_pat, a)

# СОТРУДНИК ЛАБОРАТОРИИ (справа: x=1550, y=410)
ent_lab = builder.add_entity("СОТРУДНИК ЛАБ.\n(LAB_TECHNICIAN)", 1555, 410, 210, 55, is_weak=True, fill_color="#d5e8d4", stroke_color="#82b366")
builder.connect(rel_u_lab, ent_lab, "1")

l_pk = builder.add_attribute("id_лаборанта", 1810, 370, 130, 34, is_key=True)
l_fn = builder.add_attribute("имя", 1810, 410, 130, 34)
l_ln = builder.add_attribute("фамилия", 1810, 450, 130, 34)
l_pos = builder.add_attribute("должность", 1810, 490, 130, 34)

for a in [l_pk, l_fn, l_ln, l_pos]:
    builder.connect(ent_lab, a)

# ==============================================================
# 3. ВЗАИМОСВЯЗЬ ВРАЧ - ПАЦИЕНТ: ПРИЁМЫ (ЕДИНСТВЕННАЯ СВЯЗЬ, БЕЗ 2-ЦИКЛА)
# ==============================================================
# Ромб «Записывается на приём» (M:N связь со своими атрибутами приема)
# ВНИМАНИЕ: Дублирующая связь «Прикреплен к врачу» УСТРАНЕНА, чтобы ликвидировать цикл между врачом и пациентом!
rel_app = builder.add_relationship("Записывается\nна приём", 760, 380, 140, 60, is_identifying=False)
builder.connect(ent_pat, rel_app, "M")
builder.connect(rel_app, ent_doc, "N")

app_dt = builder.add_attribute("дата_время_приема", 710, 310, 135, 34)
app_st = builder.add_attribute("статус_приема", 855, 310, 120, 34)
app_nt = builder.add_attribute("жалобы_заметки", 765, 270, 130, 34)

for a in [app_dt, app_st, app_nt]:
    builder.connect(rel_app, a)

# ==============================================================
# 4. ВЕТКА ЛАБОРАТОРНЫХ АНАЛИЗОВ (ЗВЕЗДООБРАЗНАЯ, БЕЗ ЦИКЛОВ)
# ==============================================================
# СПРАВОЧНИК АНАЛИЗОВ (справа внизу)
ent_cat = builder.add_entity("СПРАВОЧНИК АНАЛИЗОВ\n(LAB_TEST_CATALOG)", 1880, 670, 210, 55, is_weak=False, fill_color="#fff2cc", stroke_color="#d6b656")

c_pk = builder.add_attribute("id_теста", 1720, 670, 120, 34, is_key=True)
c_cd = builder.add_attribute("код_анализа", 1720, 715, 120, 34)
c_nm = builder.add_attribute("наименование", 1720, 760, 120, 34)
c_cat = builder.add_attribute("категория", 1880, 755, 120, 34)
c_un = builder.add_attribute("ед_измерения", 2010, 755, 120, 34)
c_ref = builder.add_attribute("референс_нормы", 2110, 715, 130, 34)

for a in [c_pk, c_cd, c_nm, c_cat, c_un, c_ref]:
    builder.connect(ent_cat, a)

# РЕЗУЛЬТАТ АНАЛИЗА
ent_res = builder.add_entity("РЕЗУЛЬТАТ АНАЛИЗА\n(LAB_RESULT)", 1555, 670, 210, 55, is_weak=True, fill_color="#ffe6cc", stroke_color="#d79b00")

r_pk = builder.add_attribute("id_результата", 1380, 640, 120, 34, is_key=True)
r_nv = builder.add_attribute("числовое_знач", 1380, 680, 120, 34)
r_tv = builder.add_attribute("текстовое_знач", 1380, 720, 120, 34)
r_st = builder.add_attribute("статус_готовности", 1430, 765, 130, 34)
r_ds = builder.add_attribute("дата_забора", 1575, 765, 120, 34)
r_dp = builder.add_attribute("дата_публикации", 1575, 810, 130, 34)

for a in [r_pk, r_nv, r_tv, r_st, r_ds, r_dp]:
    builder.connect(ent_res, a)

# Связи к РЕЗУЛЬТАТУ АНАЛИЗА:
# 1) Пациент сдаёт анализ (1 : N)
rel_p_res = builder.add_relationship("Сдаёт / Имеет", 1340, 520, 130, 50, is_identifying=True)
builder.connect(ent_pat, rel_p_res, "1")
builder.connect(rel_p_res, ent_res, "N")

# 2) Справочник определяет вид анализа (1 : N)
rel_c_res = builder.add_relationship("Определяет вид", 1800, 610, 130, 50, is_identifying=False)
builder.connect(ent_cat, rel_c_res, "1")
builder.connect(rel_c_res, ent_res, "N")

# 3) Лаборант вносит результат (1 : N)
rel_l_res = builder.add_relationship("Вносит в систему", 1600, 520, 130, 50, is_identifying=False)
builder.connect(ent_lab, rel_l_res, "1")
builder.connect(rel_l_res, ent_res, "N")

# ==============================================================
# 5. ВЕТКА IoT-ТЕЛЕМЕТРИИ, НОРМ И АНОМАЛИЙ (СТРОГО ЛИНЕЙНО, БЕЗ ЦИКЛОВ)
# ==============================================================
# СУЩНОСТЬ: ТЕЛЕМЕТРИЯ IoT (порождается Пациентом)
ent_iot = builder.add_entity("ТЕЛЕМЕТРИЯ IoT\n(IOT_LOG)", 980, 760, 210, 55, is_weak=True, fill_color="#f8cecc", stroke_color="#b85450")

# Связь: Пациент передает телеметрию (1 : N)
rel_p_iot = builder.add_relationship("Передает\nпоказания", 1025, 640, 120, 55, is_identifying=True)
builder.connect(ent_pat, rel_p_iot, "1")
builder.connect(rel_p_iot, ent_iot, "N")

iot_pk = builder.add_attribute("id_лога", 790, 730, 120, 34, is_key=True)
iot_dev = builder.add_attribute("id_устройства", 790, 770, 120, 34)
iot_hr = builder.add_attribute("пульс_уд_мин", 790, 810, 120, 34)
iot_sp = builder.add_attribute("сатурация_spo2", 790, 850, 120, 34)
iot_tm = builder.add_attribute("время_записи", 930, 840, 120, 34)
iot_ts = builder.add_attribute("время_сервера", 1070, 840, 120, 34)

for a in [iot_pk, iot_dev, iot_hr, iot_sp, iot_tm, iot_ts]:
    builder.connect(ent_iot, a)

# СУЩНОСТЬ: МЕД. НОРМЫ (СПРАВОЧНИК КЛИНИЧЕСКИХ ПОРОГОВ)
# ВНИМАНИЕ: Нормы нормируют измерения IoT, не создавая циклов с Пациентом и Врачом!
ent_thr = builder.add_entity("МЕД. НОРМЫ\n(THRESHOLDS)", 505, 760, 210, 55, is_weak=False, fill_color="#fff2cc", stroke_color="#d6b656")

thr_pk = builder.add_attribute("id_нормы", 320, 715, 120, 34, is_key=True)
thr_cd = builder.add_attribute("код_параметра", 320, 755, 120, 34)
thr_min = builder.add_attribute("мин_порог", 320, 795, 120, 34)
thr_max = builder.add_attribute("макс_порог", 320, 835, 120, 34)
thr_desc = builder.add_attribute("наименование", 505, 840, 120, 34)

for a in [thr_pk, thr_cd, thr_min, thr_max, thr_desc]:
    builder.connect(ent_thr, a)

# Связь: Мед. нормы определяют допустимые диапазоны для телеметрии (1 : N)
rel_thr_iot = builder.add_relationship("Нормирует\nпоказатели", 755, 760, 140, 55, is_identifying=False)
builder.connect(ent_thr, rel_thr_iot, "1")
builder.connect(rel_thr_iot, ent_iot, "N")

# СУЩНОСТЬ: ОПОВЕЩЕНИЯ (ALERTS)
# ВНИМАНИЕ: Оповещение порождается конкретным аномальным логом телеметрии!
# Прямые связи к Врачу и Пациенту устранены, так как они выводятся через лог -> пациент -> приём.
ent_alt = builder.add_entity("ОПОВЕЩЕНИЯ\n(ALERTS)", 980, 1020, 210, 55, is_weak=True, fill_color="#f8cecc", stroke_color="#b85450")

alt_pk = builder.add_attribute("id_оповещения", 770, 990, 125, 34, is_key=True)
alt_sev = builder.add_attribute("уровень_важности", 770, 1030, 125, 34)
alt_txt = builder.add_attribute("текст_тревоги", 770, 1070, 125, 34)
alt_tm = builder.add_attribute("время_события", 1230, 990, 125, 34)
alt_cd = builder.add_attribute("код_нарушения", 1230, 1030, 125, 34)
alt_st = builder.add_attribute("статус_просмотра", 1230, 1070, 125, 34)

for a in [alt_pk, alt_sev, alt_txt, alt_tm, alt_cd, alt_st]:
    builder.connect(ent_alt, a)

# Связь: Телеметрия порождает оповещение при аномалии (1 : N)
rel_iot_alt = builder.add_relationship("Порождает\nтревогу", 1015, 905, 140, 55, is_identifying=True)
builder.connect(ent_iot, rel_iot_alt, "1")
builder.connect(rel_iot_alt, ent_alt, "N")

xml_result = builder.build_xml()
with open("ER_Chen_notation_polyclinic.drawio", "w", encoding="utf-8") as f:
    f.write(xml_result)

print("Saved acyclic ER_Chen_notation_polyclinic.drawio successfully!")
