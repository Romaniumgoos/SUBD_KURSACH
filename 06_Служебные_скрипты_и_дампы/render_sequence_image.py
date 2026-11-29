import matplotlib.pyplot as plt
import matplotlib.patches as patches
import os

def render_sequence_bce():
    fig, ax = plt.subplots(figsize=(15, 10), dpi=300)
    ax.set_xlim(150, 1400)
    ax.set_ylim(300, 1020)
    ax.axis('off')
    
    # White background
    fig.patch.set_facecolor('#ffffff')
    ax.set_facecolor('#ffffff')
    
    # Coordinates of lifelines
    # [X_Xf4JlizGfKhddYwN_y-2] Лаборант (Actor): x=240
    # [X_Xf4JlizGfKhddYwN_y-3] Форма ввода (Boundary): x=450
    # [X_Xf4JlizGfKhddYwN_y-13] БланкРезультата (Object / DTO): x=670
    # [X_Xf4JlizGfKhddYwN_y-4] Контроллер (Control): x=900
    # [X_Xf4JlizGfKhddYwN_y-5] Справочник (Entity): x=1110
    # [X_Xf4JlizGfKhddYwN_y-6] Результат (Entity): x=1290
    
    cols = [
        {"x": 240, "name": "Лаборант\n(Actor)", "type": "actor", "bg": "#f8fafc", "border": "#334155"},
        {"x": 450, "name": "Форма ввода\n(Boundary)", "type": "boundary", "bg": "#e0f2fe", "border": "#0284c7"},
        {"x": 670, "name": "БланкРезультата\n(Object / DTO)", "type": "dto", "bg": "#fef3c7", "border": "#d97706"},
        {"x": 900, "name": "Контроллер\n(Control)", "type": "control", "bg": "#dcfce7", "border": "#16a34a"},
        {"x": 1110, "name": "Справочник\n(Entity)", "type": "entity", "bg": "#f3e8ff", "border": "#9333ea"},
        {"x": 1290, "name": "Результат\n(Entity)", "type": "entity", "bg": "#ffe4e6", "border": "#e11d48"},
    ]
    
    # Title
    ax.text(770, 995, "ДИАГРАММА ПОСЛЕДОВАТЕЛЬНОСТИ В НОТАЦИИ BCE (BOUNDARY-CONTROL-ENTITY)",
            ha='center', va='center', fontsize=12, fontweight='bold', color='#1e293b')
    ax.text(770, 975, "Сценарий: ввод, валидация и регистрация результатов лабораторного анализа",
            ha='center', va='center', fontsize=9.5, color='#64748b')

    # Draw headers & lifelines
    y_top = 920
    y_bot = 350
    
    for c in cols:
        x = c["x"]
        # Lifeline (dashed)
        ax.plot([x, x], [y_top - 30, y_bot], color='#94a3b8', linestyle='--', linewidth=1.2, zorder=1)
        
        # Header box
        if c["type"] == "actor":
            # Draw stick figure / circle
            circle = patches.Circle((x, y_top + 10), 12, facecolor='#f8fafc', edgecolor='#334155', linewidth=1.5, zorder=3)
            ax.add_patch(circle)
            ax.text(x, y_top - 15, c["name"], ha='center', va='center', fontsize=8.5, fontweight='bold', color='#1e293b')
        else:
            w_box, h_box = 130, 44
            rect = patches.FancyBboxPatch((x - w_box/2, y_top - h_box/2), w_box, h_box,
                                         boxstyle="round,pad=0.2", facecolor=c["bg"], edgecolor=c["border"],
                                         linewidth=1.5, zorder=3)
            ax.add_patch(rect)
            ax.text(x, y_top, c["name"], ha='center', va='center', fontsize=8.5, fontweight='bold', color='#1e293b')

    # Activation bars
    activations = [
        (240, 420, 890),   # Лаборант
        (450, 430, 890),   # Форма ввода
        (670, 480, 840),   # БланкРезультата
        (900, 520, 810),   # Контроллер
        (1110, 690, 750),  # Справочник
        (1290, 560, 620),  # Результат
    ]
    for x, y_b, y_t in activations:
        rect = patches.Rectangle((x - 6, y_b), 12, y_t - y_b, facecolor='#ffffff', edgecolor='#475569', linewidth=1.2, zorder=2)
        ax.add_patch(rect)

    # Messages
    # 1: открытьФормуВвода() / передатьДанные() (Лаборант -> Форма ввода)
    # 2: new(пациент_id, тест_код, значение) (Форма ввода -> БланкРезультата)
    # 3: передатьНаПроверку(данные) (Форма ввода -> Контроллер)
    # 4: запроситьРеференс(код_анализа) (Контроллер -> Справочник)
    # 5: нормативныеПоказатели (Справочник -> Контроллер)
    # 6: валидацияПоказателей() (Контроллер self call)
    # 7: сохранитьРезультат(валидный_объект) (Контроллер -> Результат)
    # 8: статусУспешно(id_записи) (Результат -> Контроллер)
    # 9: отчетОРегистрации (Контроллер -> БланкРезультата)
    # 10: сформированноеОтображение() (БланкРезультата -> Форма ввода)
    # 11: показатьУведомлениеОбУспехе() (Форма ввода -> Лаборант)

    def draw_msg(x1, x2, y, label, is_return=False, self_call=False):
        if self_call:
            ax.plot([x1, x1 + 35, x1 + 35, x1], [y + 10, y + 10, y - 10, y - 10], color='#2563eb', linewidth=1.3, zorder=4)
            ax.annotate('', xy=(x1 + 6, y - 10), xytext=(x1 + 35, y - 10),
                        arrowprops=dict(arrowstyle="->", color='#2563eb', lw=1.3), zorder=4)
            ax.text(x1 + 42, y, label, ha='left', va='center', fontsize=8, fontweight='bold', color='#1e40af',
                    bbox=dict(boxstyle='square,pad=0.15', facecolor='#ffffff', edgecolor='none', alpha=0.85), zorder=5)
            return

        color = '#475569' if is_return else '#0f172a'
        style = '--' if is_return else '-'
        lw = 1.2 if is_return else 1.4
        
        ax.plot([x1, x2], [y, y], color=color, linestyle=style, linewidth=lw, zorder=4)
        arrow = '->' if not is_return else '->'
        ax.annotate('', xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle=arrow, color=color, lw=lw), zorder=4)
        
        mid_x = (x1 + x2) / 2
        ax.text(mid_x, y + 9, label, ha='center', va='bottom', fontsize=8, fontweight='bold', color='#0f172a',
                bbox=dict(boxstyle='square,pad=0.15', facecolor='#ffffff', edgecolor='none', alpha=0.9), zorder=5)

    draw_msg(246, 444, 860, "1: открытьФормуВвода() / передатьДанные()")
    draw_msg(456, 664, 820, "2: new(пациент_id, тест_код, значение)")
    draw_msg(456, 894, 780, "3: передатьНаПроверку(данные)")
    draw_msg(906, 1104, 730, "4: запроситьРеференс(код_анализа)")
    draw_msg(1104, 906, 690, "5: нормативныеПоказатели", is_return=True)
    draw_msg(906, 906, 650, "6: валидацияПоказателей()", self_call=True)
    draw_msg(906, 1284, 600, "7: сохранитьРезультат(валидный_объект)")
    draw_msg(1284, 906, 560, "8: статусУспешно(id_записи)", is_return=True)
    draw_msg(906, 676, 510, "9: отчетОРегистрации", is_return=True)
    draw_msg(664, 456, 470, "10: сформированноеОтображение()", is_return=True)
    draw_msg(444, 246, 430, "11: показатьУведомлениеОбУспехе()", is_return=True)

    out_dir = '05_Исходный_код_и_архитектура/extracted_images'
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'fig_sequence_bce.png')
    plt.tight_layout()
    plt.savefig(out_path, dpi=300, facecolor='#ffffff')
    plt.close()
    print(f"Rendered: {out_path} ({os.path.getsize(out_path)} bytes)")

if __name__ == '__main__':
    render_sequence_bce()
