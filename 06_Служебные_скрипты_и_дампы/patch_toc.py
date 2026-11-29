import zipfile
import xml.etree.ElementTree as ET
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

docx_file = 'Записка Рогаль СУБД.docx'
temp_file = 'Записка Рогаль СУБД_temp.docx'

with zipfile.ZipFile(docx_file, 'r') as zin:
    with zipfile.ZipFile(temp_file, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == 'word/document.xml':
                xml_str = data.decode('utf-8')
                # Replace outdated phrases in TOC
                xml_str = xml_str.replace('название темы', 'веб-сервиса поликлиники')
                xml_str = xml_str.replace('«название темы»', 'веб-сервиса поликлиники')
                data = xml_str.encode('utf-8')
            zout.writestr(item, data)

os.replace(temp_file, docx_file)
print("Updated Table of Contents cached text in docx!")
