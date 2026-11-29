"""Графический материал курсовой работы и ведомость документов.

Формирует:
  Лист_графики_A1.pdf   – лист формата А1 (841×594) с рамкой и основной
                          надписью по ГОСТ 2.104 (форма 1, 185×55 мм);
  Ведомость_документов.pdf – ведомость документов по форме приложения Д
                          СТП 01-2024 (А4, основная надпись по форме 2, 185×40 мм).

Обозначения документов и состав комиссии задаются константами ниже –
перед печатью проверьте их у консультанта.
"""
import os, sys
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ------------------------------------------------------------------ исходные данные
CODE = "БГУИР КП 6-05-0612-03 090"
THEME = ["АИС управления процессом", "мониторинга здоровья", "пациентов"]
GROUP = "гр. 420604"
DEPT = "Кафедра ИТАС"
PEOPLE = [("Разраб.", "Рогаль А. С."), ("Пров.", "Лаппо А. И."), ("Т.контр.", ""), ("Н.контр.", ""), ("Утв.", "")]
NOTE_PAGES = int(sys.argv[1]) if len(sys.argv) > 1 else 86     # страниц в пояснительной записке
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE_DIR, "src") + os.sep

def _pick_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"TTF font not found in {candidates}")

FONT = _pick_font([
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Oblique.ttf",
    r"C:\Windows\Fonts\ariali.ttf",
    r"C:\Windows\Fonts\timesi.ttf",
])
FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\timesbd.ttf",
])
pdfmetrics.registerFont(TTFont("G", FONT))
pdfmetrics.registerFont(TTFont("GB", FONT_BOLD))

THICK, THIN = 0.7 * mm, 0.25 * mm


def line(c, x1, y1, x2, y2, w=THIN):
    c.setLineWidth(w)
    c.line(x1 * mm, y1 * mm, x2 * mm, y2 * mm)


def text(c, x, y, s, size=3.5, center=False, font="G", right=False):
    """Текст; size – высота шрифта в мм (ГОСТ 2.304: 2,5; 3,5; 5; 7; 10)."""
    pt = size * 2.83465 / 0.72  # высота прописной буквы ≈ 0,72 кегля
    c.setFont(font, pt)
    if center:
        c.drawCentredString(x * mm, y * mm, s)
    elif right:
        c.drawRightString(x * mm, y * mm, s)
    else:
        c.drawString(x * mm, y * mm, s)


def frame(c, W, H):
    """Рамка: поле 20 мм слева, 5 мм с остальных сторон."""
    c.setLineWidth(THICK)
    c.rect(20 * mm, 5 * mm, (W - 25) * mm, (H - 10) * mm)


def stamp_left(c, x, y, rows):
    """Левая часть основной надписи (графы 10–18): 65 мм, строки по 5 мм.
    Колонки 7 / 10 / 23 / 15 / 10 мм; в пяти нижних строках первые две
    колонки объединены (должность)."""
    xs = [x, x + 7, x + 17, x + 40, x + 55, x + 65]
    line(c, xs[1], y + 25, xs[1], y + rows * 5, THICK)
    for xx in xs[2:5]:
        line(c, xx, y, xx, y + rows * 5, THICK)
    for i in range(1, rows):
        line(c, x, y + i * 5, x + 65, y + i * 5, THICK if i in (5, 6) else THIN)
    for lbl, a_, b_ in zip(["Изм.", "Лист", "№ докум.", "Подп.", "Дата"], xs, xs[1:]):
        text(c, (a_ + b_) / 2, y + 25 + 1.4, lbl, 2.0, center=True)
    for i, (role, name) in enumerate(PEOPLE):
        yy = y + 20 - i * 5 + 1.4
        text(c, x + 0.8, yy, role, 2.0)
        text(c, x + 17.8, yy, name, 2.0)


