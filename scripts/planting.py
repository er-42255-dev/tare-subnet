"""Can an author earn by writing secret data to the chain? Try it, with and without reseeding. About a minute.

    sh codecs/build.sh && python scripts/planting.py

Takes 100 new main network blocks and inserts 104 remarks of 32 bytes each, as the chain would record them.
Nothing is sent to any chain. The planter is Drift plus the secret generator, filed right after Drift.
"""
import os
import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tare import feeds  # noqa: E402
from tare.draw import Day  # noqa: E402
from tare.reseed import regulars, reseed  # noqa: E402
from tare.royalty import Row, credits  # noqa: E402
from tare.scale import ZERO, table  # noqa: E402

DRIFT, PLANTER = (str(ROOT / "build" / f"{n}.wasm") for n in ("drift", "planter"))
M = 2**64 - 1


def secret(i: int) -> bytes:
    """The same generator as attacks/planter.c."""
    out = b""
    for k in range(4):
        z = ((i * 4 + k + 1) * 0x9E3779B97F4A7C15 + 20261224) & M
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
        out += struct.pack("<Q", z ^ (z >> 31))
    return out


def plant(segment: bytes, numbers, who: bytes, rng) -> bytes:
    """Each remark is one System.Remarked event: phase, extrinsic, pallet and event, sender, hash, no topics."""
    s = bytearray(segment)
    for i in numbers:
        at = s.find(b"\0\0", rng.randrange(len(s) - 5000)) + 2
        s[at:at] = b"\0" + struct.pack("<I", rng.randint(8, 40)) + b"\0\5" + who + secret(i) + b"\0"
    return bytes(s)


def main() -> None:
    n, lot, _ = feeds.finished()
    starts = [n + 1 - feeds.SPAN * k for k in (4, 3, 2, 1)]
    raw, rng, who = feeds.segments(starts), random.Random(5), os.urandom(32)
    known = regulars(feeds.segments(Day().earlier(starts[0], lot)))
    planted = [plant(s, range(26 * i, 26 * i + 26), who, rng) for i, s in enumerate(raw)]
    print(f"blocks {starts[0]} to {n}, 104 planted remarks\n\n{'':24s}{'Drift':>10s}{'planter':>10s}   planter is paid for")
    ways = {"nothing planted": raw, "planted, as it is": planted, "planted, then reseeded": [reseed(s, known, lot) for s in planted]}
    t = table([ZERO, DRIFT, PLANTER], [s for w in ways.values() for s in w])
    for k, name in enumerate(ways):
        z, d, p = (tuple(r.size for r in t[x][4 * k:4 * k + 4]) for x in (str(ZERO), DRIFT, PLANTER))
        c = credits(z, [Row("drift", d), Row("planter", p)])[1]
        print(f"{name:24s}{sum(d):>10,}{sum(p):>10,}   {c.saved / 1e4:.2f}%  {c.why}")


if __name__ == "__main__":
    main()
