import pypdf
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.makedirs('extracted_images', exist_ok=True)
reader = pypdf.PdfReader('Веб-сервис для интегрированной системы поликлиники.pdf')

for idx, page in enumerate(reader.pages):
    text = page.extract_text()
    for img_name, img_obj in page.images.items():
        clean_name = img_name.lstrip('/')
        fname = f"extracted_images/p{idx+1}_{clean_name}.png"
        with open(fname, 'wb') as f:
            f.write(img_obj.data)
        figs = [line.strip() for line in text.split('\n') if 'Рисунок' in line]
        print(f"{fname} (p.{idx+1}, {len(img_obj.data)} bytes) -> {figs}")
