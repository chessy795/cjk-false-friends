"""Build paper/draft.pdf from paper/draft.md (markdown-it + Edge headless)."""
import re, site, sys, subprocess, html
from pathlib import Path
sys.path.append(site.getusersitepackages())  # markdown-it lives in the user site
from markdown_it import MarkdownIt
ROOT = Path(__file__).resolve().parents[1]
src = (ROOT/'paper/draft.md').read_text(encoding='utf-8')
m = re.match(r'---\n(.*?)\n---\n', src, re.S)
meta = dict(re.findall(r'(\w+):\s*"(.*)"', m.group(1))); body = src[m.end():]
md = MarkdownIt('commonmark', {'typographer': False}).enable('table')
# figure captions: render alt text under the image
body = re.sub(r'!\[(.*?)\]\((.*?)\)', lambda g: f'<figure><img src="{g.group(2)}"><figcaption>{html.escape(g.group(1))}</figcaption></figure>', body)
md.options['html'] = True
doc = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(meta["title"])}</title>
<style>
@page {{ size: A4; margin: 22mm 20mm; }}
body {{ font-family: "Times New Roman", "Noto Serif CJK JP", "Yu Mincho", "MS Mincho", "Malgun Gothic", serif; font-size: 11pt; line-height: 1.45; }}
h1 {{ font-size: 17pt; text-align: center; margin: 0 0 8pt; }}
h2 {{ font-size: 13pt; margin-top: 16pt; }} h3 {{ font-size: 11.5pt; }}
p {{ text-align: justify; margin: 5pt 0; }}
table {{ border-collapse: collapse; font-size: 9pt; margin: 8pt auto; page-break-inside: avoid; }}
th, td {{ border-top: 0.5pt solid #444; border-bottom: 0.5pt solid #444; padding: 2pt 5pt; }}
figure {{ margin: 10pt 0; page-break-inside: avoid; text-align: center; }}
figure img {{ max-width: 100%; max-height: 120mm; }}
figcaption {{ font-size: 9.5pt; text-align: left; }}
code {{ font-size: 9pt; }} a {{ color: inherit; }}
.byline {{ text-align: center; }}
</style></head><body><h1>{html.escape(meta["title"])}</h1>
<p class="byline" style="text-align:center">{html.escape(meta.get("date",""))}</p>
{md.render(body)}</body></html>'''
out_html = ROOT/'paper/draft.html'; out_html.write_text(doc, encoding='utf-8')
edge = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
prof = (ROOT/'.edge_tmp'); prof.mkdir(exist_ok=True)
pdf = ROOT/'paper/draft.pdf'
subprocess.run([edge, '--headless=new', '--disable-gpu', f'--user-data-dir={prof}', '--no-pdf-header-footer',
                f'--print-to-pdf={pdf}', out_html.as_uri()], check=True, timeout=120)
print(pdf, pdf.stat().st_size)
