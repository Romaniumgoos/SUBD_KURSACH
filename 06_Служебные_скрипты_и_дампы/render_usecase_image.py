import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

def render_usecase():
    fig, ax = plt.subplots(figsize=(20, 16), dpi=300)
    ax.set_xlim(0, 2050)
    ax.set_ylim(0, 1650)
    ax.axis('off')
    
    fig.patch.set_facecolor('#ffffff')
    ax.set_facecolor('#ffffff')

    # Title
    ax.text(1025, 1610, "ДИАГРАММА ВАРИАНТОВ ИСПОЛЬЗОВАНИЯ АИС МОНИТОРИНГА ЗДОРОВЬЯ ПАЦИЕНТОВ",
            ha='center', va='center', fontsize=15, fontweight='bold', color='#1e293b')
    ax.text(1025, 1580, "Структурированная декомпозиция прецедентов по ролям пользователей: Администратор, Врач, Лаборант, Пациент",
            ha='center', va='center', fontsize=11, color='#64748b')

    # 1. System boundary
    rect_sys = patches.Rectangle((230, 80), 1540, 1470, facecolor='#fafbfc', edgecolor='#475569',
                                linewidth=2, linestyle='--', zorder=1)
    ax.add_patch(rect_sys)
    ax.text(1000, 1520, "Информационная система поликлиники", ha='center', va='center',
            fontsize=13, fontweight='bold', color='#334155')

    def draw_actor(x, y, name, bg='#ffffff', stroke='#1e293b'):
        # Head
        c = patches.Circle((x, y + 25), 14, facecolor=bg, edgecolor=stroke, linewidth=1.8, zorder=4)
        ax.add_patch(c)
        # Body
        ax.plot([x, x], [y + 11, y - 18], color=stroke, linewidth=1.8, zorder=4)
        # Arms
        ax.plot([x - 22, x + 22], [y + 2, y + 2], color=stroke, linewidth=1.8, zorder=4)
        # Legs
        ax.plot([x, x - 18], [y - 18, y - 40], color=stroke, linewidth=1.8, zorder=4)
        ax.plot([x, x + 18], [y - 18, y - 40], color=stroke, linewidth=1.8, zorder=4)
        # Label
        ax.text(x, y - 55, name, ha='center', va='top', fontsize=10, fontweight='bold', color='#0f172a', zorder=5)

    def draw_uc(x, y, w, h, text, bg='#ffffff', stroke='#64748b', is_main=False):
        lw = 2.0 if is_main else 1.3
        e = patches.Ellipse((x, y), w, h, facecolor=bg, edgecolor=stroke, linewidth=lw, zorder=3)
        ax.add_patch(e)
        fw = 'bold' if is_main else 'normal'
        fs = 9.0 if is_main else 8.2
        col = '#0f172a' if is_main else '#1e293b'
        ax.text(x, y, text, ha='center', va='center', fontsize=fs, fontweight=fw, color=col, zorder=5)

    def draw_assoc(p1, p2, stroke='#334155', lw=1.3):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=stroke, linewidth=lw, zorder=2)

    def draw_rel(p1, p2, rel_type="extend"):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color='#64748b', linestyle='--', linewidth=1.1, zorder=2)
        ax.annotate('', xy=p2, xytext=p1, arrowprops=dict(arrowstyle="->", color='#64748b', lw=1.1), zorder=2)
        mx = (p1[0] + p2[0]) / 2
        my = (p1[1] + p2[1]) / 2
        ax.text(mx, my, f"<<{rel_type}>>", ha='center', va='center', fontsize=7.5, color='#475569',
                bbox=dict(boxstyle='square,pad=0.1', facecolor='#ffffff', edgecolor='none', alpha=0.9), zorder=6)

    def draw_gen(p1, p2):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color='#1e293b', linewidth=1.4, zorder=2)
        ax.annotate('', xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", color='#1e293b', lw=1.4, mutation_scale=14), zorder=2)

    # 2. Actors
    draw_actor(1000, 1430, "Пользователь\n(Базовый)", bg='#f1f5f9', stroke='#334155')
    draw_actor(110, 1260, "Администратор", bg='#dae8fc', stroke='#6c8ebf')
    draw_actor(110, 800, "Врач", bg='#d5e8d4', stroke='#82b366')
    draw_actor(110, 300, "Лаборант", bg='#e1d5e7', stroke='#9673a6')
    draw_actor(1930, 800, "Пациент", bg='#ffe6cc', stroke='#d79b00')

    # Actor Generalization to Base
    draw_gen((110, 1330), (940, 1430))
    draw_gen((110, 870), (940, 1420))
    draw_gen((110, 370), (940, 1410))
    draw_gen((1930, 870), (1060, 1420))

    # Base use cases
    draw_uc(770, 1370, 160, 48, "Зарегистрироваться", bg='#f8fafc', stroke='#64748b')
    draw_uc(1000, 1370, 160, 48, "Войти в аккаунт", bg='#eff6ff', stroke='#3b82f6', is_main=True)
    draw_uc(1230, 1370, 160, 48, "Выйти из аккаунта", bg='#f8fafc', stroke='#64748b')
    draw_assoc((1000, 1370), (770, 1370))
    draw_assoc((1000, 1370), (1000, 1370))
    draw_assoc((1000, 1370), (1230, 1370))

    # Admin block
    draw_uc(370, 1220, 180, 56, "Управлять аккаунтами\nпользователей", bg='#dae8fc', stroke='#2563eb', is_main=True)
    draw_assoc((140, 1260), (370, 1220), stroke='#2563eb', lw=1.6)
    
    adm_subs = [
        (620, 1310, "Просмотреть аккаунты\nпользователей"),
        (620, 1260, "Добавить людей\nв систему"),
        (620, 1210, "Удалить аккаунт\nпользователя"),
        (620, 1160, "Редактировать права\nдоступа"),
        (620, 1110, "Редактировать привязку\nк врачу у пациента"),
        (620, 1060, "Обновлять список\nзакрепленных лиц")
    ]
    for sx, sy, stxt in adm_subs:
        draw_uc(sx, sy, 170, 42, stxt, bg='#eff6ff', stroke='#93c5fd')
        draw_rel((sx - 85, sy), (370 + 90, 1220), "extend")

    # Doctor block
    draw_uc(370, 870, 180, 52, "Управлять приёмами", bg='#dcfce7', stroke='#16a34a', is_main=True)
    draw_uc(370, 780, 180, 52, "Просмотреть историю\nпациента", bg='#dcfce7', stroke='#16a34a', is_main=True)
    draw_uc(370, 690, 180, 52, "Сформировать мед.\nрешение", bg='#dcfce7', stroke='#16a34a', is_main=True)
    draw_assoc((140, 800), (370, 870), stroke='#16a34a', lw=1.6)
    draw_assoc((140, 800), (370, 780), stroke='#16a34a', lw=1.6)
    draw_assoc((140, 800), (370, 690), stroke='#16a34a', lw=1.6)

    doc_subs = [
        (640, 930, "Просмотреть ожидаемые приёмы", 870),
        (640, 880, "Предложить провести приём", 870),
        (640, 830, "Перенести приём на дату", 870),
        (640, 780, "Анализ динамики показателей", 780),
        (640, 730, "Просмотр уведомлений о риске", 780),
        (640, 670, "Отправить э-рекомендацию", 690),
        (640, 620, "Дать направление пациенту", 690)
    ]
    for sx, sy, stxt, target_y in doc_subs:
        draw_uc(sx, sy, 180, 40, stxt, bg='#f0fdf4', stroke='#86efac')
        draw_rel((sx - 90, sy), (370 + 90, target_y), "extend")

    # Lab block
    draw_uc(370, 310, 180, 56, "Работать с анализами", bg='#f3e8ff', stroke='#9333ea', is_main=True)
    draw_assoc((140, 300), (370, 310), stroke='#9333ea', lw=1.6)

    lab_subs = [
        (640, 440, "Загрузить результаты"),
        (640, 390, "Проверить корректность файла"),
        (640, 340, "Исправить опечатку"),
        (640, 290, "Удалить результат при браке"),
        (640, 240, "Список загруженных результатов"),
        (640, 190, "Сформировать отчёт биоматериалов")
    ]
    for sx, sy, stxt in lab_subs:
        draw_uc(sx, sy, 180, 40, stxt, bg='#faf5ff', stroke='#d8b4fe')
        draw_rel((sx - 90, sy), (370 + 90, 310), "extend")

    # Patient block
    draw_uc(1660, 950, 180, 52, "Управлять своими\nзаписями", bg='#ffedd5', stroke='#ea580c', is_main=True)
    draw_uc(1660, 800, 180, 52, "Обработать входящие\nуведомления", bg='#ffedd5', stroke='#ea580c', is_main=True)
    draw_uc(1660, 650, 180, 52, "Ознакомиться с мед.\nдокументами", bg='#ffedd5', stroke='#ea580c', is_main=True)
    draw_assoc((1900, 800), (1660, 950), stroke='#ea580c', lw=1.6)
    draw_assoc((1900, 800), (1660, 800), stroke='#ea580c', lw=1.6)
    draw_assoc((1900, 800), (1660, 650), stroke='#ea580c', lw=1.6)

    pat_subs = [
        (1380, 1020, "Выбрать и подтвердить запись", 950),
        (1380, 970, "Отменить запись на приём", 950),
        (1380, 920, "Согласиться на перенос", 950),
        (1380, 850, "Ознакомиться с рекомендациями", 800),
        (1380, 800, "Подтвердить критич. состояние", 800),
        (1380, 750, "Уведомление о пробе", 800),
        (1380, 680, "Получить э-рецепт / заключение", 650),
        (1380, 630, "Просмотреть выписанные направления", 650),
        (1380, 580, "Сдать лабораторные анализы", 650)
    ]
    for sx, sy, stxt, target_y in pat_subs:
        draw_uc(sx, sy, 180, 40, stxt, bg='#fff7ed', stroke='#fdba74')
        draw_rel((sx + 90, sy), (1660 - 90, target_y), "extend")

    out_dir = '05_Исходный_код_и_архитектура/extracted_images'
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'fig_usecase_clean.png')
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor='#ffffff')
    plt.close()
    print(f"Rendered: {out_path} ({os.path.getsize(out_path)} bytes)")

if __name__ == '__main__':
    render_usecase()
