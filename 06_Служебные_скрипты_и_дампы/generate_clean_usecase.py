import html

class UseCaseDiagramGenerator:
    def __init__(self):
        self.cells = []
        self.counter = 100

    def next_id(self, prefix="elem"):
        self.counter += 1
        return f"{prefix}_{self.counter}"

    def add_boundary(self, name, x, y, w, h):
        cid = self.next_id("boundary")
        escaped = html.escape(name)
        xml = f'''<mxCell id="{cid}" parent="1" style="shape=rect;html=1;verticalAlign=top;fontStyle=1;whiteSpace=wrap;align=center;fillColor=#fafbfc;strokeColor=#475569;strokeWidth=2;dashed=1;fontSize=16;fontColor=#1e293b;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_actor(self, name, x, y, w=45, h=80, fill_color="#ffffff", stroke_color="#1e293b"):
        cid = self.next_id("actor")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        xml = f'''<mxCell id="{cid}" parent="1" style="shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor={fill_color};strokeColor={stroke_color};strokeWidth=1.8;fontSize=13;fontStyle=1;fontColor=#0f172a;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_usecase(self, name, x, y, w=180, h=55, fill_color="#ffffff", stroke_color="#64748b", font_style=0, stroke_width=1.5):
        cid = self.next_id("uc")
        escaped = html.escape(name).replace("\n", "&lt;br&gt;")
        if font_style == 1:
            escaped = f"&lt;b&gt;{escaped}&lt;/b&gt;"
        xml = f'''<mxCell id="{cid}" parent="1" style="ellipse;whiteSpace=wrap;html=1;fillColor={fill_color};strokeColor={stroke_color};strokeWidth={stroke_width};fontSize=11;fontColor=#1e293b;align=center;verticalAlign=middle;" value="{escaped}" vertex="1">
  <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" />
</mxCell>'''
        self.cells.append(xml)
        return cid

    def add_association(self, source_id, target_id, stroke_color="#334155", stroke_width=1.5):
        eid = self.next_id("assoc")
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{source_id}" target="{target_id}" style="endArrow=none;html=1;rounded=0;strokeWidth={stroke_width};strokeColor={stroke_color};">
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
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{child_id}" target="{parent_id}" style="endArrow=block;endSize=14;endFill=0;html=1;rounded=0;strokeWidth=1.6;strokeColor=#1e293b;">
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
        xml = f'''<mxCell id="{eid}" edge="1" parent="1" source="{source_id}" target="{target_id}" style="dashed=1;endArrow=open;endSize=10;html=1;rounded=0;strokeWidth=1.3;strokeColor=#475569;fontSize=11;fontColor=#334155;labelBackgroundColor=#ffffff;" value="&amp;lt;&amp;lt;{rel_type}&amp;gt;&amp;gt;">
  <mxGeometry relative="1" as="geometry">{pts_xml}</mxGeometry>
</mxCell>'''
        self.cells.append(xml)
        return eid

    def build_xml(self, diagram_name="Диаграмма прецедентов (ЛР-3 Распутанная)"):
        all_cells = "\n".join(self.cells)
        return f'''<mxfile host="app.diagrams.net" agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36" version="29.6.5">
  <diagram name="{diagram_name}" id="clean_usecase_diag">
    <mxGraphModel dx="2000" dy="1600" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="2100" pageHeight="1650" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
{all_cells}
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>'''

gen = UseCaseDiagramGenerator()

# 1. СИСТЕМНАЯ ГРАНИЦА
gen.add_boundary("Информационная система поликлиники", 230, 130, 1540, 1420)

# ==========================================
# 2. АКТЕРЫ
# ==========================================
# Пользователь (Базовый) сверху по центру
act_base = gen.add_actor("Пользователь\n(Базовый)", 980, 25, fill_color="#f1f5f9", stroke_color="#334155")

# Администратор слева вверху
act_admin = gen.add_actor("Администратор", 70, 310, fill_color="#dae8fc", stroke_color="#6c8ebf")

# Врач слева в центре
act_doctor = gen.add_actor("Врач", 70, 750, fill_color="#d5e8d4", stroke_color="#82b366")

# Лаборант слева внизу
act_lab = gen.add_actor("Лаборант", 70, 1220, fill_color="#e1d5e7", stroke_color="#9673a6")

# Пациент справа в центре
act_patient = gen.add_actor("Пациент", 1850, 680, fill_color="#ffe6cc", stroke_color="#d79b00")

# Отношения наследования (Generalization) актеров к Пользователю (Базовому) с обходом
gen.add_generalization(act_admin, act_base, [(92, 95), (960, 95)])
gen.add_generalization(act_doctor, act_base, [(40, 790), (40, 75), (980, 75)])
gen.add_generalization(act_lab, act_base, [(20, 1260), (20, 55), (1000, 55)])
gen.add_generalization(act_patient, act_base, [(1872, 75), (1040, 75)])

