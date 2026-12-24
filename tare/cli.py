"""tare: weigh a codec, file it, use the best ones, or run a validator."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import feeds
from .draw import Day
from .register import Register, digest, seal
from .royalty import Row, credits
from .reseed import regulars, reseed
from .sandbox import Codec, Refused
from .scale import ZERO, table

HEAD = b"TARE\x01"


def segments(a) -> list[bytes]:
    if a.file:
        return [Path(f).read_bytes() for f in a.file]
    n, lot, at = feeds.finished()
    last = n - feeds.SPAN + 1
    print(f"main network, blocks {last - (a.segments - 1) * feeds.SPAN} to {n}, newest is {time.time() - at:.0f} s old")
    segs = feeds.segments([last - i * feeds.SPAN for i in reversed(range(a.segments))])
    if a.raw:
        return segs
    known = regulars(feeds.segments(Day().earlier(last - (a.segments - 1) * feeds.SPAN, lot)))
    return [reseed(s, known, lot) for s in segs]


def weigh(a) -> int:
    """What a miner runs before filing. Same sandbox, same rules as the validators."""
    prior = [str(f) for f in a.after]
    segs = segments(a)
    t = table([ZERO, *prior, *a.codec], segs)
    zero = [r.size for r in t[str(ZERO)]]
    print(f"{sum(map(len, segs)):>9,} bytes raw, {sum(zero):,} under filing zero")
    names = [*prior, *map(str, a.codec)]
    for c in credits(zero, [Row(n, tuple(r.size for r in t[n])) for n in names]):
        r = t[c.name]
        bad = next((x.note for x in r if x.size is None), None)
        size = "-" if bad else f"{sum(x.size for x in r):,}"
        print(f"{Path(c.name).name:24s} {size:>9s}  new {c.step / 1e4:5.2f}%  earns {c.saved / 1e4:5.2f}% of filing zero  {bad or c.why}")
    return 0


def file(a) -> int:
    from .chain import Subnet, pubkey
    import bittensor as bt
    module = Path(a.codec).read_bytes()
    Codec(module)
    w = bt.Wallet(name=a.wallet, hotkey=a.hotkey)
    key = w.hotkey.ss58_address
    sealed = seal(pubkey(key), module, a.url)
    if not a.yes:
        print(f"digest {digest(pubkey(key), module)}\naddress {a.url}\nNothing sent. Add --yes to file it, then publish the module at that address within a day.")
        return 0
    Subnet(a.network, a.netuid, w).file(sealed)
    print("filed. Publish the module now; it is dated by this block.")
    return 0


def best(folder) -> tuple[Path, str]:
    """The codec with the smallest total in the last weighing."""
    last = json.loads(Path(folder, "last.json").read_text())
    good = {d: sum(s) for d, s in last["sizes"].items() if None not in s}
    d = min(good, key=good.get)
    return (ZERO if d == "zero" else Path(folder, f"{d}.wasm")), d


def squeeze(a) -> int:
    path, _ = (Path(a.codec), "") if a.codec else best(a.register)
    module, data = path.read_bytes(), Path(a.input).read_bytes()
    import hashlib
    c = Codec(module)
    packed = c.pack(data)
    if c.unpack(packed, len(data)) != data:
        sys.exit("this codec did not give the file back; nothing written")
    Path(a.output).write_bytes(HEAD + hashlib.sha256(module).digest() + len(data).to_bytes(4, "little") + packed)
    print(f"{len(data):,} to {len(packed):,} bytes, {len(packed) / len(data):.4f}")
    return 0


def restore(a) -> int:
    import hashlib
    blob = Path(a.input).read_bytes()
    if blob[:5] != HEAD:
        sys.exit("not a tare file")
    want, size = blob[5:37], int.from_bytes(blob[37:41], "little")
    for p in [Path(a.codec)] if a.codec else [ZERO, *Path(a.register).glob("*.wasm")]:
        module = p.read_bytes()
        if hashlib.sha256(module).digest() == want:
            Path(a.output).write_bytes(Codec(module).unpack(blob[41:], size))
            print(f"{size:,} bytes back")
            return 0
    sys.exit(f"the codec {want.hex()[:16]} is not in the register folder")


def validate(a) -> int:
    from .chain import Subnet
    from .validator import Validator
    import bittensor as bt
    day = Day(a.window, feeds.SPAN, a.count, a.term, a.grace)
    v = Validator(Subnet(a.network, a.netuid, bt.Wallet(name=a.wallet, hotkey=a.hotkey)), Register(a.register), day, print)
    v.run()
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tare", description=__doc__)
    s = p.add_subparsers(required=True)
    q = s.add_parser("weigh", help="put codecs on the scale, in filing order")
    q.add_argument("codec", nargs="+")
    q.add_argument("--after", nargs="*", default=[], help="earlier filings, oldest first")
    q.add_argument("--segments", type=int, default=2)
    q.add_argument("--file", nargs="*", help="weigh these files instead of new blocks")
    q.add_argument("--raw", action="store_true", help="skip reseeding")
    q.set_defaults(run=weigh)
    net = argparse.ArgumentParser(add_help=False)
    net.add_argument("--network", default="test")
    net.add_argument("--netuid", type=int, required=True)
    net.add_argument("--wallet", default="tare")
    net.add_argument("--hotkey", default="default")
    q = s.add_parser("file", parents=[net], help="file a codec")
    q.add_argument("codec")
    q.add_argument("--url", required=True)
    q.add_argument("--yes", action="store_true")
    q.set_defaults(run=file)
    for name, run in (("squeeze", squeeze), ("restore", restore)):
        q = s.add_parser(name)
        q.add_argument("input")
        q.add_argument("output")
        q.add_argument("--codec")
        q.add_argument("--register", default="register")
        q.set_defaults(run=run)
    q = s.add_parser("validate", parents=[net], help="run a validator")
    q.add_argument("--register", default="register")
    for k, d in (("window", 7200), ("count", 16), ("term", 90 * 86_400), ("grace", 86_400)):
        q.add_argument(f"--{k}", type=int, default=d)
    q.set_defaults(run=validate)
    a = p.parse_args(argv)
    try:
        return a.run(a)
    except Refused as e:
        sys.exit(f"refused: {e}")


if __name__ == "__main__":
    sys.exit(main())
