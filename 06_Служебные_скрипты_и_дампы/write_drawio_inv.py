import glob, os, re

files = glob.glob('*/*.drawio') + glob.glob('*.drawio')
with open('drawio_inventory.txt', 'w', encoding='utf-8') as out:
    for f in sorted(files):
        if 'SUBD' in f:
            continue
        try:
            size = os.path.getsize(f)
            with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
                content = fp.read()
            pages = re.findall(r'<diagram[^>]+name="([^"]+)"', content)
            out.write(f"{f} ({size} bytes):\n")
            for p in pages:
                out.write(f"   Page: {p}\n")
        except Exception as e:
            out.write(f"{f}: {e}\n")
print("Inventory written to drawio_inventory.txt")
