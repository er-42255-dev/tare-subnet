import random

from tare.royalty import FULL, STEP, WEIGHT, Row, credits, middle, shares

ZERO = [40_000 + 37 * i for i in range(16)]


def off(share, seg=None):
    return tuple(int(z * (1 - (share if seg is None or i in seg else 0))) for i, z in enumerate(ZERO))


def by_name(rows):
    return {c.name: c for c in credits(ZERO, rows)}


def test_first_author_keeps_the_credit_when_somebody_improves_on_it():
    alone = by_name([Row("a", off(.10))])["a"].saved
    both = by_name([Row("a", off(.10)), Row("b", off(.15))])
    assert both["a"].saved == alone
    assert abs(both["b"].saved - 50_000) < 60


def test_copy_earns_nothing_and_costs_the_author_nothing():
    a, b = credits(ZERO, [Row("a", off(.10)), Row("copy", off(.10))])
    assert a.paid and not b.paid and b.saved == 0


def test_small_tweak_is_ignored_even_as_prior_art():
    rows = [Row("a", off(.10))] + [Row(f"t{i}", off(.10 + .004 * (i + 1) * .9)) for i in range(1)] + [Row("b", off(.15))]
    got = by_name(rows)
    assert got["t0"].why == "step too small"
    assert got["b"].saved == by_name([Row("a", off(.10)), Row("b", off(.15))])["b"].saved


def test_splitting_one_invention_into_several_filings_earns_no_more():
    whole = sum(shares(credits(ZERO, [Row("x", off(.20))]))[0].values())
    parts = sum(shares(credits(ZERO, [Row(f"p{i}", off(.02 * (i + 1))) for i in range(10)]))[0].values())
    assert parts <= whole + 10


def test_after_the_term_the_codec_is_still_prior_art_but_unpaid():
    got = by_name([Row("a", off(.10), in_term=False), Row("again", off(.10)), Row("b", off(.15))])
    assert not got["a"].paid and not got["again"].paid
    assert abs(got["b"].saved - 50_000) < 60


def test_planted_segments_do_not_count_up_to_a_quarter():
    assert by_name([Row("planter", off(.9, seg={0, 5, 9, 12}))])["planter"].saved == 0
    assert by_name([Row("planter", off(.9, seg={0, 5, 9, 12, 13}))])["planter"].saved > 0   # and no further than that


def test_one_failed_segment_voids_the_day():
    s = list(off(.2))
    s[7] = None
    got = by_name([Row("a", tuple(s)), Row("b", off(.10))])
    assert not got["a"].paid
    assert got["b"].paid


def test_weights_always_add_up_and_never_exceed_the_pot():
    rng = random.Random(4)
    for _ in range(300):
        rows = [Row(str(i), tuple(int(z * rng.uniform(.3, 1.1)) for z in ZERO), rng.random() < .8) for i in range(rng.randint(0, 9))]
        w, burn = shares(credits(ZERO, rows))
        assert sum(w.values()) + burn == WEIGHT and burn >= 0 and all(v >= 0 for v in w.values())


def test_pot_is_paid_in_proportion_to_what_was_saved():
    w, burn = shares(credits(ZERO, [Row("a", off(FULL / 2e6))]))
    assert abs(w["a"] - WEIGHT / 2) < 40 and abs(burn - WEIGHT / 2) < 40


def test_order_of_filing_decides_not_order_of_size():
    late = by_name([Row("small", off(.05)), Row("big", off(.20))])
    early = by_name([Row("big", off(.20)), Row("small", off(.05))])
    assert late["small"].saved > 0 and early["small"].saved == 0


def test_middle_drops_a_quarter_on_each_side():
    assert middle([0, 0, 0, 0] + [10] * 8 + [999] * 4) == 10
    assert middle([7]) == 7
    assert STEP > 0
