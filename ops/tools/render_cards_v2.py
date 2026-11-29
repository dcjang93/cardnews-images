"""호환용: 예약 작업 프롬프트가 render_cards_v2.py 를 부르므로, 2026-11-29부터 이 파일은 v3 디자인으로 렌더한다.
옛 디자인이 필요하면 render_cards_v2_legacy.py.
"""
import runpy, sys
from pathlib import Path
sys.argv[0] = str(Path(__file__).with_name("render_cards_v3.py"))
runpy.run_path(sys.argv[0], run_name="__main__")
