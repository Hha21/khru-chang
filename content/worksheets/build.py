"""Builds one printable A4 page per lesson worksheet, plus index.html (API.md §6).

Run from the repo root after editing content/lessons/*.json:
    python content/worksheets/build.py
Pages are plain HTML with no external URLs (the box is offline). Print at 100 % on A4.
"""
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LESSONS = HERE.parent / "lessons"
GRADE_TH = {g: f"ป.{g}" for g in range(1, 7)} | {g: f"ม.{g - 6}" for g in range(7, 10)}
GRADE_EN = {g: f"Prathom {g}" for g in range(1, 7)} | {g: f"Mattayom {g - 6}" for g in range(7, 10)}
SUBJECT = {"math": ("คณิตศาสตร์", "Maths"), "science": ("วิทยาศาสตร์", "Science"),
           "thai": ("ภาษาไทย", "Thai"), "english": ("ภาษาอังกฤษ", "English")}

# The picture-book elephant (design/mockups/a-picture-book.html), redrawn in black ink for printing.
ELEPHANT = """<svg class="ele" viewBox="0 0 120 112" aria-hidden="true">
<g fill="#fff" stroke="#000" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round">
<path d="M30 34c-16-6-28 6-26 24 2 16 14 26 28 22"/><path d="M90 34c16-6 28 6 26 24-2 16-14 26-28 22"/>
<path d="M60 14c-20 0-33 14-33 33 0 15 8 26 19 30"/><path d="M60 14c20 0 33 14 33 33 0 15-8 26-19 30"/>
<path d="M52 62c0 12 0 22 4 30 3 7 12 10 16 4 3-5-2-9-6-6"/><path d="M68 62c0 10 1 18 4 26" fill="none"/>
<path d="M54 82c-6 2-9 0-11-3" fill="none" stroke-width="2.6"/>
</g>
<path d="M26 42c-9-2-15 6-13 16 1 8 8 13 15 12M94 42c9-2 15 6 13 16-1 8-8 13-15 12" fill="none" stroke="#000" stroke-width="1.4" stroke-dasharray="3 3"/>
<circle cx="47" cy="47" r="4"/><circle cx="73" cy="47" r="4"/>
</svg>"""

PAGE_CSS = """
@page{size:A4;margin:0}
*{box-sizing:border-box;margin:0;padding:0}
html{background:#ECE4D2}
body{font-family:"Noto Sans Thai","Sukhumvit Set","Thonburi","Leelawadee UI","Tahoma",system-ui,sans-serif;color:#000;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}
.sheet{width:210mm;height:297mm;margin:10mm auto;background:#fff;padding:16mm 18mm 14mm;display:flex;flex-direction:column;
  box-shadow:0 10px 30px -12px rgba(60,40,10,.45);overflow:hidden}
.en{display:block;font-family:system-ui,sans-serif;font-style:italic;font-size:.62em;font-weight:400;line-height:1.3}
header{display:flex;gap:5mm;align-items:flex-start}
.ele{width:24mm;height:22mm;flex:none}
.title{flex:1;padding-top:1mm}
.brand{font-size:10pt;font-weight:600;letter-spacing:.02em}
h1{font-size:20pt;line-height:1.2;font-weight:700}
.id{flex:none;text-align:right}
.id b{display:block;font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:17pt;letter-spacing:.02em;
  border:2.5px solid #000;border-radius:10px 12px 9px 13px;padding:1.5mm 3.5mm}
.id small{display:block;font-size:10pt;margin-top:1.5mm}
.who{display:flex;gap:6mm;margin:7mm 0 4mm;font-size:13pt;align-items:flex-end}
.who span{display:flex;gap:2mm;align-items:flex-end;white-space:nowrap}
.who i{display:inline-block;border-bottom:2px dotted #000;height:7mm}
.howto{font-size:11.5pt;border:2px dashed #000;border-radius:12px 10px 14px 11px;padding:2mm 4mm;margin-bottom:3mm}
.howto .en{display:inline;font-size:.8em;margin-left:2mm}
ol{list-style:none;flex:1;display:flex;flex-direction:column;justify-content:space-evenly}
li{display:flex;align-items:center;gap:4mm;font-size:27pt;font-weight:700;line-height:1;font-variant-numeric:tabular-nums}
li .n{width:13mm;flex:none}
li .q{flex:1;white-space:nowrap}
li .x{font-size:22pt;flex:none}
li.story{font-size:24pt}
li .tale{display:block;white-space:normal;font-size:12.5pt;font-weight:500;line-height:1.35;margin-bottom:1.5mm}
li .tale .en{font-size:.8em}
li.choice{flex-direction:column;align-items:stretch;gap:1.5mm;font-size:15pt;line-height:1.25}
li.choice .q{white-space:normal;display:flex;gap:2mm}
li.choice .q .n{width:10mm}
li.choice .q .en{display:inline;margin-left:2mm}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:1mm 6mm;padding-left:12mm;font-size:13pt;font-weight:500;line-height:1.3}
.opts .o{display:flex;align-items:flex-start;gap:2.5mm}
.opts i{width:6mm;height:6mm;flex:none;margin-top:.5mm;border:2.5px solid #000;border-radius:50%}
.opts b{font-weight:700}
.opts .en{display:inline;font-size:.68em;margin-left:1mm}
li .box{width:52mm;height:21mm;flex:none;border:3px solid #000;border-radius:14px 18px 13px 17px}
footer{display:flex;justify-content:space-between;align-items:flex-end;font-size:10pt;border-top:2px solid #000;padding-top:2.5mm;margin-top:3mm}
footer .en{display:inline;font-size:.9em}
@media print{html{background:#fff}.sheet{margin:0;box-shadow:none}}
"""


