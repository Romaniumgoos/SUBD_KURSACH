import re

for fname in ['Диаграмма_вариантов_использования.drawio', 'ER_диаграмма_Чена.drawio', 'Диаграмма_последовательности_BCE.drawio', 'Диаграмма без названия.drawio']:
    try:
        with open(fname, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        print(f"=== {fname} ===")
        # check background attribute
        m_bg = re.search(r'background="([^"]+)"', content)
        print("  mxGraphModel background:", m_bg.group(1) if m_bg else "NONE (transparent/default)")
        
        # find unique stroke colors, font colors, fill colors
        stroke_colors = set(re.findall(r'strokeColor=([^;"]+)', content))
        font_colors = set(re.findall(r'fontColor=([^;"]+)', content))
        fill_colors = set(re.findall(r'fillColor=([^;"]+)', content))
        print("  strokeColors:", list(stroke_colors)[:5])
        print("  fontColors:", list(font_colors)[:5])
        print("  fillColors:", list(fill_colors)[:5])
    except Exception as e:
        print(f"Error {fname}: {e}")
