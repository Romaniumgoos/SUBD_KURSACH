import matplotlib.pyplot as plt
import matplotlib.patches as patches
import sys

sys.stdout.reconfigure(encoding='utf-8')

fig, ax = plt.subplots(figsize=(18, 12), dpi=300)
ax.set_xlim(0, 1800)
ax.set_ylim(0, 1200)
ax.axis('off')

# Background
fig.patch.set_facecolor('#ffffff')
ax.set_facecolor('#ffffff')

# Helper functions
def draw_entity(x, y, w, h, text, is_weak=False, bg='#dae8fc', stroke='#4a90e2'):
    if is_weak:
        rect_out = patches.Rectangle((x-w/2, y-h/2), w, h, facecolor=bg, edgecolor=stroke, linewidth=2, zorder=3)
        rect_in = patches.Rectangle((x-w/2+4, y-h/2+4), w-8, h-8, facecolor=bg, edgecolor=stroke, linewidth=1.2, zorder=4)
        ax.add_patch(rect_out)
        ax.add_patch(rect_in)
    else:
        rect = patches.Rectangle((x-w/2, y-h/2), w, h, facecolor=bg, edgecolor=stroke, linewidth=2, zorder=3)
        ax.add_patch(rect)
    ax.text(x, y, text, ha='center', va='center', fontsize=9.5, fontweight='bold', color='#111827', zorder=5)

def draw_rhombus(x, y, w, h, text, is_identifying=False, bg='#ffe6cc', stroke='#d79b00'):
    pts = [[x, y+h/2], [x+w/2, y], [x, y-h/2], [x-w/2, y]]
    poly = patches.Polygon(pts, closed=True, facecolor=bg, edgecolor=stroke, linewidth=2, zorder=3)
    ax.add_patch(poly)
    if is_identifying:
        pts_in = [[x, y+h/2-4], [x+w/2-6, y], [x, y-h/2+4], [x-w/2+6, y]]
        poly_in = patches.Polygon(pts_in, closed=True, facecolor=bg, edgecolor=stroke, linewidth=1.2, zorder=4)
        ax.add_patch(poly_in)
    ax.text(x, y, text, ha='center', va='center', fontsize=8.5, fontweight='bold', color='#374151', zorder=5)

def draw_attr(x, y, text, is_key=False, w=120, h=30):
    ellipse = patches.Ellipse((x, y), w, h, facecolor='#ffffff', edgecolor='#64748b', linewidth=1.2, zorder=3)
    ax.add_patch(ellipse)
    if is_key:
        ax.text(x, y, text, ha='center', va='center', fontsize=7.5, fontweight='bold', color='#0f172a', zorder=5)
        # Underline
        tw = len(text) * 4.2
        ax.plot([x - tw/2, x + tw/2], [y - 6, y - 6], color='#0f172a', linewidth=1.2, zorder=6)
    else:
        ax.text(x, y, text, ha='center', va='center', fontsize=7.5, color='#334155', zorder=5)

def draw_line(p1, p2, label="", lbl_pos=0.5):
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color='#475569', linewidth=1.4, zorder=2)
    if label:
        lx = p1[0] + (p2[0] - p1[0]) * lbl_pos
        ly = p1[1] + (p2[1] - p1[1]) * lbl_pos
        ax.text(lx, ly, label, ha='center', va='center', fontsize=9, fontweight='bold', color='#1e293b',
                bbox=dict(boxstyle='square,pad=0.2', facecolor='#ffffff', edgecolor='none', alpha=0.9), zorder=7)

# Title
ax.text(900, 1160, "КОНЦЕПТУАЛЬНАЯ МОДЕЛЬ БАЗЫ ДАННЫХ (НОТАЦИЯ ПИТЕРА ЧЕНА)", ha='center', va='center', fontsize=14, fontweight='bold', color='#1e293b')
ax.text(900, 1130, "Ациклическая топология: паразитные контуры между Пациентом, Врачом, Нормами и Тревогами устранены", ha='center', va='center', fontsize=10, color='#64748b')

