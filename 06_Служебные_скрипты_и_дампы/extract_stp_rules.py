import pymupdf

doc = pymupdf.open('01_Пояснительная_записка/СТП.pdf')

# Let's extract pages 18 to 40 (which covers all of Section 2)
with open('06_Служебные_скрипты_и_дампы/stp_section2_full.txt', 'w', encoding='utf-8') as f:
    for page_num in range(18, 41):
        f.write(f"\n\n==================== PAGE {page_num + 1} ====================\n\n")
        f.write(doc[page_num].get_text())

# Also find where Appendices Л, М, Н, П are
print("Searching for appendices in TOC...")
# Let's search pages 140 to 178
with open('06_Служебные_скрипты_и_дампы/stp_appendices.txt', 'w', encoding='utf-8') as f:
    for page_num in range(140, len(doc)):
        text = doc[page_num].get_text()
        if any(term in text for term in ["Приложение Л", "Приложение М", "Приложение Н", "Приложение П", "ПРИЛОЖЕНИЕ Л", "ПРИЛОЖЕНИЕ М", "ПРИЛОЖЕНИЕ Н", "ПРИЛОЖЕНИЕ П"]):
            f.write(f"\n\n==================== PAGE {page_num + 1} ====================\n\n")
            f.write(text)

print("Done extracting Section 2 and Appendices.")
