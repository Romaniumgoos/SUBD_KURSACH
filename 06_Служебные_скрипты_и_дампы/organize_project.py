import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')

# Definition of folders and their target files
FOLDERS = {
    '01_Пояснительная_записка': [
        'Записка.docx',
        'требования.xlsx',
        'Теория ЛР-2, 5 (3).docx',
        'Веб-сервис для интегрированной системы поликлиники.pdf',
        'Веб-сервис для интегрированной системы поликлиники.docx',
    ],
    '02_Диаграммы_ER_и_Схема_БД': [
        'ER_Chen_notation_polyclinic.drawio',
        'diagram_db_schema.drawio',
        'ER_diagram_DBMS_improved.drawio',
        'ER_Chen_wardrobe_friend.drawio',
    ],
    '03_Диаграммы_UML_и_BPMN': [
        'UseCase_diagram_unentangled.drawio',
        'UseCase_diagram_DBMS_improved.drawio',
        'lab3tppogotovoe.drawio',
        '4labtppogotovo.drawio',
        'Sequence_diagram_DBMS_improved.drawio',
        'Sequence_diagram_BCE_robustness.drawio',
        'diagram_components.drawio',
        'diagram_communication.drawio',
        'diagram_monitoring_state.drawio',
        'diagram (11) (1).bpmn',
        'use-case A1.pdf',
    ],
    '04_Спецификации_Use_Cases': [
        'UC-1 Загрузить результаты анализов в систему.docx',
        'UC-2 Проверить корректность отображения загруженного файла.docx',
        'UC-3 Исправить техническую опечатку.docx',
        'UC-4 Удалить результат при браке пробы.docx',
        'UC-5 Просмотреть список загруженных результатов.docx',
    ],
    '05_Иллюстрации_и_Графика': [
        'extracted_images',
    ],
    '06_Служебные_скрипты_и_дампы': [
        'analyze_er.py',
        'build_zapiska_subd.py',
        'check_all_diagrams.py',
        'compare_usecases.py',
        'course_doc_text.txt',
        'dump_er.py',
        'dump_improved.py',
        'dump_schema.py',
        'dump_schema_complete.py',
        'er_analysis.txt',
        'er_full_dump.txt',
        'er_improved_dump.txt',
        'extract_images.py',
        'generate_acyclic_chen.py',
        'generate_chen_image.py',
        'generate_clean_usecase.py',
        'inspect_page2.py',
        'inspect_pages.py',
        'inspect_schema_details.py',
        'parse_lab3.py',
        'patch_toc.py',
        'pdf_full_dump.txt',
        'read_course_doc.py',
        'read_theory.py',
        'schema_complete_dump.txt',
        'schema_dump.txt',
        'sync_all_er.py',
        'sync_improved.py',
        'theory_extracted.txt',
        'tppo_project.rar',
        'untangle_usecase.py',
        'update_schema_acyclic.py',
        'update_title_task.py',
        'verify_all_er.py',
        'zapiska_text_dump.txt',
    ]
}

print("Organizing project files into logical folders...")

# Create folders
for folder in FOLDERS.keys():
    os.makedirs(folder, exist_ok=True)

# Copy Записка Рогаль СУБД.docx to 01_Пояснительная_записка (preserving it in root too if open in Word)
zapiska_file = 'Записка Рогаль СУБД.docx'
if os.path.exists(zapiska_file):
    target_zapiska = os.path.join('01_Пояснительная_записка', zapiska_file)
    shutil.copy2(zapiska_file, target_zapiska)
    print(f"Copied '{zapiska_file}' to '01_Пояснительная_записка/'")

# Move other files
for folder, files in FOLDERS.items():
    for f in files:
        if os.path.exists(f):
            dest = os.path.join(folder, f)
            try:
                shutil.move(f, dest)
                print(f"Moved: {f} -> {folder}/")
            except Exception as e:
                # If error (e.g. locked), try copy
                try:
                    if os.path.isdir(f):
                        shutil.copytree(f, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(f, dest)
                    print(f"Copied (locked): {f} -> {folder}/")
                except Exception as e2:
                    print(f"Failed to move/copy {f}: {e2}")

# Create a clean README.md explaining the project structure
readme_content = """# Структура проекта «Веб-сервис интегрированной системы поликлиники»

В данном репозитории материалы организованы по следующим логическим разделам:

### 📁 01_Пояснительная_записка
* **`Записка Рогаль СУБД.docx`** — главный чистовой документ пояснительной записки к 1-й опроцентовке (СУБД, консультант А. И. Лаппо).
* **`Записка.docx`** — исходный типовой шаблон кафедры ИТАС БГУИР.
* **`требования.xlsx`** — критерии оценки и требования кафедры на оценку 9–10.
* **`Теория ЛР-2, 5 (3).docx`** — методические указания по ER-моделированию.
* **`Веб-сервис для интегрированной системы поликлиники.pdf` / `.docx`** — материалы проектного анализа.

### 📁 02_Диаграммы_ER_и_Схема_БД
* **`ER_Chen_notation_polyclinic.drawio`** — концептуальная ER-диаграмма в нотации Питера Чена (**ациклическая**, без паразитных циклов).
* **`diagram_db_schema.drawio`** — физическая/логическая схема реляционной базы данных (СУБД PostgreSQL, без циклов).
* **`ER_diagram_DBMS_improved.drawio`** — объединенный файл с обеими страницами (ER Чена + Схема БД).

### 📁 03_Диаграммы_UML_и_BPMN
* **`UseCase_diagram_unentangled.drawio`** — распутанная и упорядоченная диаграмма вариантов использования.
* **`4labtppogotovo.drawio`** — диаграммы классов, состояний, последовательностей и активности.
* **`Sequence_diagram_DBMS_improved.drawio`** — диаграмма последовательности (Sequence diagram).
* **`diagram (11) (1).bpmn`** — BPMN-модель медицинских процессов до и после автоматизации.
* **`use-case A1.pdf`** — плакат вариантов использования формата А1.

### 📁 04_Спецификации_Use_Cases
* Спецификации сценариев использования (UC-1 ... UC-5) лабораторной подсистемы.

### 📁 05_Иллюстрации_и_Графика
* **`extracted_images/`** — изображения всех диаграмм в высоком разрешении для вставки в отчет.

### 📁 06_Служебные_скрипты_и_дампы
* Скрипты генерации диаграмм, валидации XML, сборки пояснительной записки и текстовые дампы анализа.
"""

with open('README.md', 'w', encoding='utf-8') as f:
    f.write(readme_content)

print("\nProject organization completed successfully! Created README.md.")
