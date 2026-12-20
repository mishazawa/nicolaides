import os, sys, pathlib
from playwright.sync_api import sync_playwright
d = pathlib.Path(sys.argv[1])
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME_BIN') or None, args=['--no-sandbox'])
    for svg in sorted(d.glob('*.svg')):
        txt = svg.read_text()
        import re
        W, H = map(int, re.search(r'width="(\d+)" height="(\d+)"', txt).groups())
        pg = b.new_page(viewport={'width': W, 'height': H}, device_scale_factor=2)
        pg.set_content(f'<html><body style="margin:0">{txt}</body></html>')
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(svg.with_suffix('.png')), full_page=False)
        pg.close(); print(svg.with_suffix('.png'))
    b.close()
