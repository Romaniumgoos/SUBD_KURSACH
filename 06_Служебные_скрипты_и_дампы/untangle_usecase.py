import html

class CleanUseCaseBuilder:
    def __init__(self):
        self.cells = []
        self.id_counter = 100

    def next_id(self, prefix="uc"):
        self.id_counter += 1
        return f"{prefix}_{self.id_counter}"

    def add_title(self, text, x=50, y=20, w=1500, h=60):
        cid = self.next_id("title")
        escaped = html.escape(text).replace("\n", "&lt;br&gt;")
        xml = f'''<mxCell id="{cid}" parent="1" style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;rounded=1;fillColor=#f8f9fa;strokeColor=#495057;strokeWidth=1.5;fontSize=16;fontColor=#212529;fontStyle=1;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_boundary(self, name, x, y, w, h):
        cid = self.next_id("boundary")
        escaped = html.escape(name)
        xml = f'''<mxCell id="{cid}" parent="1" style="shape=rect;html=1;verticalAlign=top;fontStyle=1;whiteSpace=wrap;align=center;fillColor=none;strokeColor=#475569;strokeWidth=2;dashed=0;fontSize=14;fontColor=#1e293b;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_actor(self, name, x, y, w=45, h=75, fill_color="#ffffff", stroke_color="#1e293b"):
        cid = self.next_id("act")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        xml = f'''<mxCell id="{cid}" parent="1" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=1.8;fontSize=12;fontStyle=1;fontColor=#0f172a;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_usecase(self, name, x, y, w=180, h=60, fill_color="#ffffff", stroke_color="#64748b", font_style=0):
        cid = self.next_id("case")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        if font_style == 1:
            escaped = f"&lt;b&gt;{escaped}&lt;/b&gt;"
        xml = f'''<mxCell id="{cid}" parent="1" style="ellipse;whiteSpace=wrap;html=1;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=1.5;fontSize=11;fontColor=#1e293b;align=center;verticalAlign=middle;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_association(self, source_id, target_id, stroke_color="#334155"):
        eid = self.next_id("assoc")
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{source_id}" target="{target_id}" style="endArrow=none;html=1;rounded=0;strokeWidth=1.5;strokeColor={stroke_color};">
  <mxGeometry relative="1" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return eid

    def add_generalization(self, child_id, parent_id, points=None):
        eid = self.next_id("gen")
        pts_xml = ""
        if points:
            pts_str = "".join([f'<mxPoint x="{p[0]}" y="{p[1]}" />' for p in points])
            pts_xml = f'<Array as="points">{pts_str}</Array>'
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{child_id}" target="{parent_id}" style="endArrow=block;endSize=14;endFill=0;html=1;rounded=0;strokeWidth=1.5;strokeColor=#1e293b;">
  <mxGeometry relative="1" as="geometry">{pts_xml}</mxGeometry>
</mxCell>'''
        self.cells.append(xml)
        return eid

    def add_relation(self, source_id, target_id, rel_type="extend", points=None):
        eid = self.next_id("rel")
        pts_xml = ""
        if points:
            pts_str = "".join([f'<mxPoint x="{p[0]}" y="{p[1]}" />' for p in points])
            pts_xml = f'<Array as="points">{pts_str}</Array>'
        # For extend: from extending usecase to base usecase (or per lab)
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{source_id}" target="{target_id}" style="dashed=1;endArrow=open;endSize=10;html=1;rounded=0;strokeWidth=1.3;strokeColor=#475569;fontSize=11;fontColor=#475569;labelBackgroundColor=#ffffff;" value="&amp;lt;&amp;lt;{rel_type}&amp;gt;&amp;gt;">
  <mxGeometry relative="1" as="geometry">{pts_xml}</mxGeometry>
</mxCell>'''
        self.cells.append(xml)
        return eid

    def build_xml(self, diagram_name="Диаграмма прецедентов (Распутанная)"):
        all_cells = "\n".join(self.cells)
        return f'''<mxfile host="app.diagrams.net" agent="Mozilla/5.0">
  <diagram name="{diagram_name}" id="clean_usecase_1">
    <mxGraphModel dx="1600" dy="1200" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="2000" pageHeight="1500" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
{all_cells}
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>'''

