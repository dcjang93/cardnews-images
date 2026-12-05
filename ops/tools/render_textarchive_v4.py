"""텍스트 아카이브 v4 렌더러 (2026-12-05, 텍스트 힙 전환)
cards.json -> 1080x1350 JPG (캐러셀용). 사진 없음, 크림 바탕 + 차콜 세리프.
사용법: python3 render_textarchive_v4.py cards.json 출력폴더
글꼴: Noto Serif KR(큰 문장·본문), Pretendard(보조 정보). 없으면 스킬 '글꼴 준비' 참고.

cards.json
{
 "no": 1,                      # 일련번호 -> No.001
 "date": "2026.12.07",         # 게시일
 "series": "오늘의 문장",       # 오늘의 문장 / 인터뷰 속 한 줄 / 단어 아카이브 / 한 권 한 문장 / 필사 노트
 "source": {"title": "책 제목", "author": "저자", "publisher": "출판사", "page": "p.123"},   # 인터뷰면 title=매체·기사명
 "cards": [
   {"type": "quote",   "lines": ["문장 첫 줄", "둘째 줄"]},                      # 1장: 문장만
   {"type": "word",    "word": "윤슬", "reading": "", "pos": "명사", "meaning": "...", "example": "..."},  # 단어 아카이브 1장
   {"type": "note",    "label": "출처", "body": ["...", "..."]},                 # 2~4장: 출처·맥락·해설 (label: 출처/맥락/생각)
   {"type": "question","title": "당신의 한 줄은?", "body": ["...", "..."]}       # 마지막 장
 ]
}
글자가 칸을 넘치면 errors 로 알린다(quote 는 줄 수·길이에 따라 글씨 크기를 자동으로 고른다).
"""
import html, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

W, H = 1080, 1350
CREAM, INK, SUB, LINE, ACCENT = "#F5F0E6", "#2A2A2A", "#7A746A", "#D8D0C2", "#3B4A5A"
e = html.escape
SERIF = "'Noto Serif KR', serif"
SANS = "'Pretendard', 'Noto Sans CJK KR', sans-serif"

# 아주 옅은 종이 결 (SVG 노이즈)
GRAIN = ("url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/>"
         "<feColorMatrix values='0 0 0 0 0.35  0 0 0 0 0.3  0 0 0 0 0.25  0 0 0 .05 0'/></filter>"
         "<rect width='100%' height='100%' filter='url(%23n)'/></svg>\")")

CSS = f"""
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ width:{W}px; height:{H}px; overflow:hidden; -webkit-font-smoothing:antialiased; }}
.card {{ position:relative; width:{W}px; height:{H}px; background:{CREAM}; background-image:{GRAIN}; color:{INK}; }}
.head {{ position:absolute; top:84px; left:110px; right:110px; display:flex; justify-content:space-between; align-items:baseline;
         font-family:{SANS}; font-size:26px; color:{SUB}; letter-spacing:1px; }}
.no {{ font-family:{SERIF}; font-size:30px; color:{INK}; letter-spacing:1px; border-bottom:2px solid {ACCENT}; padding-bottom:4px; }}
.foot {{ position:absolute; bottom:84px; left:110px; right:110px; display:flex; justify-content:space-between; align-items:baseline;
         font-family:{SANS}; font-size:24px; color:{SUB}; padding-top:20px; border-top:1px solid {LINE}; }}
.foot .src {{ font-family:{SERIF}; color:{INK}; font-size:25px; }}
.brand {{ letter-spacing:4px; font-size:20px; }}
.series {{ font-family:{SANS}; font-size:24px; color:{SUB}; letter-spacing:2px; }}
.q {{ font-family:{SERIF}; font-weight:500; letter-spacing:-1px; white-space:nowrap; }}
.body p {{ font-family:{SERIF}; font-size:38px; line-height:1.85; letter-spacing:-0.5px; white-space:nowrap; }}
.label {{ font-family:{SANS}; font-size:24px; color:{SUB}; letter-spacing:3px; margin-bottom:44px; }}
.fit {{ }}
"""

