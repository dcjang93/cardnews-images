"""카드뉴스 렌더러 v3 (2026-11-29, '같은 디자인 반복' 개선판): cards.json -> 1080x1350 JPG.
사용법: python3 render_cards_v3.py cards.json 출력폴더
글자가 칸을 넘치면 크기를 줄이지 않고 errors 로 알린다(문구를 줄여서 다시).

벤치마킹 결론(뉴닉·캐릿·스낵아이디어·토스, 2026-11-29 프로필 그리드 확인)
 - 늘 같은 것 = 글자 처리(형광펜 박스 제목·글꼴·로고 위치). 늘 바뀌는 것 = 비주얼과 레이아웃.
 - 내용 모양이 곧 레이아웃(달력·비교·단계·막대그래프) → 같은 틀에 글만 바꿔 넣지 않는다.
테마: themes.py (시리즈별 색). spec["series"] 또는 표지 kicker 로 고른다.

표지 type: newscover | numbercover | calendarcover | listcover
안쪽 type: item | compare | steps | bars | timeline | myth | summary | last
(v2 cards.json 도 그대로 렌더된다)
"""
import base64, html, json, mimetypes, re, sys, calendar
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from themes import pick_theme

W, H = 1080, 1350
INK, GRAY = "#111827", "#5B6472"
e = html.escape


def css(t):
    D, A, S, L = t["dark"], t["accent"], t["soft"], t["line"]
    return f"""
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ width:{W}px; height:{H}px; font-family:'Pretendard','Noto Sans CJK KR',sans-serif; overflow:hidden;
        -webkit-font-smoothing:antialiased; font-feature-settings:'tnum'; color:{INK}; }}
.card {{ position:relative; width:{W}px; height:{H}px; overflow:hidden; }}
.head {{ position:absolute; top:56px; left:72px; right:72px; display:flex; justify-content:space-between; align-items:center;
         font-size:26px; font-weight:600; z-index:5; }}
.tag {{ border:2px solid currentColor; border-radius:999px; padding:6px 18px; font-size:24px; font-weight:600; }}
.foot {{ position:absolute; bottom:48px; left:72px; right:72px; padding-top:22px; border-top:2px solid {L};
         display:flex; justify-content:space-between; font-size:24px; font-weight:500; color:{GRAY}; z-index:5; }}
.dark .foot {{ border-color:rgba(255,255,255,.22); color:rgba(255,255,255,.72); }}
.body {{ position:absolute; top:150px; left:72px; right:72px; }}
.fill {{ bottom:150px; display:flex; flex-direction:column; }}
.fill > .kicker, .fill > div > .kicker {{ align-self:flex-start; }}
.fill > div:first-child {{ align-self:flex-start; }}
.mid {{ flex:1; display:flex; flex-direction:column; justify-content:center; padding-bottom:20px; }}
.kicker {{ display:inline-block; background:{A}; color:#111; font-size:30px; font-weight:800; padding:8px 20px; border-radius:8px; }}
.kline {{ font-size:30px; font-weight:600; letter-spacing:-0.5px; white-space:nowrap; }}
.hl {{ display:inline-block; font-weight:800; letter-spacing:-2.5px; line-height:1.12; padding:6px 22px 10px; white-space:nowrap;
       border:4px solid #111; }}
.hlw {{ background:#fff; color:#111; }}
.hla {{ background:{A}; color:#111; }}
.t1 {{ font-weight:800; letter-spacing:-2.5px; line-height:1.18; white-space:nowrap; }}
.num {{ font-weight:900; color:{A}; letter-spacing:-5px; line-height:1; white-space:nowrap; }}
.unit {{ font-size:60px; font-weight:800; letter-spacing:-1px; margin-left:10px; }}
.desc {{ font-size:44px; font-weight:500; line-height:1.5; letter-spacing:-1px; white-space:nowrap; }}
.rule {{ width:88px; height:8px; background:{A}; border-radius:4px; }}
.chip {{ display:inline-block; border-radius:999px; padding:10px 24px; font-size:30px; font-weight:700; margin:0 10px 12px 0; white-space:nowrap; }}
.photo {{ background-size:cover; background-position:center; }}
.li {{ display:flex; align-items:center; gap:22px; padding:20px 0; border-bottom:2px solid {L};
       font-size:40px; font-weight:600; letter-spacing:-1px; white-space:nowrap; }}
.li:last-child {{ border-bottom:0; }}
.li b {{ flex:0 0 52px; height:52px; border-radius:50%; background:{D}; color:#fff; font-size:28px; font-weight:700;
         display:flex; align-items:center; justify-content:center; }}
.chk {{ display:flex; align-items:center; gap:24px; padding:26px 0; border-bottom:2px solid rgba(255,255,255,.16);
        font-size:44px; font-weight:600; color:#fff; letter-spacing:-1px; white-space:nowrap; }}
.chk b {{ flex:0 0 52px; height:52px; border-radius:12px; background:{A}; color:#111; font-size:32px;
          display:flex; align-items:center; justify-content:center; }}
"""


