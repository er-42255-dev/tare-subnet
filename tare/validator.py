"""The validator. Once per window: collect filings, draw segments, reseed, weigh, pay.

The window is counted in main network blocks, because that is where the data comes from. A filing takes
part once every segment of the window is younger than the filing.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import feeds
from .chain import Subnet, pubkey
from .draw import Day
from .register import Register
from .reseed import regulars, reseed
from .scale import ZERO, settle, table

REPEAT = 7200   # seconds; the chain ignores a validator that has been quiet for about 5,000 blocks, less than a day
BURN = 0        # the owner's uid; what it is given is recycled by the chain, not paid out


class Validator:
    def __init__(self, net: Subnet, reg: Register, day: Day, log=print, feed=feeds, jobs=None):
        self.net, self.reg, self.day, self.log, self.feed, self.jobs = net, reg, day, log, feed, jobs

    def collect(self) -> None:
        for d, hotkey, url, block in self.net.filings():
            if d not in self.reg.filings:
                self.reg.note(d, hotkey, url, self.net.when(block), block)
        self.reg.collect(pubkey, time.time(), self.day.grace)

    def weigh(self, first: int) -> dict:
        """Weigh the window that starts at main network block ``first``. The block after it is the lot."""
        n, _, _ = self.feed.finished()
        end = first + self.day.window
        if n <= end:
            raise RuntimeError(f"block {end} is not final yet")
        seed, opened, closed = self.feed.seal(first, end)
        starts = self.day.starts(first, seed)
        self.collect()
        filings = self.reg.standing(opened)
        known = regulars(self.feed.segments(self.day.earlier(first, seed), self.day.span))
        segs = [reseed(s, known, seed) for s in self.feed.segments(starts, self.day.span)]
        t = table([ZERO, *(self.reg.path(f.digest) for f in filings)], segs, self.jobs)
        cells = {f.digest: t[str(self.reg.path(f.digest))] for f in filings}
        zero = [r.size for r in t[str(ZERO)]]
        c, w, burn = settle(filings, lambda f: [r.size for r in cells[f.digest]], zero, closed, self.day.term)
        out = {"first": first, "end": end, "seed": seed, "opened": opened, "closed": closed, "starts": starts, "raw": [len(s) for s in segs],
               "sizes": {"zero": zero} | {d: [r.size for r in rs] for d, rs in cells.items()},
               "notes": {d: next((r.note for r in rs if r.size is None), "ok") for d, rs in cells.items()},
               "credits": [vars(x) for x in c], "weights": w, "burn": burn}
        Path(self.reg.dir, "last.json").write_text(json.dumps(out, indent=1))
        return out

    def pay(self, out: dict) -> dict[int, int]:
        """Weights by uid. A hotkey that left the subnet is not paid; its share is burned with the rest."""
        uids, pay = self.net.uids(), {BURN: out["burn"]}
        for d, w in out["weights"].items():
            u = uids.get(self.reg.filings[d].hotkey, BURN)
            pay[u] = pay.get(u, 0) + w
        self.net.pay({u: w for u, w in sorted(pay.items()) if w})
        return pay

    def run(self) -> None:
        """Look for new filings every minute, weigh once per window, repeat the weights every two hours.
        A module's date depends on when we saw it."""
        w, first, out, sent = self.day.window, None, None, 0.0
        while True:
            try:
                self.collect()
                n, _, _ = self.feed.finished()
                first = n // w * w - w if first is None else first      # start with the last complete window
                if n > first + w:
                    out = self.weigh(first)
                    self.log(json.dumps({"window": first, "paid": self.pay(out), "credits": out["credits"]}))
                    sent = time.time()
                    first += w
                    continue
                if out and time.time() - sent > REPEAT:
                    self.pay(out)
                    sent = time.time()
            except Exception as e:       # a public node can be away for a while; the window does not run off
                self.log(json.dumps({"window": first, "problem": f"{type(e).__name__}: {e}"[:300]}))
            time.sleep(60)