def stamp_form1(c, W, title, doc_title, scale="", sheet="1", sheets="1", suffix="ПЛ"):
    """Основная надпись по форме 1 (чертежи, схемы, плакаты): 185 × 55 мм."""
    x, y = W - 5 - 185, 5
    c.setLineWidth(THICK)
    c.rect(x * mm, y * mm, 185 * mm, 55 * mm)
    stamp_left(c, x, y, 11)
    line(c, x + 65, y, x + 65, y + 55, THICK)
    # графа 2 – обозначение
    line(c, x + 65, y + 40, x + 185, y + 40, THICK)
    text(c, x + 125, y + 45.5, f"{CODE} {suffix}", 5, center=True)
    # графа 1 – наименование
    line(c, x + 135, y, x + 135, y + 40, THICK)
    for i, s in enumerate(title):
        text(c, x + 100, y + 31 - i * 5.5, s, 3.5, center=True)
    text(c, x + 100, y + 6, doc_title, 3.0, center=True)
    # литера / масса / масштаб
    line(c, x + 135, y + 35, x + 185, y + 35, THICK)
    line(c, x + 135, y + 20, x + 185, y + 20, THICK)
    line(c, x + 135, y + 15, x + 185, y + 15, THICK)
    for dx in (5, 10):
        line(c, x + 135 + dx, y + 20, x + 135 + dx, y + 35)
    line(c, x + 150, y + 20, x + 150, y + 40, THICK)
    line(c, x + 167, y + 20, x + 167, y + 40, THICK)
    text(c, x + 142.5, y + 36.3, "Лит.", 2.0, center=True)
    text(c, x + 158.5, y + 36.3, "Масса", 2.0, center=True)
    text(c, x + 176, y + 36.3, "Масштаб", 2.0, center=True)
    text(c, x + 137.5, y + 26, "У", 3.5, center=True)
    text(c, x + 176, y + 26, scale, 3.5, center=True)
    line(c, x + 155, y + 15, x + 155, y + 20, THICK)
    text(c, x + 136, y + 16.3, f"Лист {sheet}", 2.0)
    text(c, x + 156, y + 16.3, f"Листов {sheets}", 2.0)
    text(c, x + 160, y + 8.5, DEPT, 3.0, center=True)
    text(c, x + 160, y + 3.5, GROUP, 3.0, center=True)


def stamp_form2(c, W, doc_title, suffix, sheet="1", sheets="1"):
    """Основная надпись по форме 2 (текстовые документы, первый лист): 185 × 40 мм."""
    x, y = W - 5 - 185, 5
    c.setLineWidth(THICK)
    c.rect(x * mm, y * mm, 185 * mm, 40 * mm)
    stamp_left(c, x, y, 8)
    line(c, x + 65, y, x + 65, y + 40, THICK)
    line(c, x + 65, y + 25, x + 185, y + 25, THICK)
    text(c, x + 125, y + 30.5, f"{CODE} {suffix}", 5, center=True)
    line(c, x + 135, y, x + 135, y + 25, THICK)
    for i, s in enumerate(THEME):
        text(c, x + 100, y + 18.5 - i * 4.4, s, 3.0, center=True)
    text(c, x + 100, y + 2.5, doc_title, 3.0, center=True)
    line(c, x + 135, y + 15, x + 185, y + 15, THICK)
    line(c, x + 135, y + 20, x + 185, y + 20)
    line(c, x + 150, y + 15, x + 150, y + 25, THICK)
    line(c, x + 167, y + 15, x + 167, y + 25, THICK)
    for dx in (5, 10):
        line(c, x + 135 + dx, y + 15, x + 135 + dx, y + 20)
    text(c, x + 142.5, y + 21.3, "Лит.", 2.0, center=True)
    text(c, x + 158.5, y + 21.3, "Лист", 2.0, center=True)
    text(c, x + 176, y + 21.3, "Листов", 2.0, center=True)
    text(c, x + 137.5, y + 16.3, "У", 2.5, center=True)
    text(c, x + 158.5, y + 16.3, sheet, 2.5, center=True)
    text(c, x + 176, y + 16.3, sheets, 2.5, center=True)
    text(c, x + 160, y + 8.5, DEPT, 3.0, center=True)
    text(c, x + 160, y + 3.5, GROUP, 3.0, center=True)


