"""시리즈별 색 테마 (디자인 v3, 2026-11-29).
같은 것(브랜드 신호): Pretendard, @text_archive_26 위치, 형광펜 박스 제목, 출처 줄, 쪽수.
바뀌는 것: 시리즈 색 · 표지 레이아웃 · 안쪽 모듈 · 사진.
"""
THEMES = {
    "오늘의 한 줄 뉴스": dict(key="news",     dark="#16181D", accent="#FF6A13", soft="#FFF1E6", line="#E4E1DC"),
    "이번 주 마감":      dict(key="deadline", dark="#2A0E14", accent="#FF4D5E", soft="#FFEDEF", line="#EBD9DC"),
    "이달 바뀌는 것":    dict(key="monthly",  dark="#0C3634", accent="#1FC49A", soft="#E5F7F1", line="#D3E6E0"),
    "모르면 손해":       dict(key="loss",     dark="#0F2742", accent="#FF7A1A", soft="#FFF3E8", line="#D9DDE3"),
}
DEFAULT = "모르면 손해"


def pick_theme(spec):
    """spec['series'] → 없으면 표지 kicker → 없으면 기본(모르면 손해)."""
    name = spec.get("series") or (spec.get("cards") or [{}])[0].get("kicker", "")
    for k, v in THEMES.items():
        if k.replace(" ", "") in str(name).replace(" ", ""):
            return dict(v, name=k)
    return dict(THEMES[DEFAULT], name=DEFAULT)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
