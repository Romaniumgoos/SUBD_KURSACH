import sys

try:
    import fitz # PyMuPDF
    print("PyMuPDF available")
except ImportError:
    fitz = None

try:
    import pypdf
    print("pypdf available")
except ImportError:
    pypdf = None

try:
    import pdfplumber
    print("pdfplumber available")
except ImportError:
    pdfplumber = None

pdf_path = '01_Пояснительная_записка/СТП.pdf'

if fitz:
    doc = fitz.open(pdf_path)
    print("PyMuPDF pages:", len(doc))
    # Extract TOC from page 2, 3, 4
    with open('06_Служебные_скрипты_и_дампы/stp_toc_fitz.txt', 'w', encoding='utf-8') as f:
        for i in range(min(15, len(doc))):
            f.write(f"--- PAGE {i+1} ---\n")
            f.write(doc[i].get_text())
            f.write("\n\n")
    print("Wrote stp_toc_fitz.txt")
elif pypdf:
    reader = pypdf.PdfReader(pdf_path)
    with open('06_Служебные_скрипты_и_дампы/stp_toc_pypdf.txt', 'w', encoding='utf-8') as f:
        for i in range(min(15, len(reader.pages))):
            f.write(f"--- PAGE {i+1} ---\n")
            f.write(reader.pages[i].extract_text() or '')
            f.write("\n\n")
    print("Wrote stp_toc_pypdf.txt")
