import docx
import lxml.etree

doc = docx.Document('01_Пояснительная_записка/Записка.docx')

elem49 = doc._body._body[49]
xml_str = lxml.etree.tostring(elem49, encoding='utf-8').decode('utf-8')
print("Length of xml:", len(xml_str))

with open('06_Служебные_скрипты_и_дампы/elem49_sdt.xml', 'w', encoding='utf-8') as f:
    f.write(xml_str)

print("Saved elem49_sdt.xml")
