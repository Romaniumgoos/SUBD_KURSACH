import glob, os, re

files = glob.glob('*/*.drawio') + glob.glob('*.drawio')
for f in files:
    if 'SUBD' in f:
        continue
    try:
        size = os.path.getsize(f)
        with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
            content = fp.read()
        pages = re.findall(r'<diagram[^>]+name="([^"]+)"', content)
        print(f"{f} ({size} bytes): pages={pages}")
    except Exception as e:
        print(f"{f}: {e}")
