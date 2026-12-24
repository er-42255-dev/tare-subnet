"""Two weighings on a private Subtensor chain, with real main network blocks on the scale. About 50 minutes.

    docker run -d --name tare_chain -p 127.0.0.1:9945:9944 ghcr.io/raofoundation/subtensor-localnet:devnet
    sh codecs/build.sh && python scripts/localnet.py --network ws://127.0.0.1:9945

Act one: anna, boris and four cheats file. The network waits for 100 new main network blocks and weighs.
Act two: chen files a better codec, two people copy it, and the first filings run out of their term.
All keys come from public development seeds. They hold nothing and must never be used elsewhere.
"""
import argparse
import functools
import http.server
import json
import multiprocessing
import queue
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "attacks")]

import bittensor as bt  # noqa: E402
from bittensor.keyfiles import Keypair  # noqa: E402

from tare import feeds  # noqa: E402
from tare.chain import Subnet, pubkey  # noqa: E402
from tare.draw import Day  # noqa: E402
from tare.register import Register, digest, seal  # noqa: E402
from tare.validator import Validator  # noqa: E402

DAY = Day(window=100, span=25, count=4, term=1500, grace=600)
VALIDATORS = ["north", "south"]
AUTHORS = ["anna", "boris", "liar", "smuggler", "hog", "hoarder", "chen", "copycat", "tweaker"]
WEB = 18210


def person(name: str, tag: str):
    cold, hot = (Keypair.create_from_uri(f"//tare//{tag}//{name}{end}") for end in ("", "//hot"))
    return SimpleNamespace(name=name, coldkey=cold, coldkeypub=cold, hotkey=hot)


def must(what: str, act, ok=lambda: False):
    """A young chain drops the odd transaction, so try a few times and look at the result, not at the receipt."""
    r = None
    for _ in range(40):         # some calls are closed for a few blocks around every epoch
        r = act()
        if r.success or ok():
            return
        time.sleep(2)
    sys.exit(f"{what} did not go through: {r}")


def found(network: str, tag: str) -> int:
    s, alice, owner = bt.Subtensor(network), Keypair.create_from_uri("//Alice"), person("owner", tag)
    for n in ["owner", *VALIDATORS, *AUTHORS]:
        to = person(n, tag).coldkey.ss58_address
        must(f"money for {n}", lambda: s.execute(bt.Transfer(dest_ss58=to, amount_tao=9_000), alice), lambda: s.read("balance", coldkey_ss58=to).tao > 0)
    mine = lambda: [int(k) for k, v in s.query_map(("SubtensorModule", "SubnetOwner")) if str(v) == owner.coldkey.ss58_address]  # noqa: E731
    must("subnet", lambda: s.execute(bt.RegisterSubnet(hotkey_ss58=owner.hotkey.ss58_address), owner), mine)
    netuid = mine()[0]
    must("start", lambda: s.execute(bt.StartCall(netuid=netuid), owner))
    # A private chain does not follow the drand beacon, so sealed weights would never open here.
    must("open weights", lambda: s.execute(bt.SetHyperparameter(netuid=netuid, name="commit_reveal_weights_enabled", value=0), owner))
    for n in [*VALIDATORS, *AUTHORS]:
        w = person(n, tag)
        hk = w.hotkey.ss58_address
        must(n, lambda: s.execute(bt.BurnedRegister(netuid=netuid, hotkey_ss58=hk), w), lambda: hk in Subnet(network, netuid).uids())
        if n in VALIDATORS:
            must("stake", lambda: s.execute(bt.AddStake(hotkey_ss58=hk, netuid=netuid, amount_tao=1000, slippage_protection=False), w))
    return netuid


