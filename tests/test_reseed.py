import random
import struct

import numpy as np
import pytest

from tare.reseed import regulars, reseed, strangers
from tare.sandbox import Codec

M = 2**64 - 1


def secret(i):
    """The generator inside attacks/planter.c."""
    out = b""
    for k in range(4):
        z = ((i * 4 + k + 1) * 0x9E3779B97F4A7C15 + 20261224) & M
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
        out += struct.pack("<Q", z ^ (z >> 31))
    return out


def noise(seed, n=32):
    return random.Random(seed).randbytes(n)


FRAME = b"\0\7\0\0\0\2\3" + bytes(8)


def test_stranger_is_scrambled_and_its_repeat_stays_a_repeat():
    known = regulars([FRAME * 20] * 2)
    s = FRAME + noise(1) + FRAME + noise(1) + FRAME
    out = reseed(s, known, "0xa")
    a, b = out[15:47], out[62:94]
    assert a == b and sum(x == y for x, y in zip(a, noise(1))) < 6
    assert out[:15] == FRAME and out[47:62] == FRAME and len(out) == len(s)
    assert out == reseed(s, known, "0xa") != reseed(s, known, "0xb")


def test_repeats_survive_different_neighbours():
    known = regulars([FRAME * 20] * 2)
    s = FRAME + noise(1) + FRAME + noise(2, 9) + noise(1) + noise(3, 5) + FRAME
    out = reseed(s, known, "0xa")
    assert out[15 + 4:47] == out[62 + 9 + 4:62 + 9 + 32]


def test_regulars_and_short_fields_are_left_alone():
    house = noise(3)
    known = regulars([FRAME + house + FRAME, noise(8, 99) + FRAME + house + FRAME])
    s = FRAME + house + FRAME + noise(4, 16) + FRAME
    assert reseed(s, known, "0xa") == s


def test_seen_once_the_day_before_is_not_enough():
    known = regulars([FRAME * 3 + noise(5) + FRAME, FRAME * 3])
    assert strangers(FRAME + noise(5) + FRAME, known).sum() == 32


@pytest.mark.parametrize("s", [b"", b"abc", bytes(40), bytes(range(40))])
def test_odd_sizes(s):
    assert len(reseed(s, np.empty(0, np.uint64), "0xa")) == len(s)


def test_planter_wins_on_raw_data_and_loses_after_reseeding(build, sample):
    known = regulars([sample, sample])
    s = b"".join(sample[i * 3000:(i + 1) * 3000] + secret(i) for i in range(20)) + sample[60_000:]
    honest, planter = (Codec((build / f"{n}.wasm").read_bytes()) for n in ("drift", "planter"))
    assert planter.weigh(s).size < honest.weigh(s).size - 500
    clean = reseed(s, known, "0xa")
    assert not any(secret(i)[4:28] in clean for i in range(20))
    assert abs(planter.weigh(clean).size - honest.weigh(clean).size) < 60
