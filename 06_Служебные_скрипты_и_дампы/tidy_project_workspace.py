import os
import shutil
import hashlib

BASE_DIR = r"c:\Users\leshk\OneDrive\Рабочий стол\BSUIR\projects\tppo_project"

MASTER_HASH = "57900e075d6d0142ab5915374a5cdc49"
MASTER_DOC_PATH = os.path.join(BASE_DIR, "01_Пояснительная_записка", "Записка_Рогаль_СУБД_актуальная_готовая_самая.docx")

def check_master_hash():
    with open(MASTER_DOC_PATH, "rb") as fp:
        cur_hash = hashlib.md5(fp.read()).hexdigest()
    assert cur_hash == MASTER_HASH, f"CRITICAL: Master hash mismatch! Expected {MASTER_HASH}, got {cur_hash}"
    print(f"Master document verified: {cur_hash}")

def tidy():
    check_master_hash()
    print("\n--- 1. Organizing 01_Пояснительная_записка ---")
    p01 = os.path.join(BASE_DIR, "01_Пояснительная_записка")
    keep_01 = {
        "Веб-сервис для интегрированной системы поликлиники.docx",
        "Веб-сервис для интегрированной системы поликлиники.pdf",
        "Записка.docx",
        "СТП.pdf",
        "Теория ЛР-2, 5 (3).docx",
        "Записка_Рогаль_СУБД_актуальная_готовая_самая.docx",
        "требования.xlsx"
    }
    
    for f in os.listdir(p01):
        if f.startswith("~$"):
            try:
                os.remove(os.path.join(p01, f))
                print(f"Removed temporary lock: {f}")
            except Exception as e:
                print(f"Could not remove lock {f}: {e}")
            continue
        if f not in keep_01:
            full_p = os.path.join(p01, f)
            if os.path.isfile(full_p):
                os.remove(full_p)
                print(f"Removed redundant copy: {f}")

    print("\n--- 2. Moving diagrams to 02 and 03 ---")
    # Move ER_диаграмма_Чена.drawio into 02_Диаграммы_ER_и_Схема_БД
    dir_02 = os.path.join(BASE_DIR, "02_Диаграммы_ER_и_Схема_БД")
    os.makedirs(dir_02, exist_ok=True)
    er_chen_src = os.path.join(BASE_DIR, "02_База_данных_ER_и_реляционная_схема", "ER_диаграмма_Чена.drawio")
    er_chen_dst = os.path.join(dir_02, "ER_диаграмма_Чена.drawio")
    if os.path.exists(er_chen_src):
        shutil.copy2(er_chen_src, er_chen_dst)
        print("Copied ER_диаграмма_Чена.drawio to 02_Диаграммы_ER_и_Схема_БД")
    
    # Remove redundant folder 02_База_данных_ER_и_реляционная_схема
    redundant_02 = os.path.join(BASE_DIR, "02_База_данных_ER_и_реляционная_схема")
    if os.path.exists(redundant_02):
        shutil.rmtree(redundant_02)
        print("Removed redundant directory 02_База_данных_ER_и_реляционная_схема")

    dir_03 = os.path.join(BASE_DIR, "03_Диаграммы_UML_и_BPMN")
    # Move loose diagrams from root
    for diag in ["Диаграмма без названия.drawio", "Схема_алгоритма_активность.drawio"]:
        src = os.path.join(BASE_DIR, diag)
        if os.path.exists(src):
            dst = os.path.join(dir_03, diag)
            shutil.move(src, dst)
            print(f"Moved {diag} -> 03_Диаграммы_UML_и_BPMN/")

    # Remove root duplicate diagrams
    for diag in ["ER_диаграмма_Чена.drawio", "Диаграмма_вариантов_использования.drawio", "Диаграмма_последовательности_BCE.drawio"]:
        src = os.path.join(BASE_DIR, diag)
        if os.path.exists(src):
            os.remove(src)
            print(f"Removed duplicate {diag} from root")

    print("\n--- 3. Organizing images into 05_Иллюстрации_и_Графика ---")
    dir_05_img = os.path.join(BASE_DIR, "05_Иллюстрации_и_Графика", "extracted_images")
    os.makedirs(dir_05_img, exist_ok=True)
    root_images = os.path.join(BASE_DIR, "extracted_images")
    if os.path.exists(root_images):
        for img in os.listdir(root_images):
            src = os.path.join(root_images, img)
            dst = os.path.join(dir_05_img, img)
            shutil.copy2(src, dst)
        print(f"Synced {len(os.listdir(root_images))} images into 05_Иллюстрации_и_Графика/extracted_images")

    # Remove redundant folder 05_Исходный_код_и_архитектура
    redundant_05 = os.path.join(BASE_DIR, "05_Исходный_код_и_архитектура")
    if os.path.exists(redundant_05):
        shutil.rmtree(redundant_05)
        print("Removed redundant directory 05_Исходный_код_и_архитектура")

    print("\n--- 4. Moving dumps, logs, and temporary files to 06_Служебные_скрипты_и_дампы ---")
    dir_06 = os.path.join(BASE_DIR, "06_Служебные_скрипты_и_дампы")
    files_to_06 = [
        "4lab_pages_dump.txt",
        "activity_nodes.txt",
        "backup_ch2_text.txt",
        "backup_figs.txt",
        "backup_images_info.txt",
        "bookmarks_ch3_4.txt",
        "ch3_4_paras.txt",
        "child_35_49_dump.txt",
        "current_toc_dump.txt",
        "drawio_inventory.txt",
        "pages_1_to_5_dump.txt",
        "sdt_inspection.txt",
        "stp_section2.txt",
        "test_outline.docx",
        "verify_outlines.txt"
    ]
    for f in files_to_06:
        src = os.path.join(BASE_DIR, f)
        if os.path.exists(src):
            dst = os.path.join(dir_06, f)
            shutil.move(src, dst)
            print(f"Moved {f} -> 06_Служебные_скрипты_и_дампы/")

    # Move extracted_backup_media to 06
    src_backup_media = os.path.join(BASE_DIR, "extracted_backup_media")
    if os.path.exists(src_backup_media):
        dst_backup_media = os.path.join(dir_06, "extracted_backup_media")
        if os.path.exists(dst_backup_media):
            shutil.rmtree(dst_backup_media)
        shutil.move(src_backup_media, dst_backup_media)
        print("Moved extracted_backup_media -> 06_Служебные_скрипты_и_дампы/")

    print("\n--- 5. Removing redundant docx copies from root ---")
    for doc in ["Записка Рогаль СУБД.docx", "Записка.docx"]:
        src = os.path.join(BASE_DIR, doc)
        if os.path.exists(src):
            os.remove(src)
            print(f"Removed redundant doc from root: {doc}")

    print("\n--- 6. Syncing SUBD git repository ---")
    subd_dir = os.path.join(BASE_DIR, "SUBD")
    
    # 01_Пояснительная_записка in SUBD
    subd_01 = os.path.join(subd_dir, "01_Пояснительная_записка")
    for f in os.listdir(subd_01):
        if f.startswith("~$") or f.endswith(".tmp"):
            try:
                os.remove(os.path.join(subd_01, f))
            except Exception:
                pass
            continue
        if f not in keep_01:
            full_p = os.path.join(subd_01, f)
            if os.path.isfile(full_p):
                os.remove(full_p)
                print(f"SUBD: Removed redundant copy {f}")
    
    # Copy master docx to SUBD/01
    shutil.copy2(MASTER_DOC_PATH, os.path.join(subd_01, "Записка_Рогаль_СУБД_актуальная_готовая_самая.docx"))

    # SUBD root clean
    for doc in ["Записка Рогаль СУБД.docx", "Записка.docx", "stp_section2.txt", "ER_диаграмма_Чена.drawio", "Диаграмма_вариантов_использования.drawio", "Диаграмма_последовательности_BCE.drawio"]:
        src = os.path.join(subd_dir, doc)
        if os.path.exists(src):
            os.remove(src)
            print(f"SUBD: Removed root file {doc}")

    # Remove redundant dirs from SUBD
    for red_dir in ["02_База_данных_ER_и_реляционная_схема", "05_Исходный_код_и_архитектура"]:
        p = os.path.join(subd_dir, red_dir)
        if os.path.exists(p):
            shutil.rmtree(p)
            print(f"SUBD: Removed directory {red_dir}")

    # Move diagrams in SUBD
    subd_02 = os.path.join(subd_dir, "02_Диаграммы_ER_и_Схема_БД")
    os.makedirs(subd_02, exist_ok=True)
    shutil.copy2(os.path.join(dir_02, "ER_диаграмма_Чена.drawio"), os.path.join(subd_02, "ER_диаграмма_Чена.drawio"))

    subd_03 = os.path.join(subd_dir, "03_Диаграммы_UML_и_BPMN")
    os.makedirs(subd_03, exist_ok=True)
    # move from root if exists, or copy from project
    src_subd_diag = os.path.join(subd_dir, "Диаграмма без названия.drawio")
    if os.path.exists(src_subd_diag):
        shutil.move(src_subd_diag, os.path.join(subd_03, "Диаграмма без названия.drawio"))
    else:
        shutil.copy2(os.path.join(dir_03, "Диаграмма без названия.drawio"), os.path.join(subd_03, "Диаграмма без названия.drawio"))

    shutil.copy2(os.path.join(dir_03, "Схема_алгоритма_активность.drawio"), os.path.join(subd_03, "Схема_алгоритма_активность.drawio"))

    # Images in SUBD
    subd_05_img = os.path.join(subd_dir, "05_Иллюстрации_и_Графика", "extracted_images")
    os.makedirs(subd_05_img, exist_ok=True)
    for img in os.listdir(dir_05_img):
        shutil.copy2(os.path.join(dir_05_img, img), os.path.join(subd_05_img, img))

    subd_root_img = os.path.join(subd_dir, "extracted_images")
    os.makedirs(subd_root_img, exist_ok=True)
    for img in os.listdir(root_images):
        shutil.copy2(os.path.join(root_images, img), os.path.join(subd_root_img, img))

    # Sync scripts and dumps to SUBD/06
    subd_06 = os.path.join(subd_dir, "06_Служебные_скрипты_и_дампы")
    os.makedirs(subd_06, exist_ok=True)
    for item in os.listdir(dir_06):
        src_item = os.path.join(dir_06, item)
        dst_item = os.path.join(subd_06, item)
        if os.path.isfile(src_item):
            shutil.copy2(src_item, dst_item)
        elif os.path.isdir(src_item) and item != "extracted_backup_media":
            if os.path.exists(dst_item):
                shutil.rmtree(dst_item)
            shutil.copytree(src_item, dst_item)

    print("\n--- 7. Verification of Final State ---")
    check_master_hash()
    print("\nFiles remaining in 01_Пояснительная_записка:")
    for f in sorted(os.listdir(p01)):
        print(f"  * {f} ({os.path.getsize(os.path.join(p01, f))} bytes)")

    print("\nTop-level items in project root:")
    for f in sorted(os.listdir(BASE_DIR)):
        if f.startswith('.'): continue
        is_d = os.path.isdir(os.path.join(BASE_DIR, f))
        print(f"  {'[DIR]' if is_d else '[FILE]'} {f}")

if __name__ == '__main__':
    tidy()
