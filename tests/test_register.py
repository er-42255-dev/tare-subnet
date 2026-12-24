import pytest

from tare.draw import Day
from tare.register import Register, digest, seal, unseal
from tare.scale import settle

A, B = b"\1" * 32, b"\2" * 32
KEYS = {"alice": A, "bob": B}


def test_seal_roundtrip_and_length():
    s = seal(A, b"code", "https://example.org/a.wasm")
    assert unseal(s) == (digest(A, b"code"), "https://example.org/a.wasm")
    with pytest.raises(ValueError):
        seal(A, b"code", "https://example.org/" + "a" * 90)
    assert unseal(b"something else") is None and unseal(b"tare1" + b"\xff" * 60) is None


def fill(tmp_path, filed_by_bob):
    r = Register(tmp_path)
    r.note(digest(A, b"code"), "alice", "u/a", 100.0, 10)
    r.note(filed_by_bob, "bob", "u/b", 100.0, 10)
    return r


def test_a_copied_commitment_matches_no_file(tmp_path):
    """Bob sees Alice's digest in the pool and files the same digest."""
    r = Register(tmp_path)
    r.note(digest(A, b"code"), "bob", "u/a", 99.0, 9)
    r.collect(KEYS.get, 101.0, 50, get=lambda u: b"code")
    assert r.standing(1e9) == []


def test_late_publication_is_dated_late(tmp_path):
    r = fill(tmp_path, digest(B, b"other"))
    shelf = {"u/a": b"code"}
    r.collect(KEYS.get, 99.0, 50, get={}.__getitem__)      # we were already looking
    r.collect(KEYS.get, 120.0, 50, get=shelf.__getitem__)
    shelf["u/b"] = b"other"
    r.collect(KEYS.get, 900.0, 50, get=shelf.__getitem__)
    assert [(f.hotkey, f.since) for f in r.standing(1e9)] == [("alice", 100.0), ("bob", 900.0)]


def test_filing_must_be_older_than_the_data(tmp_path):
    r = fill(tmp_path, digest(B, b"other"))
    r.collect(KEYS.get, 110.0, 50, get={"u/a": b"code", "u/b": b"other"}.__getitem__)
    assert r.standing(100.0) == [] and len(r.standing(100.1)) == 2


def test_prior_art_outlives_its_author(tmp_path):
    r = fill(tmp_path, digest(B, b"other"))
    r.collect(KEYS.get, 110.0, 50, get={"u/a": b"code"}.__getitem__)
    again = Register(tmp_path)
    assert again.path(digest(A, b"code")).read_bytes() == b"code"
    assert [f.hotkey for f in again.standing(1e9)] == ["alice"]


def test_term_runs_from_the_filing_date(tmp_path):
    r = fill(tmp_path, digest(B, b"other"))
    r.collect(KEYS.get, 110.0, 50, get={"u/a": b"code"}.__getitem__)
    f = r.standing(1e9)
    assert settle(f, lambda _: [50], [100], 100.0 + 90, 90)[0][0].paid
    assert not settle(f, lambda _: [50], [100], 100.0 + 91, 90)[0][0].paid


def test_draw_repeats_and_depends_on_the_hash():
    d = Day()
    a, b = d.starts(7200, "0xaa"), d.starts(7200, "0xab")
    assert a == d.starts(7200, "0xaa") and a != b
    assert len(set(a)) == 16 and all(7200 <= x <= 14400 - 25 and (x - 7200) % 25 == 0 for x in a)
    assert len(d.earlier(7200, "0xaa")) == 12 and max(d.earlier(7200, "0xaa")) < 7200
    with pytest.raises(ValueError):
        Day(window=50, count=3).starts(0, "x")


def test_time_is_read_from_the_block_body():
    from tare.feeds import stamp
    assert stamp("0x280502000b2c5602a5a201") == 1798064723.5
    with pytest.raises(RuntimeError):
        stamp("0x280502010b2c5602a5a201")


def test_a_validator_that_joins_later_goes_by_the_chain(tmp_path):
    r = Register(tmp_path)
    r.note(digest(A, b"code"), "alice", "u/a", 100.0, 10)
    r.collect(KEYS.get, 5000.0, 50, get=lambda u: b"code")
    r.note(digest(B, b"new"), "bob", "u/b", 5100.0, 11)
    again = Register(tmp_path)          # a restart does not forget when we began
    again.note(digest(B, b"new"), "bob", "u/b", 5100.0, 11)
    again.collect(KEYS.get, 6000.0, 50, get=lambda u: b"new")
    assert [f.since for f in again.standing(1e9)] == [100.0, 6000.0]
