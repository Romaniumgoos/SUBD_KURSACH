import os
import sys

root = r"c:\Users\leshk\OneDrive\Рабочий стол\BSUIR\projects\tppo_project"

with open(os.path.join(root, "06_Служебные_скрипты_и_дампы", "scan_results.txt"), "w", encoding="utf-8") as out:
    for item in sorted(os.listdir(root)):
        p = os.path.join(root, item)
        if os.path.isdir(p):
            if item in ['.git', 'node_modules']:
                continue
            out.write(f"[DIR] {item}\n")
            try:
                for sub in sorted(os.listdir(p)):
                    sub_p = os.path.join(p, sub)
                    if os.path.isdir(sub_p):
                        out.write(f"    [SUBDIR] {sub}\n")
                    else:
                        out.write(f"    {sub} ({os.path.getsize(sub_p)} bytes)\n")
            except Exception as e:
                out.write(f"    <error reading {e}>\n")
        else:
            out.write(f"[FILE] {item} ({os.path.getsize(p)} bytes)\n")

print("Scan complete.")
