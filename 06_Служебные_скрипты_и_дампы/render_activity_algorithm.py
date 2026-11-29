import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

def render_algorithm_diagram():
    fig, ax = plt.subplots(figsize=(10, 14), dpi=300)
    ax.set_xlim(40, 680)
    ax.set_ylim(-30, 1150)
    ax.invert_yaxis()  # so y grows downwards matching drawio
    ax.axis('off')

    fig.patch.set_facecolor('#ffffff')
    ax.set_facecolor('#ffffff')

    # Title
    ax.text(360, 0, "СХЕМА АЛГОРИТМА МОНИТОРИНГА ЗДОРОВЬЯ И ФОРМИРОВАНИЯ ОПОВЕЩЕНИЙ",
            ha='center', va='center', fontsize=12, fontweight='bold', color='#0f172a')
    ax.text(360, 22, "Алгоритм непрерывной верификации телеметрии и генерации медицинских алертов",
            ha='center', va='center', fontsize=9.5, color='#475569')

    # Helper for rounded rect (Action)
    def draw_action(x, y, w, h, text, bg='#e0f2fe', border='#0284c7'):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=3",
                                      facecolor=bg, edgecolor=border, linewidth=1.5, zorder=3)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, text, ha='center', va='center', fontsize=9, fontweight='bold',
                color='#0f172a', wrap=True)

    # Helper for decision (Rhombus)
    def draw_decision(cx, cy, w, h, text, bg='#fef3c7', border='#d97706'):
        pts = [[cx, cy - h/2], [cx + w/2, cy], [cx, cy + h/2], [cx - w/2, cy]]
        poly = patches.Polygon(pts, closed=True, facecolor=bg, edgecolor=border, linewidth=1.5, zorder=3)
        ax.add_patch(poly)
        ax.text(cx, cy, text, ha='center', va='center', fontsize=9, fontweight='bold', color='#0f172a')

    # Helper for arrow
    def draw_arrow(x1, y1, x2, y2, label=None, label_pos='right'):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="->", color='#334155', lw=1.5, shrinkA=0, shrinkB=0),
                    zorder=2)
        if label:
            lx = (x1 + x2) / 2
            ly = (y1 + y2) / 2
            dx = 8 if label_pos == 'right' else -14
            ax.text(lx + dx, ly, label, ha='center', va='center', fontsize=9, fontweight='bold',
                    color='#0369a1' if label == 'Да' else '#b91c1c')

    # 1. Start node
    c_start = patches.Circle((413, 60), 14, facecolor='#22c55e', edgecolor='#15803d', linewidth=2, zorder=3)
    ax.add_patch(c_start)
    ax.text(413, 40, "Начало", ha='center', va='bottom', fontsize=9.5, fontweight='bold', color='#15803d')

    draw_arrow(413, 74, 413, 110)

    # 2. act-1: Получение запроса на мониторинг
    draw_action(323, 110, 180, 55, "Получение запроса на\nмониторинг (ID пациента)", bg='#f1f5f9', border='#475569')
    draw_arrow(413, 165, 413, 210)

    # 3. act-2: Запрос данных из БД показателей и датчиков
    draw_action(323, 210, 180, 55, "Запрос данных из БД\nпоказателей и датчиков", bg='#e0f2fe', border='#0284c7')
    draw_arrow(413, 265, 413, 310)

    # 4. dec-1: Данные получены?
    draw_decision(413, 360, 120, 90, "Данные\nполучены?")

    # Branch dec-1 -> Нет: Ошибка связи
    ax.plot([353, 260], [360, 360], color='#334155', lw=1.5, zorder=2)
    draw_arrow(260, 360, 260, 400, label="Нет", label_pos='left')
    draw_action(160, 400, 200, 55, "Сообщение: Ошибка связи\nили отсутствие данных", bg='#fee2e2', border='#dc2626')
    draw_arrow(260, 455, 260, 500)
    c_fail = patches.Circle((260, 514), 14, facecolor='#ef4444', edgecolor='#b91c1c', linewidth=2, zorder=3)
    ax.add_patch(c_fail)
    ax.text(260, 538, "Отказ", ha='center', va='top', fontsize=9.5, fontweight='bold', color='#b91c1c')

    # Branch dec-1 -> Да: act-3
    draw_arrow(413, 405, 413, 460, label="Да", label_pos='right')

    # 5. act-3: Загрузка индивидуальных мед. норм
    draw_action(313, 460, 200, 55, "Загрузка индивидуальных\nмед. норм пациента", bg='#f3e8ff', border='#9333ea')
    draw_arrow(413, 515, 413, 560)

    # 6. act-4: Анализ корреляции и поиск отклонений
    draw_action(313, 560, 200, 55, "Анализ корреляции и\nпоиск отклонений (SpO2, ЧСС)", bg='#e0f2fe', border='#0284c7')
    draw_arrow(413, 615, 413, 660)

    # 7. dec-2: Обнаружена аномалия?
    draw_decision(413, 710, 130, 90, "Обнаружена\nаномалия?")

    # Branch dec-2 -> Да: Генерация экстренного оповещения
    ax.plot([348, 250], [710, 710], color='#334155', lw=1.5, zorder=2)
    draw_arrow(250, 710, 250, 780, label="Да", label_pos='left')
    draw_action(150, 780, 200, 55, "Генерация экстренного\nоповещения врачу (Alert)", bg='#fee2e2', border='#dc2626')

    # Branch dec-2 -> Нет: Формирование планового отчета
    ax.plot([478, 560], [710, 710], color='#334155', lw=1.5, zorder=2)
    draw_arrow(560, 710, 560, 780, label="Нет", label_pos='right')
    draw_action(460, 780, 200, 55, "Формирование планового\nотчета динамики здоровья", bg='#dcfce7', border='#16a34a')

    # Join lines
    ax.plot([250, 250], [835, 875], color='#334155', lw=1.5, zorder=2)
    ax.plot([560, 560], [835, 875], color='#334155', lw=1.5, zorder=2)
    # Join bar
    ax.plot([230, 580], [875, 875], color='#1e293b', lw=5, zorder=3)
    draw_arrow(413, 875, 413, 920)

    # 8. act-6: Визуализация графиков и рекомендаций
    draw_action(303, 920, 220, 55, "Визуализация графиков и\nрекомендаций на экране АРМ", bg='#f1f5f9', border='#475569')
    draw_arrow(413, 975, 413, 1030)

    # 9. End node
    c_end = patches.Circle((413, 1044), 14, facecolor='#22c55e', edgecolor='#15803d', linewidth=2, zorder=3)
    c_inner = patches.Circle((413, 1044), 8, facecolor='#15803d', edgecolor='#15803d', linewidth=1, zorder=4)
    ax.add_patch(c_end)
    ax.add_patch(c_inner)
    ax.text(413, 1070, "Анализ завершен", ha='center', va='top', fontsize=9.5, fontweight='bold', color='#15803d')

    os.makedirs('extracted_images', exist_ok=True)
    out_path = 'extracted_images/fig_activity_algorithm.png'
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor='#ffffff', bbox_inches='tight')
    plt.close()
    print(f"Algorithm activity diagram saved to {out_path}!")

if __name__ == '__main__':
    render_algorithm_diagram()