def pretty(question: str) -> str:
    """Print-friendly maths: a real minus sign, everything else as written."""
    return html.escape(question.replace("-", "−"))


def page(lesson: dict) -> str:
    ws, g = lesson["worksheet"], lesson["grade"]
    subj_th, subj_en = SUBJECT[lesson["subject"]]
    is_eq = any("=" in i.get("question", "") for i in ws["items"])
    rows = []
    is_choice = any(i.get("type") == "choice" for i in ws["items"])
    for item in ws["items"]:
        if item.get("type") == "choice":  # D6: ก) ข) ค) ง) each with a circle to colour in
            opts = "".join(f'<span class="o"><i></i><span><b>{o["key"]})</b> {html.escape(o["th"])}'
                           f'<span class="en">{html.escape(o["en"])}</span></span></span>' for o in item["options"])
            rows.append(f'<li class="choice"><span class="q"><span class="n">{item["n"]})</span><span>'
                        f'{html.escape(item["question_th"])}<span class="en">{html.escape(item["question_en"])}</span>'
                        f'</span></span><span class="opts">{opts}</span></li>')
        elif "=" in item["question"]:
            rows.append(f'<li><span class="n">{item["n"]})</span><span class="q">{pretty(item["question"])}</span>'
                        f'<span class="x">x =</span><span class="box"></span></li>')
        elif item.get("story_th"):  # word problem: the story, then the sum to work out
            rows.append(f'<li class="story"><span class="n">{item["n"]})</span><span class="q">'
                        f'<span class="tale">{html.escape(item["story_th"])}'
                        f'<span class="en">{html.escape(item.get("story_en", ""))}</span></span>'
                        f'{pretty(item["question"])} =</span><span class="box"></span></li>')
        else:
            rows.append(f'<li><span class="n">{item["n"]})</span><span class="q">{pretty(item["question"])} =</span>'
                        f'<span class="box"></span></li>')
    howto_th = "หาค่า x แล้วเขียนตัวเลขลงในกรอบ" if is_eq else "เขียนคำตอบลงในกรอบ ตัวเลขใหญ่ ๆ ชัด ๆ"
    howto_en = "Find x and write the number in the box." if is_eq else "Write each answer in its box, big and clear."
    if is_choice:
        howto_th = "ระบายวงกลมหน้าคำตอบที่ถูก ข้อละ 1 คำตอบ"
        howto_en = "Colour in the circle next to the right answer, one per question."
    return f"""<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(ws["id"])} · {html.escape(ws["title_th"])}</title>
<style>{PAGE_CSS}</style>
</head>
<body>
<main class="sheet">
  <header>
    {ELEPHANT}
    <div class="title">
      <div class="brand">ครูช้าง · Khru Chang</div>
      <h1>{html.escape(ws["title_th"])}<span class="en">{html.escape(ws["title_en"])}</span></h1>
    </div>
    <div class="id"><b>{html.escape(ws["id"])}</b><small>{GRADE_TH[g]} · {subj_th}</small></div>
  </header>
  <div class="who">
    <span>ชื่อ <i style="width:62mm"></i></span>
    <span>ชั้น <i style="width:20mm"></i></span>
    <span>วันที่ <i style="width:32mm"></i></span>
  </div>
  <p class="howto">{howto_th}<span class="en">{howto_en}</span></p>
  <ol>
    {chr(10).join("    " + r for r in rows).strip()}
  </ol>
  <footer>
    <span>ทำเสร็จแล้ว ถ่ายรูปให้เห็นทั้งแผ่น <span class="en">Done? Photograph the whole page.</span></span>
    <span>{html.escape(ws["id"])}</span>
  </footer>
</main>
</body>
</html>
"""


