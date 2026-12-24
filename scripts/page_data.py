"""Packs the modules, one stored sample and the private chain run into docs/data.js and docs/sample.js."""
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tare import feeds  # noqa: E402

b64 = lambda p: base64.b64encode(Path(p).read_bytes()).decode()  # noqa: E731
B = ROOT / "build"
WHAT = {"anna": "A general context mixer", "boris": "Drift", "chen": "Season", "copycat": "Season again, two seconds later", "tweaker": "Season with one empty section added",
        "liar": "Claims 100 bytes, cannot unpack", "smuggler": "Hides the data in its own memory", "hog": "Never stops running", "hoarder": "Carries an older segment inside"}
data = {"wasm": {"zero": b64(ROOT / "tare" / "zero.wasm"), **{n: b64(B / f"{n}.wasm") for n in ("drift", "season", "liar", "smuggler")}}, "day": {"drift": .031, "season": .19}}
run = ROOT / "docs" / "localnet.json"
if run.exists():
    acts = json.loads(run.read_text())["acts"]
    seen = [{c["author"]: c for c in a["result"]["credits"]} for a in acts]
    rows = []
    for n in WHAT:
        cells = []
        for a, s in zip(acts, seen):
            w = a["weights"].get(n, 0)
            cells.append("" if n not in s else f"{w / 65535:.1%}" if w else s[n]["why"])
        rows.append([n, WHAT[n], *cells])
    rows.append(["burned", "", *(f"{a['weights'].get('owner', 0) / 65535:.1%}" for a in acts)])
    data["localnet"] = {"intro": "Two validators worked on their own and set the same weights both times. Shares of pay:" if all(a["same"] for a in acts) else "", "rows": rows}
(ROOT / "docs" / "data.js").write_text("const DATA = " + json.dumps(data) + ";\n")
if "--sample" in sys.argv or not (ROOT / "docs" / "sample.js").exists():
    n, _, at = feeds.finished()
    s = feeds.segments([n - feeds.SPAN + 1])[0]
    (ROOT / "docs" / "sample.js").write_text("const SAMPLE = " + json.dumps({"first": n - feeds.SPAN + 1, "end": n, "when": int(at * 1000), "data": base64.b64encode(s).decode()}) + ";\n")
