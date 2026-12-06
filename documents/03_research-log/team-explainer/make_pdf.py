"""Turn the built explainer page into an A4 PDF with WeasyPrint.

usage: python make_pdf.py built.html out.pdf
"""
import re, sys, io
from weasyprint import HTML

src, out = sys.argv[1], sys.argv[2]
s = io.open(src, encoding="utf-8").read()

# Print copy: no script, local fonts only, contents box right after the cover header.
s = re.sub(r"<script>[\s\S]*?</script>", "", s)
s = re.sub(r'<link rel="(?:preconnect|stylesheet)"[^>]*>\n?', "", s)
nav = re.search(r'<nav class="toc"[\s\S]*?</nav>', s).group(0)
s = s.replace(nav, "")
s = s.replace("</header>", "</header>\n" + nav.replace('<details open id="tocbox">', '<div class="tocbox">')
              .replace("</details>", "</div>").replace("<summary>목차</summary>", "<h2 class=\"toch\">목차</h2>"), 1)

# SVG inside WeasyPrint does not see page CSS variables: inline the colours.
s = s.replace('class="road"', 'fill="#c9d1cd"')
s = s.replace('class="mark"', 'fill="none" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="4 4"')
s = s.replace('class="mv"', 'fill="none" stroke="#0d6b5f" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"')
s = s.replace("각 장 끝에 근거 문헌의 쪽수와 원문 문장을 적었다. 마우스를 올리면 바로 보인다.",
              "각 장 끝에 근거 문헌의 쪽수와 원문 문장을 적었다. 숫자를 누르면 해당 각주로 이동한다.")
assert 'class="mv"' not in s and "마우스를 올리면" not in s

PRINT_CSS = r"""
:root{
  --f-head:"Noto Sans CJK KR","DejaVu Sans",sans-serif;
  --f-body:"Noto Sans CJK KR","DejaVu Sans",sans-serif;
  --f-mono:"DejaVu Sans Mono","Noto Sans Mono CJK KR",monospace;
  --bg:#ffffff; --surface:#ffffff; --sunk:#f1f4f2;
}
@page{
  size:A4; margin:20mm 18mm 20mm 18mm;
  @top-right{content:"DQN 신호 제어 실험 설계 근거"; font-family:"Noto Sans CJK KR",sans-serif; font-size:7.5pt; color:#7a8783}
  @bottom-center{content:counter(page) " / " counter(pages); font-family:"DejaVu Sans Mono",monospace; font-size:8pt; color:#7a8783}
}
@page :first{ @top-right{content:none} }
html{font-size:10pt}
body{background:#fff;padding:0;font-size:10pt;line-height:1.72}
.layout{display:block;max-width:none;padding:0;margin:0}
main{max-width:none}
header.doc{padding-top:30mm;border-bottom:1px solid var(--line);padding-bottom:10mm}
h1{font-size:23pt;line-height:1.3}
.lede{font-size:11.5pt}
h2{font-size:16pt}
h3{font-size:12.2pt;margin-top:1.6em}
h4{font-size:10.5pt}
h2,h3,h4{break-after:avoid}
p,li{orphans:2;widows:2}
section.chapter,section.plain{break-before:page;padding-top:0}
.toc{position:static;max-height:none;overflow:visible;font-size:10pt;margin-top:10mm}
.tocbox{border:0;padding:0;background:none}
.toc .toch{font-size:13pt;margin:0 0 4mm}
.toc ol{display:block;margin:0}
.toc li{margin:0;border-bottom:1px dotted var(--line)}
.toc a{color:var(--fg);padding:5px 0}
.toc a::after{content:leader(" ") target-counter(attr(href url), page); font-family:var(--f-mono); color:var(--muted)}
.decide,.box,figure,.phase,.lanes,.chain,.timeline,tr,.flow li,dl.gloss dt{break-inside:avoid}
.tbl{overflow:visible;border-radius:6px}
table{font-size:8.8pt}
th{white-space:normal}
th,td{padding:6px 8px}
aside.notes{font-size:8.2pt;line-height:1.55;break-before:auto}
aside.notes li{break-inside:avoid}
.refs{font-size:8.8pt}
.refs li{break-inside:avoid}
.phases{display:flex;flex-wrap:nowrap;gap:8px}
.phase{flex:1 1 0}
.phase svg{max-width:120px}
.legend{margin-top:6mm}
a{text-decoration:none}
aside.notes ol,.refs{list-style:none;padding-left:0}
aside.notes li,.refs li{padding-left:2.6em;text-indent:-2.6em}
aside.notes li::before{content:attr(value) ". ";display:inline-block;width:2.6em;text-indent:0;text-align:right;padding-right:.5em;font-family:var(--f-mono);color:var(--muted)}
.refs li::before{content:"[" attr(value) "]";display:inline-block;width:2.6em;text-indent:0;text-align:right;padding-right:.5em;font-family:var(--f-mono);color:var(--muted)}
th{word-break:keep-all;min-width:3.4em}
aside.notes li *,.refs li *{text-indent:0}
footer{font-size:8pt}
"""
s = s.replace("</style>", PRINT_CSS + "\n</style>", 1)
s = '<meta charset="utf-8">\n' + s

io.open(out.replace(".pdf", ".print.html"), "w", encoding="utf-8").write(s)
HTML(string=s, base_url=".").write_pdf(out)
print("written", out)