# 1. USER
draw_entity(900, 1030, 170, 48, "ПОЛЬЗОВАТЕЛЬ\n(USER)", is_weak=False, bg='#dae8fc', stroke='#4a90e2')
user_attrs = [
    (740, 1070, "id_пользователя", True),
    (740, 1030, "логин", False),
    (740, 990, "пароль_хэш", False),
    (1060, 1070, "email", False),
    (1060, 1030, "телефон", False),
    (1060, 990, "роль", False)
]
for ax_pos, ay_pos, atxt, akey in user_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((900, 1030), (ax_pos, ay_pos))

# Role relationships
draw_rhombus(500, 930, 110, 44, "Является\n(профиль)", is_identifying=True)
draw_rhombus(900, 930, 110, 44, "Является\n(профиль)", is_identifying=True)
draw_rhombus(1300, 930, 110, 44, "Является\n(профиль)", is_identifying=True)

draw_line((900, 1006), (500, 952), "1", 0.4)
draw_line((900, 1006), (900, 952), "1", 0.4)
draw_line((900, 1006), (1300, 952), "1", 0.4)

# 2. DOCTOR, PATIENT, LAB_TECH
draw_entity(500, 830, 170, 48, "ВРАЧ\n(DOCTOR)", is_weak=True, bg='#d5e8d4', stroke='#82b366')
draw_line((500, 908), (500, 854), "1", 0.5)
doc_attrs = [
    (320, 860, "id_врача", True),
    (320, 825, "специализация", False),
    (320, 790, "номер_лицензии", False),
    (500, 760, "ФИО", False)
]
for ax_pos, ay_pos, atxt, akey in doc_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((500, 830), (ax_pos, ay_pos))

draw_entity(900, 830, 170, 48, "ПАЦИЕНТ\n(PATIENT)", is_weak=True, bg='#d5e8d4', stroke='#82b366')
draw_line((900, 908), (900, 854), "1", 0.5)
pat_attrs = [
    (740, 860, "id_пациента", True),
    (740, 825, "номер_медкарты", False),
    (740, 790, "дата_рождения", False),
    (1060, 860, "ФИО", False),
    (1060, 825, "адрес", False)
]
for ax_pos, ay_pos, atxt, akey in pat_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((900, 830), (ax_pos, ay_pos))

draw_entity(1300, 830, 170, 48, "СОТРУДНИК ЛАБ.\n(LAB_TECHNICIAN)", is_weak=True, bg='#d5e8d4', stroke='#82b366')
draw_line((1300, 908), (1300, 854), "1", 0.5)
lab_attrs = [
    (1470, 850, "id_лаборанта", True),
    (1470, 815, "должность", False),
    (1300, 760, "ФИО", False)
]
for ax_pos, ay_pos, atxt, akey in lab_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((1300, 830), (ax_pos, ay_pos))

# 3. APPOINTMENTS (M:N between Patient and Doctor - ONLY CONNECTION)
draw_rhombus(700, 830, 120, 48, "Записывается\nна приём", is_identifying=False)
draw_line((585, 830), (640, 830), "N", 0.5)
draw_line((815, 830), (760, 830), "M", 0.5)
draw_attr(700, 765, "дата_время_приема", False, 130, 26)
draw_attr(700, 735, "статус_жалобы", False, 120, 26)
draw_line((700, 806), (700, 778))
draw_line((700, 806), (700, 748))

# 4. LAB TEST CATALOG & RESULTS
draw_entity(1600, 560, 180, 48, "СПРАВОЧНИК АНАЛИЗОВ\n(LAB_TEST_CATALOG)", is_weak=False, bg='#fff2cc', stroke='#d6b656')
cat_attrs = [
    (1600, 640, "id_теста", True),
    (1720, 600, "код_анализа", False),
    (1720, 560, "наименование", False),
    (1720, 520, "референс_нормы", False)
]
for ax_pos, ay_pos, atxt, akey in cat_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((1600, 560), (ax_pos, ay_pos))