# ==========================================
# 3. БАЗОВЫЕ ПРЕЦЕДЕНТЫ (доступны всем пользователям)
# ==========================================
uc_reg = gen.add_usecase("Зарегистрироваться", 760, 175, 170, 55, fill_color="#f8fafc", stroke_color="#64748b")
uc_auth = gen.add_usecase("Войти в аккаунт", 945, 175, 170, 55, fill_color="#f8fafc", stroke_color="#475569", stroke_width=2)
uc_logout = gen.add_usecase("Выйти из аккаунта", 1130, 175, 170, 55, fill_color="#f8fafc", stroke_color="#64748b")

gen.add_association(act_base, uc_reg)
gen.add_association(act_base, uc_auth)
gen.add_association(act_base, uc_logout)

# ==========================================
# 4. БЛОК АДМИНИСТРАТОРА (Слева сверху: y=240..580)
# ==========================================
uc_adm_main = gen.add_usecase("Управлять аккаунтами\nпользователей", 280, 360, 185, 65, fill_color="#dae8fc", stroke_color="#6c8ebf", font_style=1, stroke_width=2)
gen.add_association(act_admin, uc_adm_main, stroke_color="#2563eb", stroke_width=1.8)

uc_adm_view = gen.add_usecase("Просмотреть аккаунты\nпользователей", 520, 240, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_add = gen.add_usecase("Добавить реальных\nлюдей в систему", 520, 300, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_del = gen.add_usecase("Удалить аккаунт\nпользователя", 520, 360, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_perm = gen.add_usecase("Редактировать права\nдоступа", 520, 420, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_bind = gen.add_usecase("Редактировать привязку\nк врачу у пациента", 520, 480, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")
uc_adm_upd = gen.add_usecase("Обновлять список\nзакрепленных пациентов", 520, 540, 180, 50, fill_color="#eff6ff", stroke_color="#93c5fd")

for c in [uc_adm_view, uc_adm_add, uc_adm_del, uc_adm_perm, uc_adm_bind, uc_adm_upd]:
    gen.add_relation(c, uc_adm_main, "extend")

# ==========================================
# 5. БЛОК ВРАЧА (Слева по центру: y=600..1060)
# ==========================================
# 1) Управлять приёмами
uc_doc_app = gen.add_usecase("Управлять приёмами", 280, 660, 180, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1, stroke_width=2)
gen.add_association(act_doctor, uc_doc_app, stroke_color="#16a34a", stroke_width=1.8)

uc_doc_exp = gen.add_usecase("Просмотреть ожидаемые\nприёмы", 520, 600, 180, 45, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_sugg = gen.add_usecase("Предложить пациенту\nпровести приём", 520, 650, 180, 45, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_resched = gen.add_usecase("Перенести приём на\nдругую дату", 520, 700, 180, 45, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_canc = gen.add_usecase("Отменить приём", 520, 750, 180, 45, fill_color="#f0fdf4", stroke_color="#86efac")

for c in [uc_doc_exp, uc_doc_sugg, uc_doc_resched, uc_doc_canc]:
    gen.add_relation(c, uc_doc_app, "extend")

# 2) Просмотреть историю пациента
uc_doc_hist = gen.add_usecase("Просмотреть историю\nпациента", 280, 830, 180, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1, stroke_width=2)
gen.add_association(act_doctor, uc_doc_hist, stroke_color="#16a34a", stroke_width=1.8)

uc_doc_dyn = gen.add_usecase("Проанализировать историю\nи динамику показателей", 520, 810, 185, 48, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_warn = gen.add_usecase("Просмотреть уведомление\nо среднем риске", 520, 865, 185, 45, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_edit_hist = gen.add_usecase("Редактировать историю\nпациента", 520, 915, 185, 45, fill_color="#f0fdf4", stroke_color="#86efac")

for c in [uc_doc_dyn, uc_doc_warn, uc_doc_edit_hist]:
    gen.add_relation(c, uc_doc_hist, "extend")

# 3) Сформировать медицинское решение
uc_doc_dec = gen.add_usecase("Сформировать медицинское\nрешение", 280, 990, 180, 60, fill_color="#d5e8d4", stroke_color="#82b366", font_style=1, stroke_width=2)
gen.add_association(act_doctor, uc_doc_dec, stroke_color="#16a34a", stroke_width=1.8)

uc_doc_rec = gen.add_usecase("Отправить электронную\nрекомендацию", 520, 975, 185, 45, fill_color="#f0fdf4", stroke_color="#86efac")
uc_doc_dir = gen.add_usecase("Дать направление\nпациенту", 520, 1025, 185, 45, fill_color="#f0fdf4", stroke_color="#86efac")

gen.add_relation(uc_doc_rec, uc_doc_dec, "extend")
gen.add_relation(uc_doc_dir, uc_doc_dec, "extend")

# ==========================================
# 6. БЛОК ЛАБОРАНТА (Слева снизу: y=1100..1420)
# ==========================================
uc_lab_main = gen.add_usecase("Работать с анализами", 280, 1180, 180, 60, fill_color="#e1d5e7", stroke_color="#9673a6", font_style=1, stroke_width=2)
gen.add_association(act_lab, uc_lab_main, stroke_color="#7c3aed", stroke_width=1.8)

uc_lab_upload = gen.add_usecase("Загрузить результаты в\nаналитический модуль", 520, 1100, 185, 48, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_check = gen.add_usecase("Проверить корректность\nотображения загруженного файла", 520, 1155, 185, 48, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_fix = gen.add_usecase("Исправить техническую\nопечатку", 520, 1210, 185, 45, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_del = gen.add_usecase("Удалить результат\nпри браке", 520, 1260, 185, 45, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_list = gen.add_usecase("Просмотреть список\nзагруженных результатов", 520, 1310, 185, 45, fill_color="#faf5ff", stroke_color="#c084fc")
uc_lab_rep = gen.add_usecase("Сформировать отчёт о\nбиоматериалах", 280, 1320, 180, 60, fill_color="#f3e8ff", stroke_color="#9673a6")

for c in [uc_lab_upload, uc_lab_check, uc_lab_fix, uc_lab_del, uc_lab_list, uc_lab_rep]:
    gen.add_relation(c, uc_lab_main, "extend")

# include relationships лаборанта
gen.add_relation(uc_lab_rep, uc_lab_upload, "include")
gen.add_relation(uc_lab_check, uc_lab_rep, "include")

# ==========================================
# 7. БЛОК ПАЦИЕНТА (Справа: y=250..1220)
# ==========================================
# 1) Настроить устройство
uc_pat_dev = gen.add_usecase("Настроить устройство под\nнормальные показатели", 1480, 260, 195, 60, fill_color="#ffe6cc", stroke_color="#d79b00")
gen.add_association(act_patient, uc_pat_dev, stroke_color="#d97706", stroke_width=1.6)

# 2) Просмотреть показатели вместе с историей
uc_pat_hist = gen.add_usecase("Просмотреть показатели\nвместе с историей", 1480, 350, 195, 60, fill_color="#ffe6cc", stroke_color="#d79b00")
gen.add_association(act_patient, uc_pat_hist, stroke_color="#d97706", stroke_width=1.6)

# 3) Управлять своими записями
uc_pat_app = gen.add_usecase("Управлять своими\nзаписями", 1480, 520, 195, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1, stroke_width=2)
gen.add_association(act_patient, uc_pat_app, stroke_color="#d97706", stroke_width=1.8)

uc_pat_conf = gen.add_usecase("Выбрать и подтвердить\nзапись", 1210, 440, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_cancel = gen.add_usecase("Отменить запись", 1210, 490, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_view_app = gen.add_usecase("Просмотреть записи", 1210, 540, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_resched = gen.add_usecase("Согласиться на перенос/отмену приёма", 1210, 590, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")

for c in [uc_pat_conf, uc_pat_cancel, uc_pat_view_app, uc_pat_resched]:
    gen.add_relation(c, uc_pat_app, "extend")

# 4) Обработать входящие уведомления
uc_pat_notif = gen.add_usecase("Обработать входящие\nуведомления", 1480, 740, 195, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1, stroke_width=2)
gen.add_association(act_patient, uc_pat_notif, stroke_color="#d97706", stroke_width=1.8)

uc_pat_ai = gen.add_usecase("Ознакомиться с ИИ\nрекомендациями", 1210, 690, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_crit = gen.add_usecase("Подтвердить критическое\nсостояние", 1210, 740, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_fail = gen.add_usecase("Получить уведомление о\nнеудачной пробе", 1210, 790, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")

for c in [uc_pat_ai, uc_pat_crit, uc_pat_fail]:
    gen.add_relation(c, uc_pat_notif, "extend")

# 5) Ознакомиться с мед. документами от врача
uc_pat_docs = gen.add_usecase("Ознакомиться с мед.\nдокументами от врача", 1480, 960, 195, 60, fill_color="#ffe6cc", stroke_color="#d79b00", font_style=1, stroke_width=2)
gen.add_association(act_patient, uc_pat_docs, stroke_color="#d97706", stroke_width=1.8)

uc_pat_get_rec = gen.add_usecase("Получить электронную\nрекомендацию", 1210, 910, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_get_dir = gen.add_usecase("Просмотреть выписанное\nнаправление", 1210, 960, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")
uc_pat_tests = gen.add_usecase("Сдать анализы", 1210, 1010, 185, 45, fill_color="#fffbeb", stroke_color="#fcd34d")

gen.add_relation(uc_pat_get_rec, uc_pat_docs, "extend")
gen.add_relation(uc_pat_get_dir, uc_pat_docs, "extend")
gen.add_relation(uc_pat_tests, uc_pat_docs, "extend")

# 8. МЕЖСИСТЕМНАЯ СВЯЗЬ: Лаборант (отчет) -> Пациент (сдать анализы)
# Маршрут огибает нижнюю границу аккуратно без пересечений
gen.add_relation(uc_lab_rep, uc_pat_tests, "include", [(280, 1450), (1302, 1450), (1302, 1070)])

output_xml = gen.build_xml()
target_path = r"c:\Users\leshk\OneDrive\Рабочий стол\BSUIR\projects\tppo_project\UseCase_diagram_unentangled.drawio"
with open(target_path, "w", encoding="utf-8") as f:
    f.write(output_xml)

print("Generated UseCase_diagram_unentangled.drawio successfully!")
