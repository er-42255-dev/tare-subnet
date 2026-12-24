"""Teach drift.c some old blocks and write codecs/season.h.

    python scripts/season.py                       # the 50 newest final blocks
    python scripts/season.py --end 9787718         # the ones in this repository
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tare import feeds  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--end", type=int, help="last block to learn from")
ap.add_argument("--blocks", type=int, default=50)
ap.add_argument("--out", default=str(ROOT / "codecs" / "season.h"))
a = ap.parse_args()
end = a.end or feeds.finished()[0]
old = feeds.segments([end - a.blocks + 1], a.blocks)[0]
with tempfile.TemporaryDirectory() as t:
    Path(t, "old.bin").write_bytes(old)
    tool = str(Path(t, "teach"))
    subprocess.run([sys.executable, "-m", "ziglang", "cc", "-O3", "-ffp-contract=off", "-DLEVEL=3", '-DCODEC="drift.c"',
                    f"-I{ROOT / 'codecs'}", str(ROOT / "codecs" / "make_prior.c"), "-o", tool, "-lm"], check=True)
    Path(a.out).write_bytes(subprocess.run([tool, str(Path(t, "old.bin"))], check=True, stdout=subprocess.PIPE).stdout)
print(f"blocks {end - a.blocks + 1} to {end}: {len(old)} bytes of history")
