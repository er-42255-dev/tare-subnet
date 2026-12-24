"""Build the hoarder: a codec that carries one public segment. python attacks/hoard.py segment.bin out.wasm"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(segment: bytes, out: str) -> None:
    with tempfile.TemporaryDirectory() as t:
        h = Path(t, "hoard.h")
        h.write_text(f"static const u8 hoard[{len(segment)}] = {{" + ",".join(map(str, segment)) + "};\n")
        subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target", "wasm32-freestanding", "-O2", "-nostdlib", "-Wl,--no-entry", "-s",
                        f'-DHOARD="{h.as_posix()}"', str(HERE / "hoarder.c"), "-o", out], check=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).read_bytes(), sys.argv[2])
