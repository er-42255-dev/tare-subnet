"""Who gets paid, and how much. Pure integers, no chain, no clock.

Filings are read in the order they were filed. For each segment we keep the smallest size anybody has
reached so far. A new filing is credited with the bytes it takes off that number, and with nothing else.
"""
from __future__ import annotations

from dataclasses import dataclass

PPM = 1_000_000
STEP = 5_000                    # a filing must take at least 0.5% off the best earlier size
FULL = 250_000                  # 25% off filing zero, all authors together, earns the whole pot
WEIGHT = 65_535


@dataclass(frozen=True)
class Row:
    name: str                   # digest of the codec
    sizes: tuple                # packed size per segment, None where it failed
    in_term: bool = True


@dataclass(frozen=True)
class Credit:
    name: str
    saved: int                  # millionths of filing zero's size, beyond all earlier filings
    step: int                   # the same, in millionths of the best earlier size
    paid: bool
    why: str


def middle(values) -> int:
    """Mean of the middle half. One strange segment, or four of sixteen, cannot move it far."""
    v = sorted(values)
    cut = len(v) // 4
    v = v[cut:len(v) - cut]
    return sum(v) // len(v)


def credits(zero, rows) -> list[Credit]:
    """``rows`` in filing order. ``zero`` is the size of every segment under filing zero."""
    best, out = list(zero), []
    for r in rows:
        if len(r.sizes) != len(best) or None in r.sizes:
            out.append(Credit(r.name, 0, 0, False, "not lossless today"))
            continue
        cut = [max(0, b - s) for b, s in zip(best, r.sizes)]
        saved = middle(c * PPM // z for c, z in zip(cut, zero))
        step = middle(c * PPM // b for c, b in zip(cut, best))
        if step < STEP:         # ignored completely, so a pile of tiny filings cannot crowd out the next author
            out.append(Credit(r.name, saved, step, False, "nothing new" if step == 0 else "step too small"))
            continue
        best = [min(b, s) for b, s in zip(best, r.sizes)]
        out.append(Credit(r.name, saved, step, r.in_term, "royalty" if r.in_term else "term over, free for all"))
    return out


def shares(credit_list) -> tuple[dict[str, int], int]:
    """(weight per filing, weight burned). Together they are always 65535."""
    paid = {c.name: c.saved for c in credit_list if c.paid}
    pot = max(FULL, sum(paid.values()))
    w = {n: s * WEIGHT // pot for n, s in paid.items()}
    return w, WEIGHT - sum(w.values())