draw_entity(1300, 560, 180, 48, "РЕЗУЛЬТАТ АНАЛИЗА\n(LAB_RESULT)", is_weak=True, bg='#ffe6cc', stroke='#d79b00')
res_attrs = [
    (1300, 485, "id_результата", True),
    (1150, 525, "значение_число", False),
    (1150, 490, "дата_готовности", False),
    (1430, 490, "статус", False)
]
for ax_pos, ay_pos, atxt, akey in res_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((1300, 560), (ax_pos, ay_pos))

# Catalog -> Result
draw_rhombus(1465, 560, 90, 40, "Определяет\nвид", is_identifying=False)
draw_line((1510, 560), (1510, 560), "")
draw_line((1600-90, 560), (1465+45, 560), "1", 0.5)
draw_line((1300+90, 560), (1465-45, 560), "N", 0.5)

# Patient -> Result
draw_rhombus(1120, 680, 110, 44, "Сдаёт / Имеет", is_identifying=True)
draw_line((900+85, 830-24), (1120, 702), "1", 0.4)
draw_line((1300, 560+24), (1120, 658), "N", 0.4)

# LabTech -> Result
draw_rhombus(1300, 690, 110, 44, "Вносит в\nсистему", is_identifying=False)
draw_line((1300, 830-24), (1300, 712), "1", 0.5)
draw_line((1300, 560+24), (1300, 668), "N", 0.5)

# 5. TELEMETRY & THRESHOLDS & ALERTS (STRICT TREE - ACYCLIC)
draw_entity(900, 480, 170, 48, "ТЕЛЕМЕТРИЯ IoT\n(IOT_LOG)", is_weak=True, bg='#f8cecc', stroke='#b85450')
iot_attrs = [
    (740, 510, "id_лога", True),
    (740, 475, "пульс_bpm", False),
    (740, 440, "сатурация_spo2", False),
    (1060, 510, "время_записи", False),
    (1060, 475, "id_устройства", False)
]
for ax_pos, ay_pos, atxt, akey in iot_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((900, 480), (ax_pos, ay_pos))

# Patient -> IoT
draw_rhombus(900, 640, 110, 44, "Передает\nпоказания", is_identifying=True)
draw_line((900, 806), (900, 662), "1", 0.5)
draw_line((900, 504), (900, 618), "N", 0.5)

# Thresholds -> IoT
draw_entity(500, 480, 170, 48, "МЕД. НОРМЫ\n(THRESHOLDS)", is_weak=False, bg='#fff2cc', stroke='#d6b656')
thr_attrs = [
    (320, 510, "id_нормы", True),
    (320, 475, "код_параметра", False),
    (320, 440, "мин_макс_порог", False),
    (500, 410, "наименование_нормы", False)
]
for ax_pos, ay_pos, atxt, akey in thr_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((500, 480), (ax_pos, ay_pos))

draw_rhombus(700, 480, 110, 44, "Нормирует\nпоказатели", is_identifying=False)
draw_line((585, 480), (645, 480), "1", 0.5)
draw_line((815, 480), (755, 480), "N", 0.5)

# IoT -> Alerts
draw_entity(900, 240, 170, 48, "ОПОВЕЩЕНИЯ\n(ALERTS)", is_weak=True, bg='#f8cecc', stroke='#b85450')
alt_attrs = [
    (740, 260, "id_оповещения", True),
    (740, 225, "уровень_важности", False),
    (740, 190, "текст_тревоги", False),
    (1060, 260, "время_события", False),
    (1060, 225, "код_нарушения", False),
    (1060, 190, "статус_просмотра", False)
]
for ax_pos, ay_pos, atxt, akey in alt_attrs:
    draw_attr(ax_pos, ay_pos, atxt, akey)
    draw_line((900, 240), (ax_pos, ay_pos))

draw_rhombus(900, 360, 110, 44, "Порождает\nтревогу", is_identifying=True)
draw_line((900, 456), (900, 382), "1", 0.5)
draw_line((900, 264), (900, 338), "N", 0.5)

# Save
plt.tight_layout()
plt.savefig('extracted_images/fig_er_chen_clean.png', dpi=300, bbox_inches='tight')
print("Successfully generated extracted_images/fig_er_chen_clean.png")