builder = CleanUseCaseBuilder()

# Заголовок
builder.add_title("ДИАГРАММА ПРЕЦЕДЕНТОВ (USE CASE DIAGRAM)\nИнформационная система интегрированной поликлиники (ЛР-3)", 60, 25, 1780, 55)

# Системная граница
builder.add_boundary("Информационная система поликлиники", 220, 100, 1460, 1340)

# ==========================================
# АКТЕРЫ (Разнесены по логическим позициям)
# ==========================================
# Базовый пользователь вверху по центру системной границы
act_base = builder.add_actor("Базовый\nпользователь", 930, 110, fill_color="#f1f5f9", stroke_color="#334155")

# Администратор слева вверху
act_admin = builder.add_actor("Администратор", 70, 250, fill_color="#dae8fc", stroke_color="#4a90e2")

# Врач слева в центре
act_doctor = builder.add_actor("Врач", 70, 600, fill_color="#d5e8d4", stroke_color="#82b366")

# Лаборант слева внизу
act_lab = builder.add_actor("Лаборант", 70, 1040, fill_color="#e1d5e7", stroke_color="#9673a6")

# Пациент справа в центре
act_patient = builder.add_actor("Пациент", 1750, 620, fill_color="#ffe6cc", stroke_color="#d79b00")

# Наследование актеров к Базовому
builder.add_generalization(act_admin, act_base, [(70, 145), (930, 145)])
builder.add_generalization(act_doctor, act_base, [(40, 640), (40, 135), (930, 135)])
builder.add_generalization(act_lab, act_base, [(30, 1080), (30, 125), (930, 125)])
builder.add_generalization(act_patient, act_base, [(1770, 145), (980, 145)])

# ==========================================
# 1. БАЗОВЫЕ ПРЕЦЕДЕНТЫ (Слой Базового пользователя)
# ==========================================
uc_auth = builder.add_usecase("Войти в аккаунт", 760, 200, 150, 55, fill_color="#f8fafc", stroke_color="#64748b", font_style=1)
uc_reg = builder.add_usecase("Зарегистрироваться", 930, 200, 150, 55, fill_color="#f8fafc", stroke_color="#64748b")
uc_logout = builder.add_usecase("Выйти из аккаунта", 1100, 200, 150, 55, fill_color="#f8fafc", stroke_color="#64748b")

builder.add_association(act_base, uc_auth)
builder.add_association(act_base, uc_reg)
builder.add_association(act_base, uc_logout)

# ==========================================
# 2. БЛОК АДМИНИСТРАТОРА (Слева сверху: y=250..460)
# ==========================================
# Базовый прецедент администратора
uc_admin_main = builder.add_usecase("Управлять аккаунтами\nпользователей", 280, 310, 180, 65, fill_color="#dae8fc", stroke_color="#4a90e2", font_style=1)
builder.add_association(act_admin, uc_admin_main, stroke_color="#2563eb")