def side_boxes(c):
    """Дополнительные графы на поле подшивки (форма 2а ГОСТ 2.104), вертикально."""
    x0 = 8
    labels = [("Инв. № подл.", 25), ("Подп. и дата", 35), ("Взам. инв. №", 25), ("Инв. № дубл.", 25), ("Подп. и дата", 35)]
    y = 5
    c.setLineWidth(THICK)
    for lbl, h in labels:
        c.rect(x0 * mm, y * mm, 12 * mm, h * mm)
        line(c, x0 + 5, y, x0 + 5, y + h, THICK)
        c.saveState()
        c.translate((x0 + 3.6) * mm, (y + h / 2) * mm)
        c.rotate(90)
        text(c, 0, 0, lbl, 2.5, center=True)
        c.restoreState()
        y += h


def place_image(c, path, x, y, w, h):
    """Изображение вписывается в область с сохранением пропорций (по центру)."""
    img = ImageReader(path)
    iw, ih = img.getSize()
    k = min(w / iw, h / ih)
    dw, dh = iw * k, ih * k
    c.drawImage(img, (x + (w - dw) / 2) * mm, (y + (h - dh) / 2) * mm, dw * mm, dh * mm, mask="auto")


def place_svg(c, path, x, y, w, h):
    d = svg2rlg(path)
    k = min(w * mm / d.width, h * mm / d.height)
    c.saveState()
    c.translate((x * mm + (w * mm - d.width * k) / 2), (y * mm + (h * mm - d.height * k) / 2))
    c.scale(k, k)
    renderPDF.draw(d, c, 0, 0)
    c.restoreState()


def panel(c, x, y, w, h, title, draw):
    """Фрагмент листа: заголовок (шрифт 5 мм) и изображение под ним."""
    text(c, x + w / 2, y + h - 9, title, 5, center=True)
    line(c, x + 4, y + h - 12, x + w - 4, y + h - 12)
    draw(x + 3, y + 3, w - 6, h - 17)


# ------------------------------------------------------------------ лист А1
def poster(path, scale_to=None):
    W, H = 841, 594
    c = canvas.Canvas(path, pagesize=(W * mm, H * mm))
    c.setTitle("Графический материал курсовой работы")
    c.setAuthor("Рогаль А. С.")
    frame(c, W, H)
    # левая часть: физическая схема БД во всю высоту
    X0, Y0, X1, Y1 = 20, 5, W - 5, H - 5
    lw = 330
    line(c, X0 + lw, Y0, X0 + lw, Y1, THICK)
    panel(c, X0, Y0, lw, Y1 - Y0, "Физическая схема базы данных (PostgreSQL 16)",
          lambda x, y, w, h: place_image(c, SRC + "physical.png", x, y, w, h))
    # правая часть: сетка 3 × 2
    rx, rw = X0 + lw, X1 - X0 - lw
    top_h = 190
    line(c, rx, Y1 - top_h, X1, Y1 - top_h, THICK)
    panel(c, rx, Y1 - top_h, rw, top_h, "Логическая схема базы данных",
          lambda x, y, w, h: place_image(c, SRC + "logical.png", x, y, w, h))
    mid_h = 205
    my = Y1 - top_h - mid_h
    line(c, rx, my, X1, my, THICK)
    half = rw / 2
    line(c, rx + half, my, rx + half, my + mid_h, THICK)
    panel(c, rx, my, half, mid_h, "ER-диаграмма в нотации Питера Чена",
          lambda x, y, w, h: place_image(c, SRC + "erchen.png", x, y, w, h))
    panel(c, rx + half, my, half, mid_h, "Диаграмма вариантов использования",
          lambda x, y, w, h: place_image(c, SRC + "usecase.png", x, y, w, h))
    # нижний ряд: диаграмма классов и схема алгоритма; справа внизу – основная надпись
    by_h = my - Y0
    cw = rw - 185 - 0
    line(c, rx + 230, Y0, rx + 230, my, THICK)
    panel(c, rx, Y0, 230, by_h, "Диаграмма классов",
          lambda x, y, w, h: place_image(c, SRC + "classes.png", x, y, w, h))
    panel(c, rx + 230, Y0 + 55, rw - 230, by_h - 55, "Схема алгоритма работы помощника",
          lambda x, y, w, h: place_image(c, SRC + "activity.png", x, y, w, h))
    stamp_form1(c, W, THEME, "Схемы БД и UML-диаграммы", scale="")
    # графа «Копировал» и формат под рамкой
    text(c, W - 5 - 120, 1.5, "Копировал", 2.5)
    text(c, W - 5 - 40, 1.5, "Формат А1", 2.5)
    c.showPage()
    c.save()


