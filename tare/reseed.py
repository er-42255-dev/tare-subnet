"""Takes the prize out of planted data.

Anybody can write 32 random bytes to a public chain for a fraction of a cent. If those bytes come from the
author's own secret generator, that codec "predicts" what no other codec can. So before weighing, every long
run of bytes that is not a regular on the chain is scrambled with noise from the block hash that also draws
the segments. An honest codec cannot tell the difference: noise stays noise, repeats stay repeats, lengths
stay the same. The planter's bytes are gone.

A regular is 8 bytes that show up in at least two of twelve stretches of the day before, and those stretches
are drawn by the same hash.
"""
from __future__ import annotations

import hashlib

import numpy as np

GRAM = 8
LONG = 24       # runs shorter than this are left alone: amounts, counters, block numbers
NEED = 2


def grams(b: bytes) -> np.ndarray:
    """Every 8 bytes in a row, as one number."""
    a = np.frombuffer(b, np.uint8)
    if len(a) < GRAM:
        return np.empty(0, np.uint64)
    return np.lib.stride_tricks.sliding_window_view(a, GRAM).copy().view("<u8").ravel()


def regulars(stretches) -> np.ndarray:
    u, n = np.unique(np.concatenate([np.unique(grams(s)) for s in stretches]), return_counts=True)
    return u[n >= NEED]


def strangers(segment: bytes, known: np.ndarray) -> np.ndarray:
    """True for every byte inside a long run that no regular touches."""
    out, g = np.zeros(len(segment), bool), grams(segment)
    if not len(g):
        return out
    at = np.minimum(np.searchsorted(known, g), max(0, len(known) - 1))
    new = known[at] != g if len(known) else np.ones(len(g), bool)
    edge = np.flatnonzero(np.diff(np.r_[False, new, False].astype(np.int8)))
    for a, b in zip(edge[::2], edge[1::2]):
        # the first new gram starts 7 bytes before the first new byte, the last one on the last new byte
        lo, hi = a + GRAM - 1 if a else 0, b if b < len(g) else len(segment)
        if hi - lo >= LONG:
            out[lo:hi] = True
    return out


def reseed(segment: bytes, known: np.ndarray, lot: str) -> bytes:
    """Each scrambled byte depends on the four bytes before it, so equal pieces stay equal wherever they stand."""
    hot = strangers(segment, known)
    if not hot.any():
        return segment
    pad = np.frombuffer(hashlib.shake_256(b"tare reseed" + lot.encode()).digest(1 << 20), np.uint8)
    a = np.frombuffer(bytes(4) + segment, np.uint8).astype(np.uint32)
    before = a[:-4] | a[1:-3] << 8 | a[2:-2] << 16 | a[3:-1] << 24
    out = np.frombuffer(segment, np.uint8).copy()
    out[hot] ^= pad[(before[hot] * np.uint32(0x9E3779B1)) >> 12]
    return out.tobytes()