def img_url(path):
    if not path or not Path(path).exists():
        return None
    mime = mimetypes.guess_type(str(path))[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def head(s, color):
    return f'<div class="head" style="color:{color}"><span>{e(s.get("brand",""))}</span><span class="tag">{e(s.get("category",""))}</span></div>'


def foot(s, page):
    return f'<div class="foot"><span>출처 · {e(s.get("source",""))}</span><span>{page}</span></div>'


def swipe(t, dark=True):
    bg, fg = ("#fff", "#111") if dark else (t["dark"], "#fff")
    return f'<div style="position:absolute;right:72px;bottom:56px;background:{bg};color:{fg};font-size:26px;font-weight:700;padding:12px 26px;border-radius:999px;z-index:5">넘겨서 자세히 보기 →</div>'


def titles_hl(c, size, first="hlw", second="hla"):
    out = f'<div><span class="hl {first} fit" style="font-size:{size}px">{e(c["title1"])}</span></div>'
    if c.get("title2"):
        out += f'<div style="margin-top:14px"><span class="hl {second} fit" style="font-size:{size}px">{e(c["title2"])}</span></div>'
    return out


def badge_html(c, t):
    badge = c.get("badge", "")
    m = re.match(r'^\s*(\d+)\s*/\s*(\d+)\s*$', badge)
    if m:
        return (f'<div style="font-size:30px;font-weight:800;color:{t["accent"]};letter-spacing:1px">POINT '
                f'<span style="font-size:64px;font-weight:900;letter-spacing:-2px;margin-left:6px">{int(m.group(1)):02d}</span>'
                f'<span style="color:{GRAY};font-size:30px"> / {int(m.group(2)):02d}</span></div>')
    return f'<div class="kicker">{e(badge)}</div>' if badge else ''


def title_block(c, t, size=72, color=None):
    color = color or t["dark"]
    out = f'<div class="t1 fit" style="font-size:{size}px;color:{color};margin-top:26px">{e(c.get("title1",""))}</div>'
    if c.get("title2"):
        out += f'<div class="t1 fit" style="font-size:{size}px;color:{color}">{e(c["title2"])}</div>'
    return out


# ───────────── 표지 4종 ─────────────
def newscover(c, s, t, url, page):
    """뉴닉형: 주제 사진 꽉 채움 + 형광펜 박스 제목 두 줄 + 키워드 칩. 사진이 없으면 큰 키워드 타이포 배경."""
    if url:
        bg = f'<div class="photo" style="position:absolute;inset:0;background-image:url(\'{url}\');background-position:center 70%"></div>'
        shade = '<div style="position:absolute;inset:0;background:linear-gradient(rgba(0,0,0,.62) 0%,rgba(0,0,0,.25) 48%,rgba(0,0,0,0) 62%,rgba(0,0,0,.35) 100%)"></div>'
    else:
        word = e(c.get("bgword") or c.get("number") or "")
        bg = (f'<div style="position:absolute;inset:0;background:{t["dark"]}"></div>'
              f'<div id="bgw" style="position:absolute;right:64px;bottom:150px;font-size:330px;font-weight:900;letter-spacing:-12px;'
              f'color:{t["accent"]};white-space:nowrap;line-height:1">{word}</div>'
              '<script>const w=document.getElementById("bgw");let z=330;while(w.getBoundingClientRect().left<60&&z>120){z-=10;w.style.fontSize=z+"px";}</script>')
        shade = ''
    chips = ''.join(f'<span class="chip" style="background:rgba(255,255,255,.94);color:#111">{e(x)}</span>' for x in c.get("chips", [])[:3])
    kline = c.get("kline") or c.get("kicker", "")
    return f"""<div class="card dark">{bg}{shade}
{head(s, '#fff')}
<div class="body">
  <div class="kline fit" style="color:#fff"><span style="color:{t['accent']}">■</span> {e(kline)}</div>
  <div style="margin-top:30px">{titles_hl(c, 84)}</div>
  <div style="margin-top:30px;width:100%">{chips}</div>
</div>
{swipe(t)}
</div>"""


def numbercover(c, s, t, url, page):
    """큰 숫자형: 숫자 하나가 표지를 지배. 사진은 아래쪽 둥근 칸(있을 때만)."""
    unit = f'<span class="unit" style="color:#fff">{e(c["unit"])}</span>' if c.get("unit") else ''
    items = ''.join(f'<div class="desc fit" style="color:rgba(255,255,255,.9);font-size:38px;font-weight:600"><span style="color:{t["accent"]}">—</span> {e(x)}</div>' for x in c.get("items", [])[:3])
    photo = ''
    if url:
        photo = f'<div class="photo" style="position:absolute;left:72px;right:72px;bottom:140px;height:260px;border-radius:24px;background-image:url(\'{url}\');opacity:.9"></div>'
    return f"""<div class="card dark" style="background:{t['dark']}">
{head(s, '#fff')}
<div class="body">
  <div class="kicker">{e(c.get('kicker',''))}</div>
  <div class="t1 fit" style="font-size:72px;color:#fff;margin-top:34px">{e(c['title1'])}</div>
  <div class="num fit" style="font-size:{c.get('numsize',250)}px;margin-top:18px">{e(c['number'])}{unit}</div>
  <div class="t1 fit" style="font-size:72px;color:#fff;margin-top:22px">{e(c.get('title2',''))}</div>
  <div style="margin-top:44px">{items}</div>
</div>
{photo}
{swipe(t)}
</div>"""


def calendarcover(c, s, t, url, page):
    """달력형(캐릿 '젬컨 모음' 참고): 마감·시작 날짜에 표시. c['month']='2026-12', c['marks']=[{day,label}]"""
    y, m = map(int, c["month"].split("-"))
    marks = {int(k["day"]): k["label"] for k in c.get("marks", [])}
    cal = calendar.Calendar(firstweekday=6).monthdayscalendar(y, m)
    wk = ''.join(f'<div style="text-align:center;font-size:26px;font-weight:700;color:{"#E5484D" if i==0 else GRAY}">{d}</div>' for i, d in enumerate("일월화수목금토"))
    cells = ''
    for week in cal:
        for i, d in enumerate(week):
            if d == 0:
                cells += '<div></div>'; continue
            if d in marks:
                cells += (f'<div style="background:{t["accent"]};border-radius:16px;padding:8px 6px;text-align:center;border:3px solid #111">'
                          f'<div style="font-size:34px;font-weight:900;color:#111">{d}</div>'
                          f'<div class="fit" style="font-size:23px;font-weight:800;color:#111;white-space:nowrap;letter-spacing:-1px;overflow:hidden">{e(marks[d])}</div></div>')
            else:
                cells += f'<div style="text-align:center;padding-top:10px;font-size:30px;font-weight:600;color:{"#E5484D" if i==0 else "#9AA1AB"}">{d}</div>'
    rows = len(cal)
    legend = ''.join(f'<div class="fit" style="font-size:34px;font-weight:700;white-space:nowrap;margin-top:12px"><span style="display:inline-block;min-width:110px;color:{t["dark"]};font-weight:900">{e(str(k["day"]))}일</span>{e(k.get("desc", k["label"]))}</div>' for k in c.get("marks", []) if k.get("desc"))
    cell_h = int((440 if legend else 560) / rows)
    return f"""<div class="card" style="background:{t['soft']}">
{head(s, t['dark'])}
<div class="body">
  <div class="kicker">{e(c.get('kicker',''))}</div>
  <div style="margin-top:26px">{titles_hl(c, 74, 'hlw', 'hla')}</div>
  <div style="margin-top:34px;background:#fff;border-radius:28px;padding:26px 26px 22px;border:3px solid #111">
    <div style="font-size:30px;font-weight:800;color:{t['dark']};margin:0 0 14px 8px">{y}년 {m}월</div>
    <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:8px">{wk}</div>
    <div style="display:grid;grid-template-columns:repeat(7,1fr);grid-auto-rows:{cell_h}px;gap:8px;margin-top:8px">{cells}</div>
  </div>
  <div style="margin-top:18px">{legend}</div>
</div>
{swipe(t, dark=False)}
</div>"""


def listcover(c, s, t, url, page):
    """치트시트형(v2 표지를 시리즈 색으로)."""
    bg = f"background-image:url('{url}');" if url else f"background:{t['soft']};"
    items = ''.join(f'<div class="li fit"><b>{k}</b><span>{e(x)}</span></div>' for k, x in enumerate(c['items'], 1))
    D = t["dark"]
    return f"""<div class="card">
<div class="photo" style="position:absolute;inset:0;{bg}"></div>
<div style="position:absolute;left:0;right:0;top:0;height:640px;background:linear-gradient({D} 78%,rgba(0,0,0,0));"></div>
{head(s, '#fff')}
<div class="body">
  <div class="kicker">{e(c.get('kicker',''))}</div>
  <div class="t1 fit" style="font-size:92px;color:#fff;margin-top:26px">{e(c['title1'])}</div>
  <div class="t1 fit" style="font-size:92px;color:{t['accent']}">{e(c['title2'])}</div>
</div>
<div style="position:absolute;left:72px;right:72px;top:560px;background:#fff;border-radius:28px;padding:18px 44px;
            box-shadow:0 18px 50px rgba(0,0,0,.25);">{items}</div>
{swipe(t, dark=False)}
</div>"""


# ───────────── 안쪽 모듈 ─────────────
def item(c, s, t, url, page):
    big = not url and bool(c.get('number'))
    num = ''
    if c.get('number'):
        unit = f'<span class="unit" style="color:{INK}">{e(c["unit"])}</span>' if c.get('unit') else ''
        num = f'<div class="num fit" style="font-size:{190 if big else 140}px;margin-top:{0 if big else 36}px">{e(c["number"])}{unit}</div>'
    descs = ''.join(f'<div class="desc fit">{e(x)}</div>' for x in c.get('desc', []))
    photo = ''
    if url:
        photo = f'<div class="photo" style="position:absolute;left:72px;right:72px;bottom:130px;height:340px;border-radius:24px;background-image:url(\'{url}\');background-position:center 72%;"></div>'
    return f"""<div class="card" style="background:#fff">
{head(s, t['dark'])}
<div class="body{' fill' if big else ''}">
  {badge_html(c, t)}
  {title_block(c, t, 74)}
  <div class="rule" style="margin-top:34px"></div>
  <div class="{'mid' if big else ''}">{num}
  <div style="margin-top:{40 if big else 26}px">{descs}</div></div>
</div>
{photo}
{foot(s, page)}
</div>"""


def compare(c, s, t, url, page):
    """비교형: 왼쪽(흔한 선택/전) vs 오른쪽(바른 선택/후). c['left'|'right']={label,value,note}"""
    def panel(p, hi):
        bg = t['dark'] if hi else '#F1F2F4'
        fg = '#fff' if hi else INK
        vc = t['accent'] if hi else '#8A919C'
        notes = ''.join(f'<div class="fit" style="font-size:32px;font-weight:600;line-height:1.45;white-space:nowrap;color:{"rgba(255,255,255,.85)" if hi else GRAY}">{e(x)}</div>' for x in (p.get('note') if isinstance(p.get('note'), list) else [p.get('note','')]))
        return (f'<div style="flex:1;background:{bg};border-radius:28px;padding:40px 34px;{"border:4px solid #111" if hi else ""}">'
                f'<div class="fit" style="font-size:34px;font-weight:800;color:{fg};white-space:nowrap">{e(p["label"])}</div>'
                f'<div class="num fit" style="font-size:{c.get("numsize",104)}px;color:{vc};margin:34px 0 30px;letter-spacing:-3px">{e(p["value"])}</div>'
                f'{notes}</div>')
    verdict = f'<div class="t1 fit" style="font-size:52px;color:{t["dark"]};margin-top:50px"><span style="background:linear-gradient(transparent 58%,{t["accent"]} 58%)">{e(c["verdict"])}</span></div>' if c.get('verdict') else ''
    return f"""<div class="card" style="background:#fff">
{head(s, t['dark'])}
<div class="body fill">
  {badge_html(c, t)}
  {title_block(c, t, 70)}
  <div class="mid"><div style="display:flex;gap:24px;align-items:stretch">{panel(c['left'], False)}{panel(c['right'], True)}</div>
  {verdict}</div>
</div>
{foot(s, page)}
</div>"""


def steps(c, s, t, url, page):
    """단계형: 찾는 법·신청 순서. c['steps']=[{t, d}] 3~4개"""
    rows = ''
    n = len(c['steps'])
    for i, st in enumerate(c['steps'], 1):
        line = f'<div style="position:absolute;left:40px;top:84px;bottom:-26px;width:4px;background:{t["line"]}"></div>' if i < n else ''
        rows += (f'<div style="position:relative;display:flex;gap:34px;padding-bottom:{int(150/n)+18}px">{line}'
                 f'<div style="flex:0 0 84px;height:84px;border-radius:50%;background:{t["accent"]};border:4px solid #111;color:#111;font-size:40px;font-weight:900;display:flex;align-items:center;justify-content:center">{i}</div>'
                 f'<div style="padding-top:6px"><div class="fit" style="font-size:46px;font-weight:800;color:{t["dark"]};white-space:nowrap;letter-spacing:-1.5px">{e(st["t"])}</div>'
                 f'<div class="fit" style="font-size:34px;font-weight:500;color:{GRAY};white-space:nowrap;margin-top:8px">{e(st.get("d",""))}</div></div></div>')
    return f"""<div class="card" style="background:{t['soft']}">
{head(s, t['dark'])}
<div class="body fill">
  {badge_html(c, t)}
  {title_block(c, t, 70)}
  <div class="mid">{rows}</div>
</div>
{foot(s, page)}
</div>"""


def bars(c, s, t, url, page):
    """막대그래프형(NYT·이코노미스트처럼 숫자를 그림으로). c['bars']=[{label, value, text}] value 는 비율 계산용 숫자."""
    mx = max(float(b['value']) for b in c['bars']) or 1
    hi = c.get('highlight', max(range(len(c['bars'])), key=lambda i: float(c['bars'][i]['value'])))
    rows = ''
    for i, b in enumerate(c['bars']):
        w = max(6, float(b['value']) / mx * 100)
        col = t['accent'] if i == hi else '#C9CDD3'
        rows += (f'<div style="margin-bottom:38px"><div style="display:flex;justify-content:space-between;align-items:baseline">'
                 f'<span class="fit" style="font-size:38px;font-weight:700;white-space:nowrap">{e(b["label"])}</span>'
                 f'<span style="font-size:44px;font-weight:900;color:{t["dark"] if i==hi else GRAY};white-space:nowrap">{e(b.get("text", b["value"]))}</span></div>'
                 f'<div style="margin-top:14px;height:46px;background:#F1F2F4;border-radius:10px"><div style="width:{w:.1f}%;height:100%;background:{col};border-radius:10px;{"border:3px solid #111" if i==hi else ""}"></div></div></div>')
    descs = ''.join(f'<div class="desc fit" style="font-size:38px;color:{GRAY}">{e(x)}</div>' for x in c.get('desc', []))
    return f"""<div class="card" style="background:#fff">
{head(s, t['dark'])}
<div class="body fill">
  {badge_html(c, t)}
  {title_block(c, t, 70)}
  <div class="mid"><div>{rows}</div>
  <div style="margin-top:6px">{descs}</div></div>
</div>
{foot(s, page)}
</div>"""


def timeline(c, s, t, url, page):
    """일정형: 날짜 순서. c['events']=[{date, text, sub}]"""
    rows = ''
    for i, ev in enumerate(c['events']):
        rows += (f'<div style="display:flex;gap:30px;align-items:flex-start;padding:26px 0;border-bottom:2px solid rgba(255,255,255,.14)">'
                 f'<div style="flex:0 0 210px;font-size:50px;font-weight:900;color:{t["accent"]};letter-spacing:-2px;white-space:nowrap">{e(ev["date"])}</div>'
                 f'<div><div class="fit" style="font-size:42px;font-weight:700;color:#fff;white-space:nowrap;letter-spacing:-1px">{e(ev["text"])}</div>'
                 + (f'<div class="fit" style="font-size:30px;font-weight:500;color:rgba(255,255,255,.7);white-space:nowrap;margin-top:6px">{e(ev["sub"])}</div>' if ev.get('sub') else '')
                 + '</div></div>')
    return f"""<div class="card dark" style="background:{t['dark']}">
{head(s, '#fff')}
<div class="body fill">
  {badge_html(c, t)}
  {title_block(c, t, 70, '#fff')}
  <div class="mid">{rows}</div>
</div>
{foot(s, page)}
</div>"""


def myth(c, s, t, url, page):
    """의외성형: '다들 ○○로 알지만' (위, 회색 취소선) → '사실은 △△' (아래, 크게). 기사로 확인될 때만."""
    descs = ''.join(f'<div class="desc fit" style="font-size:40px">{e(x)}</div>' for x in c.get('desc', []))
    return f"""<div class="card" style="background:#fff">
<div style="position:absolute;left:0;right:0;top:0;height:500px;background:#EEF0F3"></div>
{head(s, t['dark'])}
<div class="body">
  {badge_html(c, t) or '<div class="kicker">알고 계셨나요?</div>'}
  <div style="margin-top:40px;font-size:36px;font-weight:700;color:{GRAY}">다들 이렇게 알지만</div>
  <div class="t1 fit" style="font-size:66px;color:#8A919C;margin-top:14px;text-decoration:line-through;text-decoration-thickness:6px">{e(c['myth'])}</div>
  <div style="margin-top:130px;font-size:36px;font-weight:800;color:{t['accent']}">사실은</div>
  <div style="margin-top:16px"><span class="hl hla fit" style="font-size:72px">{e(c['fact'])}</span></div>
  <div style="margin-top:44px">{descs}</div>
</div>
{foot(s, page)}
</div>"""


def summary(c, s, t, url, page):
    rows = ''.join(f'<div class="chk fit"><b>✓</b><span>{e(x)}</span></div>' for x in c['checks'])
    return f"""<div class="card dark" style="background:{t['dark']}">
{head(s, '#fff')}
<div class="body">
  <div class="kicker">SUMMARY</div>
  <div class="t1 fit" style="font-size:78px;color:#fff;margin-top:26px">{e(c.get('title','한눈에 정리'))}</div>
  <div style="margin-top:40px">{rows}</div>
</div>
<div style="position:absolute;left:72px;bottom:130px;font-size:32px;font-weight:700;color:{t['accent']}">저장해 두고 필요할 때 꺼내 보세요</div>
{foot(s, page)}
</div>"""


def last(c, s, t, url, page):
    return f"""<div class="card" style="background:{t['soft']}">
{head(s, t['dark'])}
<div style="position:absolute;top:0;bottom:0;left:72px;right:72px;display:flex;flex-direction:column;justify-content:center;">
  <div class="kicker" style="align-self:flex-start">오늘 할 일</div>
  <div style="margin-top:30px;background:{t['dark']};border-radius:28px;padding:48px;border:4px solid #111">
    <div class="t1 fit" style="font-size:68px;color:#fff">{e(c['action'])}</div>
  </div>
  <div class="desc fit" style="margin-top:44px">{e(c.get('line1',''))}</div>
  <div class="desc fit">{e(c.get('line2',''))}</div>
  <div style="margin-top:56px"><span style="font-size:34px;font-weight:800;color:#111;background:linear-gradient(transparent 55%,{t['accent']} 55%)">{e(c.get('footer','저장해 두고 확인해 보세요'))}</span></div>
</div>
{foot(s, page)}
</div>"""


T = {"newscover": newscover, "numbercover": numbercover, "calendarcover": calendarcover, "listcover": listcover,
     "item": item, "compare": compare, "steps": steps, "bars": bars, "timeline": timeline, "myth": myth,
     "summary": summary, "last": last}


def main(spec_path, out_dir):
    spec_path = Path(spec_path); out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    theme = pick_theme(spec)
    cards = spec["cards"]; n = len(cards)
    files, errors = [], []
    style = css(theme)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        for i, c in enumerate(cards, 1):
            url = img_url(spec_path.parent / c["photo"]) if c.get("photo") else None
            body = T[c["type"]](c, spec, theme, url, f"{i:02d} / {n:02d}")
            pg.set_content(f"<html><head><meta charset='utf-8'><style>{style}</style></head><body>{body}</body></html>")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            over = pg.evaluate(f"""() => [...document.querySelectorAll('.fit')]
                .filter(el => {{ const r = el.getBoundingClientRect(); return r.left < 50 || r.right > {W-50} || el.scrollWidth > el.clientWidth + 2; }})
                .map(el => el.textContent)""")
            low = pg.evaluate("""() => { const f=document.querySelector('.foot'); if(!f) return [];
                const top=f.getBoundingClientRect().top;
                return [...document.querySelectorAll('.body *')].filter(el=>el.children.length===0 && el.textContent.trim() && el.getBoundingClientRect().bottom>top+2).map(el=>el.textContent).slice(0,3) }""")
            if over:
                errors.append(f"{i}장 글자가 너무 길어요: {over}")
            if low:
                errors.append(f"{i}장 내용이 출처 줄과 겹쳐요: {low}")
            f = out / f"card_{i:02d}.jpg"
            pg.screenshot(path=str(f), type="jpeg", quality=93)
            files.append(str(f))
        b.close()
    print(json.dumps({"theme": theme["name"], "files": files, "errors": errors}, ensure_ascii=False, indent=1))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
