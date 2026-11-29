with open('06_Служебные_скрипты_и_дампы/dump_dom.html', 'r', encoding='utf-8', errors='replace') as f:
    text = f.read()

pos = text.find('class="mxgraph"')
print('pos:', pos)
print('Substring around mxgraph:')
print(text[pos:pos+300])
end_pos = text.find('</div>', pos)
print('At end of div:', repr(text[end_pos-50:end_pos+10]))