def srcline(spec):
    s = spec.get("source", {})
    t = f"— 『{e(s.get('title',''))}』" if s.get("title") else ""
    a = f", {e(s['author'])}" if s.get("author") else ""
    return f'<span class="src">{t}{a}</span>'

def frame(spec, inner, show_src=True):
    no = f"No.{int(spec.get('no', 0)):03d}"
    return f"""<div class="card">
<div class="head"><span class="no">{no}</span><span>{e(spec.get('date',''))}</span></div>
{inner}
<div class="foot">{srcline(spec) if show_src else '<span></span>'}<span class="brand">TEXT ARCHIVE</span></div>
</div>"""

def quote(c, spec):
    lines = c["lines"]; longest = max(len(x) for x in lines); n = len(lines)
    size = 92 if (n <= 2 and longest <= 11) else 80 if longest <= 13 else 70 if longest <= 15 else 62
    lh = 1.62
    ls = "".join(f'<div class="q fit" style="font-size:{size}px;line-height:{lh}">{e(x)}</div>' for x in lines)
    return frame(spec, f"""
<div style="position:absolute;left:110px;right:110px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;">
  <div class="series" style="margin-bottom:56px">{e(spec.get('series',''))}</div>
  {ls}
</div>""")

def word(c, spec):
    ex = f'<p class="fit" style="margin-top:48px;color:{SUB}">“{e(c["example"])}”</p>' if c.get("example") else ""
    rd = f'<span style="font-family:{SANS};font-size:30px;color:{SUB};margin-left:24px">[{e(c["reading"])}]</span>' if c.get("reading") else ""
    return frame(spec, f"""
<div style="position:absolute;left:110px;right:110px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;">
  <div class="series" style="margin-bottom:40px">{e(spec.get('series',''))}</div>
  <div><span class="q" style="font-size:150px;font-weight:600">{e(c['word'])}</span>{rd}</div>
  <div style="font-family:{SANS};font-size:28px;color:{SUB};margin:28px 0 36px">{e(c.get('pos',''))}</div>
  <div class="body"><p class="fit">{e(c['meaning'])}</p>{ex}</div>
</div>""")

def note(c, spec):
    ps = "".join(f'<p class="fit">{e(x)}</p>' for x in c["body"])
    return frame(spec, f"""
<div style="position:absolute;left:110px;right:110px;top:250px;">
  <div class="label">{e(c.get('label',''))}</div>
  <div class="body">{ps}</div>
</div>""")

def question(c, spec):
    ps = "".join(f'<p class="fit">{e(x)}</p>' for x in c.get("body", []))
    return frame(spec, f"""
<div style="position:absolute;left:110px;right:110px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;">
  <div class="q fit" style="font-size:72px;line-height:1.5;margin-bottom:56px">{e(c.get('title','당신의 한 줄은?'))}</div>
  <div class="body" style="color:{SUB}">{ps}</div>
</div>""")

T = {"quote": quote, "word": word, "note": note, "question": question}

def main(spec_path, out_dir):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8")); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    files, errors = [], []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if Path("/usr/bin/google-chrome").exists() else p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, c in enumerate(spec["cards"], 1):
            pg.set_content(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{T[c['type']](c, spec)}</body></html>")
            pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(250)
            over = pg.evaluate(f"""() => [...document.querySelectorAll('.fit')]
                .filter(el => {{ const r = el.getBoundingClientRect(); return r.left < 100 || r.right > {W-100} || el.scrollWidth > el.clientWidth + 2; }})
                .map(el => el.textContent)""")
            low = pg.evaluate("() => { const f=document.querySelector('.foot').getBoundingClientRect().top; return [...document.querySelectorAll('.fit')].some(el => el.getBoundingClientRect().bottom > f - 20); }")
            if over: errors.append(f"{i}장 글자가 가로로 넘쳐요: {over}")
            if low: errors.append(f"{i}장 본문이 아래 출처 줄과 겹쳐요(줄 수를 줄이세요)")
            f = out / f"card_{i:02d}.jpg"; pg.screenshot(path=str(f), type="jpeg", quality=94); files.append(str(f))
        b.close()
    print(json.dumps({"files": files, "errors": errors}, ensure_ascii=False, indent=1))
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
