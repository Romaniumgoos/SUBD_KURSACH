import json
import xml.etree.ElementTree as ET
import subprocess
import os

def render_test():
    tree = ET.parse('03_Диаграммы_UML_и_BPMN/Диаграмма_последовательности_BCE.drawio')
    xml_str = ET.tostring(tree.getroot(), encoding='utf-8').decode('utf-8')
    
    config = {
        "highlight": "none",
        "nav": False,
        "resize": True,
        "toolbar": None,
        "edit": None,
        "xml": xml_str
    }
    
    html_content = f'''<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body {{
      margin: 0;
      padding: 30px;
      background: #ffffff;
      display: flex;
      justify-content: center;
      align-items: center;
    }}
    .mxgraph {{
      background: #ffffff;
    }}
  </style>
</head>
<body>
  <div class="mxgraph" data-mxgraph='{json.dumps(config)}'></div>
  <script src="viewer-static.min.js"></script>
</body>
</html>'''

    html_path = os.path.abspath('06_Служебные_скрипты_и_дампы/render_test.html')
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
        
    out_png = os.path.abspath('06_Служебные_скрипты_и_дампы/test_render_seq.png')
    
    edge_path = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
    cmd = [
        edge_path,
        '--headless',
        '--disable-gpu',
        '--virtual-time-budget=2000',
        '--window-size=1800,1200',
        f'--screenshot={out_png}',
        html_path
    ]
    
    print("Running Edge screenshot...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    print("Return code:", res.returncode)
    print("PNG exists:", os.path.exists(out_png))
    if os.path.exists(out_png):
        print("PNG size:", os.path.getsize(out_png))

if __name__ == '__main__':
    render_test()