# Дочерние extend прецеденты админа
uc_adm_view = builder.add_usecase("Просмотреть аккаунты\nпользователей", 530, 250, 175, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_add = builder.add_usecase("Добавить реальных\nлюдей в систему", 530, 310, 175, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_del = builder.add_usecase("Удалить аккаунт\nпользователя", 530, 370, 175, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_perm = builder.add_usecase("Редактировать права\nдоступа", 530, 430, 175, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_bind = builder.add_usecase("Редактировать привязку\nк врачу у пациента", 280, 430, 180, 55, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_upd = builder.add_usecase("Обновлять список\nзакрепленных пациентов", 280, 220, 180, 55, fill_color="#eff6ff", stroke_color="#93c5fd")

for c in [uc_adm_view, uc_adm_add, uc_adm_del, uc_adm_perm, uc_adm_bind, uc_adm_upd]:
    builder.add_relation(c, uc_admin_main, "extend")

# ==========================================
# 3. БЛОК ВРАЧА (Слева по центру: y=500..880)
# ==========================================
# 1) Управлять приемами
uc_doc_app = builder.add_usecase("Управлять приёмами", 280, 540, 175, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1)
builder.add_association(act_doctor, uc_doc_app, stroke_color="#16a34a")

uc_doc_exp = builder.add_usecase("Просмотреть ожидаемые\nприёмы", 520, 500, 170, 50, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_sugg = builder.add_usecase("Предложить пациенту\nпровести приём", 520, 560, 170, 50, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_resched = builder.add_usecase("Перенести приём на\nдругую дату", 520, 620, 170, 50, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_canc = builder.add_usecase("Отменить приём", 520, 680, 160, 50, fill_color="#f0fdf4", stroke_color="#86efac")

for c in [uc_doc_exp, uc_doc_sugg, uc_doc_resched, uc_doc_canc]:
    builder.add_relation(c, uc_doc_app, "extend")

# 2) Просмотреть историю пациента
uc_doc_hist = builder.add_usecase("Просмотреть историю\nпациента", 280, 750, 175, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1)
builder.add_association(act_doctor, uc_doc_hist, stroke_color="#16a34a")

uc_doc_dyn = builder.add_usecase("Проанализировать историю\nи динамику показателей", 520, 750, 185, 55, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_warn = builder.add_usecase("Просмотреть уведомление\nо среднем риске", 520, 815, 185, 50, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_edit_hist = builder.add_usecase("Редактировать историю\nпациента", 520, 875, 185, 50, fill_color="#f0fdf4", stroke_color="#86efac")

for c in [uc_doc_dyn, uc_doc_warn, uc_doc_edit_hist]:
    builder.add_relation(c, uc_doc_hist, "extend")

# 3) Сформировать медицинское решение
uc_doc_dec = builder.add_usecase("Сформировать медицинское\nрешение", 280, 910, 180, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1)
builder.add_association(act_doctor, uc_doc_dec, stroke_color="#16a34a")

uc_doc_rec = builder.add_usecase("Отправить электронную\nрекомендацию", 520, 940, 185, 50, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_dir = builder.add_usecase("Дать направление\nпациенту", 520, 1000, 185, 50, fill_color="#f0fdf4", stroke_color="#86efac")

builder.add_relation(uc_doc_rec, uc_doc_dec, "extend")
builder.add_relation(uc_doc_dir, uc_doc_dec, "extend")

# ==========================================
# 4. БЛОК ЛАБОРАНТА (Слева снизу: y=1050..1360)
# ==========================================
uc_lab_main = builder.add_usecase("Работать с анализами", 280, 1140, 175, 60, fill_color="#e1d5e7", stroke_color="#9673a6", font_style=1)
builder.add_association(act_lab, uc_lab_main, stroke_color="#7c3aed")

uc_lab_check = builder.add_usecase("Проверить корректность\nотображения файла", 520, 1070, 180, 50, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_fix = builder.add_usecase("Исправить техническую\nопечатку", 520, 1130, 180, 50, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_del = builder.add_usecase("Удалить результат\nпри браке", 520, 1190, 180, 50, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_list = builder.add_usecase("Просмотреть список\nзагруженных результатов", 520, 1250, 180, 50, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_upload = builder.add_usecase("Загрузить результаты\nв модуль", 520, 1310, 180, 50, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_rep = builder.add_usecase("Сформировать отчёт\nо биоматериалах", 280, 1260, 175, 60, fill_color="#faf5ff", stroke_color="#c084fc")

for c in [uc_lab_check, uc_lab_fix, uc_lab_del, uc_lab_list, uc_lab_upload, uc_lab_rep]:
    builder.add_relation(c, uc_lab_main, "extend")

builder.add_relation(uc_lab_rep, uc_lab_upload, "include")
builder.add_relation(uc_lab_check, uc_lab_rep, "include")

# ==========================================
# 5. БЛОК ПАЦИЕНТА (Справа: y=280..1360)
# ==========================================
# 1) Настроить устройство
uc_pat_dev = builder.add_usecase("Настроить устройство под\nнормальные показатели", 1430, 310, 190, 60, fill_color="#ffe6cc", stroke_color="#d79b00")
builder.add_association(act_patient, uc_pat_dev, stroke_color="#d97706")

# 2) Просмотреть показатели вместе с историей
uc_pat_hist = builder.add_usecase("Просмотреть показатели\nвместе с историей", 1430, 390, 190, 60, fill_color="#ffe6cc", stroke_color="#d79b00")
builder.add_association(act_patient, uc_pat_hist, stroke_color="#d97706")

# 3) Управлять своими записями
uc_pat_app = builder.add_usecase("Управлять своими\nзаписями", 1430, 540, 190, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1)
builder.add_association(act_patient, uc_pat_app, stroke_color="#d97706")

uc_pat_conf = builder.add_usecase("Выбрать и подтвердить\nзапись", 1180, 480, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_cancel = builder.add_usecase("Отменить запись", 1180, 540, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_view_app = builder.add_usecase("Просмотреть записи", 1180, 600, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_resched = builder.add_usecase("Согласиться на перенос/\nотмену приёма", 1180, 660, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")

for c in [uc_pat_conf, uc_pat_cancel, uc_pat_view_app, uc_pat_resched]:
    builder.add_relation(c, uc_pat_app, "extend")

# 4) Обработать входящие уведомления
uc_pat_notif = builder.add_usecase("Обработать входящие\nуведомления", 1430, 770, 190, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1)
builder.add_association(act_patient, uc_pat_notif, stroke_color="#d97706")

uc_pat_ai = builder.add_usecase("Ознакомиться с ИИ\nрекомендациями", 1180, 730, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_crit = builder.add_usecase("Подтвердить критическое\nсостояние", 1180, 790, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_fail = builder.add_usecase("Получить уведомление\nо неудачной пробе", 1180, 850, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")

for c in [uc_pat_ai, uc_pat_crit, uc_pat_fail]:
    builder.add_relation(c, uc_pat_notif, "extend")

# 5) Ознакомиться с мед. документами от врача
uc_pat_docs = builder.add_usecase("Ознакомиться с мед.\nдокументами от врача", 1430, 980, 190, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1)
builder.add_association(act_patient, uc_pat_docs, stroke_color="#d97706")

uc_pat_get_rec = builder.add_usecase("Получить электронную\nрекомендацию", 1180, 940, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_get_dir = builder.add_usecase("Просмотреть выписанное\nнаправление", 1180, 1000, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_tests = builder.add_usecase("Сдать анализы", 1180, 1060, 175, 50, fill_color="#fffbeb", stroke_color="#fcd34d")

builder.add_relation(uc_pat_get_rec, uc_pat_docs, "extend")
builder.add_relation(uc_pat_get_dir, uc_pat_docs, "extend")
builder.add_relation(uc_pat_tests, uc_pat_docs, "extend")

# Взаимосвязь בין формированием отчета о биоматериалах и сдачей анализов
builder.add_relation(uc_lab_rep, uc_pat_tests, "include", [(280, 1370), (1050, 1370), (1260, 1120)])

final_xml = builder.build_xml()
target_file = r"c:\Users\leshk\OneDrive\Рабочий стол\BSUIR\projects\tppo_project\UseCase_diagram_unentangled.drawio"
with open(target_file, "w", encoding="utf-8") as f:
    f.write(final_xml)

print("Saved UseCase_diagram_unentangled.drawio successfully!")