INDEX_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Noto Sans Thai","Sukhumvit Set","Thonburi","Leelawadee UI","Tahoma",system-ui,sans-serif;
  color:#27335C;background:#F7EFDD;padding:40px 16px 64px;line-height:1.5}
.wrap{max-width:880px;margin:0 auto}
.en{display:block;font-family:system-ui,sans-serif;font-style:italic;font-size:.8em;color:#5C6186}
header{display:flex;gap:16px;align-items:center;border-bottom:2px dashed #D9C9A6;padding-bottom:16px;margin-bottom:24px}
header svg{width:72px;height:67px;flex:none}
h1{font-size:28px;line-height:1.2}
h2{font-size:18px;margin:22px 0 10px}
h2 .en{display:inline;margin-left:8px;font-size:13px}
ul{list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
a{display:block;text-decoration:none;color:inherit;background:#fff8ea;border:2px solid #27335C;
  border-radius:22px 26px 20px 24px;padding:12px 16px;box-shadow:0 2px 0 rgba(39,51,92,.06),0 10px 24px -12px rgba(77,56,20,.28)}
a:hover,a:focus-visible{background:#F6DFA6;outline:3px solid #E2A22B;outline-offset:2px}
a b{display:block;font-size:17px}
code{font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:13px;color:#B9573A;font-weight:600}
.note{margin-top:28px;font-size:14px;color:#4A5482}
"""


def index(lessons: list) -> str:
    by_grade = {}
    for lesson in lessons:
        by_grade.setdefault(lesson["grade"], []).append(lesson)
    parts = []
    for g in sorted(by_grade):
        cards = "".join(
            f'<li><a href="{html.escape(l["worksheet"]["id"])}.html"><code>{html.escape(l["worksheet"]["id"])}</code>'
            f'<b>{html.escape(l["worksheet"]["title_th"])}</b><span class="en">{html.escape(l["worksheet"]["title_en"])}</span>'
            f'</a></li>' for l in by_grade[g])
        parts.append(f'<h2>{GRADE_TH[g]}<span class="en">{GRADE_EN[g]}</span></h2><ul>{cards}</ul>')
    ele = ELEPHANT.replace('class="ele" ', "")
    return f"""<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ใบงานครูช้าง</title>
<style>{INDEX_CSS}</style>
</head>
<body>
<div class="wrap">
  <header>{ele}<div><h1>ใบงานครูช้าง<span class="en">Khru Chang worksheets: print on A4</span></h1></div></header>
  {"".join(parts)}
  <p class="note">พิมพ์ขนาด A4 เต็มหน้า (100%) ขาวดำ<span class="en">Print on A4 at 100 % scale, black and white. Each page has its worksheet id at the top right so the box knows which one it is.</span></p>
</div>
</body>
</html>
"""


def main():
    lessons = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(LESSONS.glob("*.json"))]
    with_ws = sorted((l for l in lessons if l.get("worksheet")), key=lambda l: (l["grade"], l["id"]))
    for lesson in with_ws:
        (HERE / f"{lesson['worksheet']['id']}.html").write_text(page(lesson), encoding="utf-8")
    (HERE / "index.html").write_text(index(with_ws), encoding="utf-8")
    print(f"wrote {len(with_ws)} worksheets + index.html")


if __name__ == "__main__":
    main()
