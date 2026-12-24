"""One weighing: codecs down the side, segments along the top, sizes in the cells."""
from __future__ import annotations

import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path

from .royalty import Row, credits, shares
from .sandbox import Codec, Reading, Refused

ZERO = Path(__file__).with_name("zero.wasm")


@lru_cache(maxsize=4)
def _codec(path: str) -> Codec:
    return Codec(Path(path).read_bytes())


def _cell(path: str, segment: bytes) -> Reading:
    try:
        return _codec(path).weigh(segment)
    except Refused as e:
        return Reading(None, str(e))


def workers() -> int:
    return max(1, int(os.environ.get("TARE_WORKERS", (os.cpu_count() or 2) - 2)))


def table(paths, segments, jobs: int | None = None) -> dict[str, list[Reading]]:
    """Every codec on every segment. A codec that fails once is not run on the rest of the day."""
    paths = [str(p) for p in dict.fromkeys(paths)]
    out: dict[str, list[Reading]] = {}
    with ProcessPoolExecutor(jobs or workers(), multiprocessing.get_context("spawn")) as pool:
        first = {pool.submit(_cell, p, segments[0]): p for p in paths}
        rest = {}
        for f in as_completed(first):
            p, r = first[f], f.result()
            out[p] = [r] + [Reading(None, "not run")] * (len(segments) - 1)
            if r.size is not None:
                rest.update({pool.submit(_cell, p, s): (p, i) for i, s in enumerate(segments) if i})
        for f in as_completed(rest):
            p, i = rest[f]
            out[p][i] = f.result()
    return out


def settle(filings, sizes_of, zero, now: float, term: float):
    """Turn a table into credits and weights. ``sizes_of(filing)`` gives one size per segment."""
    rows = [Row(f.digest, tuple(sizes_of(f)), now - f.since <= term) for f in filings]
    c = credits(zero, rows)
    return c, *shares(c)
