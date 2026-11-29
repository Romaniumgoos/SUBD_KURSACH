import re

with open('06_Служебные_скрипты_и_дампы/stp_section2_full.txt', 'r', encoding='utf-8') as f:
    text = f.read()

matches = re.finditer(r'(.{0,60}(?:тире|дефис|перечислен|рисун|таблиц).{0,80})', text)
with open('06_Служебные_скрипты_и_дампы/stp_rules_check.txt', 'w', encoding='utf-8') as out:
    for m in matches:
        out.write(m.group(1).replace('\n', ' ') + '\n')

print("Done")