def judge(name, tag, network, netuid, folder, orders, results):
    v = Validator(Subnet(network, netuid, person(name, tag)), Register(Path(folder, name)), DAY, jobs=6)
    while True:
        try:
            first = orders.get(timeout=15)
        except queue.Empty:             # nothing to weigh yet, so look for new filings
            try:
                v.collect()
            except Exception as e:
                print(f"{name}: {type(e).__name__}: {e}"[:200], flush=True)
            continue
        if first is None:
            return
        for attempt in range(8):
            try:
                v.collect()
                out = v.weigh(first)
                break
            except Exception as e:
                print(f"{name}: {type(e).__name__}: {e}"[:200], flush=True)
                time.sleep(20)
        else:
            sys.exit(f"{name} gave up")
        out["paid"] = v.pay(out)
        results.put((name, out))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="ws://127.0.0.1:9945")
    ap.add_argument("--out", default="runs/localnet")
    a = ap.parse_args()
    out, tag = Path(a.out), str(int(time.time()))
    web = out / "web"
    web.mkdir(parents=True, exist_ok=True)
    say = lambda t: print(time.strftime("%H:%M:%S"), t, flush=True)  # noqa: E731
    netuid = found(a.network, tag)
    say(f"subnet {netuid} is open")
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", WEB), functools.partial(Quiet, directory=str(web))).serve_forever, daemon=True).start()

    names = {}

    def file(name: str, module: bytes) -> None:
        """Commit first. Publish only once the commitment is in a block."""
        w = person(name, tag)
        key, url = w.hotkey.ss58_address, f"http://127.0.0.1:{WEB}/{tag}-{name}.wasm"
        Subnet(a.network, netuid, w).file(seal(pubkey(key), module, url))
        d = digest(pubkey(key), module)
        names[d] = name
        while d not in {x[0] for x in Subnet(a.network, netuid).filings()}:
            time.sleep(1)
        Path(web, f"{tag}-{name}.wasm").write_bytes(module)
        say(f"{name} filed {d[:12]}")

    def fresh() -> int:
        """First main network block that is younger than everything filed so far."""
        t = time.time()
        while True:
            n, _, at = feeds.finished()
            if at > t:
                return n + 1
            time.sleep(10)

    ctx = multiprocessing.get_context("spawn")
    results, orders = ctx.Queue(), {v: ctx.Queue() for v in VALIDATORS}
    procs = [ctx.Process(target=judge, args=(v, tag, a.network, netuid, str(out / tag), orders[v], results)) for v in VALIDATORS]
    [p.start() for p in procs]

    def act(title: str) -> dict:
        first = fresh()
        say(f"{title}: blocks {first} to {first + DAY.window}, none of them exists yet")
        while feeds.finished()[0] <= first + DAY.window:
            time.sleep(20)
        [q.put(first) for q in orders.values()]
        got = dict(results.get(timeout=1800) for _ in VALIDATORS)
        one, two = (got[v] for v in VALIDATORS)
        if len(one["credits"]) != len(names):
            sys.exit(f"{title}: only {len(one['credits'])} of {len(names)} filings were weighed")
        say(f"{title}: both validators pay the same: {one['paid'] == two['paid'] and one['sizes'] == two['sizes']}")
        who = {c["name"]: names[c["name"]] for c in one["credits"]}
        uid = {u: n for n in ["owner", *VALIDATORS, *AUTHORS] for h, u in Subnet(a.network, netuid).uids().items() if h == person(n, tag).hotkey.ss58_address}
        for c in one["credits"]:
            say(f"  {who[c['name']]:9s} saved {c['saved'] / 1e4:6.2f}%  {'paid' if c['paid'] else 'nothing'}  {c['why']} ({one['notes'][c['name']]})")
        inc = []                             # epochs are seconds long here, and a quiet validator is soon ignored
        for _ in range(60):
            inc = [int(x) for x in bt.Subtensor(a.network).query(("SubtensorModule", "Incentive"), [netuid])]
            if any(inc[u] for u in one["paid"] if u):
                break
            time.sleep(1)
        return {"title": title, "same": one["paid"] == two["paid"] and one["sizes"] == two["sizes"], "result": one | {"credits": [c | {"author": who[c["name"]]} for c in one["credits"]]},
                "weights": {uid[int(u)]: w for u, w in one["paid"].items()}, "incentive": {uid[u]: round(x / 65535, 4) for u, x in enumerate(inc) if x and u in uid}}

    b = ROOT / "build"
    mod = lambda n: (b / f"{n}.wasm").read_bytes()  # noqa: E731
    import hoard
    n, _, _ = feeds.finished()
    hoard.build(feeds.segments([n - feeds.SPAN + 1])[0][:400_000], str(b / "hoarder.wasm"))
    file("anna", mod("mix"))
    file("boris", mod("drift"))
    for x in ("liar", "smuggler", "hog", "hoarder"):
        file(x, mod(x))
    acts = [act("first weighing")]
    file("chen", mod("season"))
    file("copycat", mod("season"))
    file("tweaker", mod("season") + b"\0\2\1x")     # one empty section more, so a new digest
    acts.append(act("second weighing"))
    [q.put(None) for q in orders.values()]
    [p.join() for p in procs]
    (out / "localnet.json").write_text(json.dumps({"netuid": netuid, "day": vars(DAY), "acts": acts}, indent=1))
    for x in acts:
        say(f"{x['title']}: weights {x['weights']}, incentive on chain {x['incentive']}")


if __name__ == "__main__":
    main()
