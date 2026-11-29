import pypdf
import sys

def main():
    reader = pypdf.PdfReader('01_Пояснительная_записка/СТП.pdf')
    print(f"Total pages: {len(reader.pages)}")
    
    # Search for table of contents or key sections
    for i in range(min(15, len(reader.pages))):
        text = reader.pages[i].extract_text()
        if "СОДЕРЖАНИЕ" in text or "Содержание" in text:
            print(f"Found TOC on page {i+1}:")
            print(text[:2000])
            print("="*40)

if __name__ == '__main__':
    main()
