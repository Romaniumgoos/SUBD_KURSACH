import docx
import zipfile
import shutil
import os
import xml.etree.ElementTree as ET

doc_path = r'01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая_самая.docx'
subd_doc_path = r'SUBD/01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая_самая.docx'

target_pages = {
    '_Toc240312058': '5',
    '_Toc240312059': '6',
    '_Toc240312060': '6',
    '_Toc240312061': '9',
    '_Toc240312062': '14',
    '_Toc240312063': '15',
    '_Toc240312064': '15',
    '_Toc240312065': '21',
    '_Toc240312066': '28',
    '_Toc240312067': '28',
    '_Toc240312068': '28',
    '_Toc240312069': '28',
    '_Toc240312070': '28',
    '_Toc240312071': '29',
    '_Toc240312072': '30',
    '_Toc240312073': '31',
    '_Toc240312074': '32',
}

def update_document(target_file):
    doc = docx.Document(target_file)
    sdt = doc._body._element[47]
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    w_anchor = '{' + ns['w'] + '}anchor'
    
    updated_count = 0
    for idx in range(2, 19):
        p = sdt.findall('.//w:p', ns)[idx]
        hl = p.find('.//w:hyperlink', ns)
        if hl is None:
            continue
        anchor = hl.attrib.get(w_anchor)
        if anchor not in target_pages:
            continue
        
        target_page_str = target_pages[anchor]
        
        # In P13, if there is a tab right after 3.3, replace with space
        if anchor == '_Toc240312069':
            for r in hl.findall('.//w:r', ns):
                tab_node = r.find('.//w:tab', ns)
                t_node = r.find('.//w:t', ns)
                if tab_node is not None and t_node is not None and 'Применение' in (t_node.text or ''):
                    r.remove(tab_node)
                    t_node.text = ' ' + t_node.text.strip()
                    print('P13 tab adjusted to space.')

        # Find the page number run: inside hyperlink, after fldCharType="separate"
        runs = hl.findall('.//w:r', ns)
        found_sep = False
        for r in runs:
            fc = r.find('.//w:fldChar', ns)
            if fc is not None:
                fctype = fc.attrib.get('{' + ns['w'] + '}fldCharType')
                if fctype == 'separate':
                    found_sep = True
                    continue
                elif fctype == 'end':
                    found_sep = False
                    continue
            if found_sep:
                t = r.find('.//w:t', ns)
                if t is not None and t.text and t.text.strip().isdigit():
                    print(f"Updating {anchor}: {t.text} -> {target_page_str}")
                    t.text = target_page_str
                    updated_count += 1
                    break
                    
    print(f"Updated {updated_count} TOC entries.")
    doc.save(target_file)
    
    # Now update word/settings.xml to enable <w:updateFields w:val="true"/>
    temp_zip = target_file + '.tmp.zip'
    with zipfile.ZipFile(target_file, 'r') as zin, zipfile.ZipFile(temp_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            content = zin.read(item.filename)
            if item.filename == 'word/settings.xml':
                xml_str = content.decode('utf-8')
                if '<w:updateFields' not in xml_str:
                    # Insert <w:updateFields w:val="true"/> right after <w:settings ...>
                    # Or before </w:settings>
                    idx_end = xml_str.rfind('</w:settings>')
                    if idx_end != -1:
                        xml_str = xml_str[:idx_end] + '<w:updateFields w:val="true"/>' + xml_str[idx_end:]
                        content = xml_str.encode('utf-8')
                        print("Inserted <w:updateFields w:val=\"true\"/> into word/settings.xml")
            zout.writestr(item, content)
            
    shutil.move(temp_zip, target_file)
    print(f"Finished updating {target_file}")

if __name__ == '__main__':
    update_document(doc_path)
    shutil.copy2(doc_path, subd_doc_path)
    print("Copied updated docx to SUBD.")