# ------------------------------------------------------------------ ведомость
def vedomost(path):
    W, H = 210, 297
    c = canvas.Canvas(path, pagesize=(W * mm, H * mm))
    c.setTitle("Ведомость документов")
    frame(c, W, H)
    side_boxes(c)
    x0, top, bottom = 20, H - 5, 5 + 40
    cols = [("Обозначение", 70), ("Наименование", 75), ("Дополни-\nтельные сведения", 40)]
    # шапка 15 мм, строки 8 мм
    head = 15
    line(c, x0, top - head, W - 5, top - head, THICK)
    xx = x0
    for name, w in cols:
        parts = name.split("\n")
        for i, p in enumerate(parts):
            text(c, xx + w / 2, top - head / 2 + (len(parts) - 1) * 2.2 - i * 4.4 - 1.5, p, 3.5 if len(parts) == 1 else 3.0, center=True)
        xx += w
        if xx < W - 5:
            line(c, xx, top, xx, bottom, THICK)
    rows = [
        ("", "Текстовые документы", "", True),
        ("", "", "", False),
        (f"{CODE} ПЗ", "Пояснительная записка", f"{NOTE_PAGES} с.", False),
        ("", "", "", False),
        ("", "Графические документы", "", True),
        ("", "", "", False),
        (f"{CODE} ПЛ", "Схемы базы данных", "Формат А1", False),
        ("", "и UML-диаграммы", "", False),
        ("", "", "", False),
        ("", "Электронный носитель", "", True),
        ("", "", "", False),
        ("", "Исходные тексты программ,", "USB / CD-R", False),
        ("", "дамп базы данных,", "", False),
        ("", "приложение Wear OS (APK)", "", False),
    ]
    y = top - head
    n = int((y - bottom) // 8)
    for i in range(n):
        y -= 8
        line(c, x0, y, W - 5, y)
        if i < len(rows):
            d, nm, extra, und = rows[i]
            text(c, x0 + 1.5, y + 2.5, d, 2.9)
            if und:
                text(c, x0 + 70 + 37.5, y + 2.5, nm, 3.5, center=True)
                wdt = pdfmetrics.stringWidth(nm, "G", 3.5 * 2.83465 / 0.72) / mm
                line(c, x0 + 107.5 - wdt / 2, y + 1.8, x0 + 107.5 + wdt / 2, y + 1.8)
            else:
                text(c, x0 + 72, y + 2.5, nm, 3.5)
            text(c, x0 + 145 + 20, y + 2.5, extra, 3.5, center=True)
    stamp_form2(c, W, "Ведомость документов", "Д1")
    text(c, W - 5 - 120, 1.5, "Копировал", 2.5)
    text(c, W - 5 - 40, 1.5, "Формат А4", 2.5)
    c.showPage()
    c.save()


if __name__ == "__main__":
    poster(os.path.join(BASE_DIR, "Лист_графики_A1.pdf"))
    vedomost(os.path.join(BASE_DIR, "Ведомость_документов.pdf"))
    print("готово, листов ПЗ:", NOTE_PAGES)
