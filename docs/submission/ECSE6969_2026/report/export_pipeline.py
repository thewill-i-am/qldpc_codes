"""Export the historical methodology diagram from the preserved pre-Fig6 source."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pymupdf


def export():
    here = Path(__file__).resolve().parent
    tex = (here / 'before_fig6_final/Final_Report.tex').read_text(encoding='utf-8')
    preamble, body = tex.split(r'\begin{document}', 1)
    figure, = (f for f in re.findall(r'\\begin\{figure\}.*?\\end\{figure\}', body, re.S)
               if r'\label{fig:pipeline}' in f)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'method.tex'
        src.write_text(preamble + r'\begin{document}\pagestyle{empty}' + figure + r'\end{document}', encoding='utf-8')
        subprocess.run([shutil.which('tectonic') or Path.home()/'.local/bin/tectonic', '--untrusted', str(src)], check=True)
        with pymupdf.open(src.with_suffix('.pdf')) as diagram, pymupdf.open() as out:
            assert len(diagram) == 1 and 'LOGICAL RISK AND CHECKS' in diagram[0].get_text()
            page = diagram[0]
            box = pymupdf.Rect()
            for item in page.get_drawings():
                box.include_rect(item['rect'])
            for item in page.get_text('blocks'):
                box.include_rect(item[:4])
            box += (-8, -8, 8, 8)
            canvas = out.new_page(width=box.width, height=box.height)
            canvas.show_pdf_page(canvas.rect, diagram, 0, clip=box)
            out.set_metadata({'title':'BB8 methodology: from layout to logical failure',
                              'author':'William Aguilar Calvo and Dan Fiumara'})
            out.save(here/'BB8_Method_Pipeline.pdf', garbage=4, deflate=True)


if __name__ == '__main__':
    export()
