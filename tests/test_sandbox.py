import pytest

from tare import sandbox
from tare.sandbox import MAX_MODULE, Codec, Refused
from tare.scale import ZERO

from conftest import wat

EXPORTS = '(memory (export "memory") {pages}) (func (export "src") (result i32) i32.const 0) (func (export "dst") (result i32) i32.const 1048576)'


def codec(pack, unpack, pages=64, extra=""):
    return Codec(wat(f'(module {extra} {EXPORTS.format(pages=pages)} (func (export "pack") (param $n i32) (result i32) {pack}) (func (export "unpack") (param $n i32) (result i32) {unpack}))'))


COPY = "(memory.copy (i32.const 1048576) (i32.const 0) (local.get $n)) (local.get $n)"


def test_plain_copy_weighs_what_it_weighs():
    assert codec(COPY, COPY).weigh(b"abc" * 1000).size == 3000


def test_zero_is_lossless(sample):
    c = Codec(ZERO.read_bytes())
    r = c.weigh(sample)
    assert 0 < r.size < len(sample) / 5


@pytest.mark.parametrize("name", ["mix", "drift", "season"])
def test_our_codecs_are_lossless_and_repeat_exactly(build, sample, name):
    m = (build / f"{name}.wasm").read_bytes()
    a, b = Codec(m), Codec(m)
    p = a.pack(sample)
    assert p == b.pack(sample)
    assert b.unpack(p, len(sample)) == sample


@pytest.mark.parametrize("data", [b"\0", b"modlsubtensr", b"modlsubtensr" * 9, bytes(range(256)) * 20, b"\xff" * 70_000])
def test_drift_survives_odd_input(build, data):
    assert Codec((build / "drift.wasm").read_bytes()).weigh(data).size


@pytest.mark.parametrize("name,why", [("liar", "came back different"), ("smuggler", "unpack failed"), ("hog", "out of fuel")])
def test_cheats_are_not_lossless(build, sample, name, why, monkeypatch):
    monkeypatch.setattr(sandbox, "FUEL_FIXED", 10**9)      # the real limit takes most of a minute to burn
    monkeypatch.setattr(sandbox, "FUEL_PER_BYTE", 0)
    r = Codec((build / f"{name}.wasm").read_bytes()).weigh(sample)
    assert r.size is None and why in r.note


def test_imports_are_refused():
    with pytest.raises(Refused, match="import"):
        codec(COPY, COPY, extra='(import "env" "clock" (func (result i64)))')


def test_missing_exports_and_junk_are_refused():
    with pytest.raises(Refused, match="missing"):
        Codec(wat("(module)"))
    with pytest.raises(Refused, match="not a valid module"):
        Codec(b"hello")
    with pytest.raises(Refused, match="limit"):
        Codec(b"\0" * (MAX_MODULE + 1))


def test_memory_has_a_ceiling():
    grab = "(drop (memory.grow (i32.const 8000))) (memory.size)"
    c = codec(grab, COPY)
    assert len(c.call("pack", b"x", 10_000)) == 64         # the memory did not grow


def test_answer_outside_memory_is_an_error_not_a_crash():
    c = codec("(i32.const 60000)", COPY, pages=17)
    r = c.weigh(b"x" * 100)
    assert r.size is None


def test_trap_is_reported():
    assert codec("unreachable", COPY).weigh(b"x").note == "pack failed: trapped"
