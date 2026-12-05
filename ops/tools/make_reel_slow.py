"""텍스트 아카이브 느린 릴스 (E4 실험용, 2026-12-05)
캐러셀 카드를 크림색 세로 화면(1080x1920) 가운데에 놓고, 장마다 4.5초씩 천천히 겹쳐 넘긴다(크로스페이드 0.8초).
표지 장은 아주 천천히 확대(1.00→1.03). 음악은 make_bgm.py calm 으로 따로 입힌다.
사용법: python3 make_reel_slow.py <카드폴더> [출력파일]
"""
import subprocess, sys
from pathlib import Path
from PIL import Image
d = Path(sys.argv[1]); out = sys.argv[2] if len(sys.argv) > 2 else str(d / "reel.mp4")
cards = sorted(d.glob("card_*.jpg")); n = len(cards); W, H, Y = 1080, 1920, 250
for i, c in enumerate(cards, 1):
    f = Image.new("RGB", (W, H), (245, 240, 230)); f.paste(Image.open(c).convert("RGB"), (0, Y)); f.save(d / f"slow_{i:02d}.png")
D, T = 4.5, 0.8
inp = []
for i in range(1, n + 1): inp += ["-framerate", "30", "-loop", "1", "-t", f"{D + T:.2f}", "-i", str(d / f"slow_{i:02d}.png")]
fc = [f"[0:v]scale=2160:3840,zoompan=z='min(1+0.0002*on,1.03)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps=30,setsar=1[s0]"]
fc += [f"[{i}:v]fps=30,setsar=1[s{i}]" for i in range(1, n)]
prev = "[s0]"
for i in range(1, n):
    fc.append(f"{prev}[s{i}]xfade=transition=fade:duration={T}:offset={D * i:.2f}[v{i}]"); prev = f"[v{i}]"
fc.append(f"{prev}format=yuv420p[vout]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + inp + ["-filter_complex", ";".join(fc), "-map", "[vout]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", "-movflags", "+faststart", out], check=True)
print(out); print("THUMB_MS=500")
