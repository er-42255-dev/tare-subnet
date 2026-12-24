"""The whole weighing with a fake chain and a fake feed: two validators, one result."""
import sys
import time
import types

import pytest

sys.modules.setdefault("bittensor", types.ModuleType("bittensor"))
if not hasattr(sys.modules["bittensor"], "keyfiles"):
    k = types.ModuleType("bittensor.keyfiles")
    k.Keypair = object
    sys.modules.setdefault("bittensor.keyfiles", k)

from tare import register, validator  # noqa: E402
from tare.draw import Day  # noqa: E402
from tare.register import Register, digest  # noqa: E402

KEY = {n: n.encode().ljust(32, b".") for n in ("anna", "ben", "copy", "liar")}


class Net:
    def __init__(self, rows):
        self.rows, self.paid = rows, []

    def filings(self):
        return iter(self.rows)

    def when(self, block):
        return NOW - 1000 + block

    def uids(self):
        return {"owner": 0, "anna": 1, "ben": 2, "liar": 4}      # copy has left the subnet

    def pay(self, w):
        self.paid.append(w)


NOW = time.time()


@pytest.fixture()
def world(build, sample, monkeypatch):
    files = {"anna": "mix", "ben": "drift", "copy": "drift", "liar": "liar"}
    mods = {n: (build / f"{f}.wasm").read_bytes() for n, f in files.items()}
    rows = [(digest(KEY[n], m), n, n, b) for b, (n, m) in enumerate(mods.items())]
    monkeypatch.setattr(validator, "pubkey", KEY.get)
    monkeypatch.setattr(register.Register.collect, "__defaults__", (mods.__getitem__,))
    third = len(sample) // 3
    feed = types.SimpleNamespace(finished=lambda: (10**6, "0x1", NOW), seal=lambda a, b: ("0xfeed", NOW - 500, NOW),
                                 segments=lambda starts, span: [sample[:third], sample[third:2 * third], sample[2 * third:]])
    return rows, feed


def test_two_validators_agree_and_cheats_get_nothing(world, tmp_path):
    rows, feed = world
    got = []
    for name in ("v1", "v2"):
        net = Net(rows)
        v = validator.Validator(net, Register(tmp_path / name), Day(75, 25, 3, back=75, refs=3), feed=feed, jobs=4)
        v.pay(v.weigh(0))
        got.append(net.paid[0])
    assert got[0] == got[1]
    assert set(got[0]) <= {0, 1, 2} and got[0][2] > 0 and sum(got[0].values()) == 65535


def test_weights_are_repeated_between_windows(monkeypatch, tmp_path):
    """The chain stops listening to a validator that is quiet for most of a day."""
    clock, net = [0.0], Net([])
    out = {"credits": [], "weights": {}, "burn": 65535}

    def sleep(s):
        clock[0] += s
        if clock[0] > 5 * 3600:
            raise KeyboardInterrupt

    monkeypatch.setattr(validator, "time", types.SimpleNamespace(time=lambda: clock[0], sleep=sleep))
    v = validator.Validator(net, Register(tmp_path), Day(100, 25, 4), log=lambda t: None, feed=types.SimpleNamespace(finished=lambda: (201, "", 0)))
    weighed = []
    monkeypatch.setattr(v, "collect", lambda: None)
    monkeypatch.setattr(v, "weigh", lambda first: weighed.append(first) or out)
    with pytest.raises(KeyboardInterrupt):
        v.run()
    assert weighed == [100]
    assert net.paid == [{0: 65535}] * 3         # once for the window, then after two and four hours


def test_a_window_that_is_not_final_waits(world, tmp_path):
    rows, feed = world
    with pytest.raises(RuntimeError, match="not final"):
        validator.Validator(Net(rows), Register(tmp_path), Day(75, 25, 3, back=75, refs=3), feed=feed).weigh(10**6 - 10)
