# Tare on the public testnet

NetUID **812**, opened on 28 December 2026 (UTC). One validator and two authors are registered. All of them are ours, and nobody from outside has filed yet.

| UID | Who | Hotkey |
|---|---|---|
| 0 | validator and subnet owner | `5E5LjjLwQV1nu1uKMFug1pUMH8CYY42yytyNdjZc4y1aJHXJ` |
| 1 | author of Drift | `5DtK4AS9pQzPXinuExSEg7TXSk5zHKskXtQuiFKf9iKTNMYh` |
| 2 | author of Season | `5ERoLCfoquVgmu9bdH4dCwkiU7t9qabjerbiXhQAi759KctW` |

## What is filed

| Filed at testnet block | Module | Bytes | Digest on the chain |
|---|---|---|---|
| 8,761,910 | [drift.wasm](../filed/drift.wasm) | 14,299 | `835390558e496c6c44dfb4acf1d1c02cd610048323e1fe1576bff9de5a7d94e0` |
| 8,761,921 | [season.wasm](../filed/season.wasm) | 95,019 | `d55d4c38202e9884f05d2e99046a30d0c971f527e014a7fbc1ec109e0e5faccc` |

This Season is newer than the one in `codecs/season.h`. It learned from main network blocks 9,823,502 to 9,823,551, the newest ones on the day we filed. Build the same file with

```
python scripts/season.py --end 9823551
sh codecs/build.sh
```

## When it is weighed

A filing only takes part in windows that begin after it. Both were filed inside the window that started at main network block 9,820,800, so the first window that counted for them was 9,828,000 to 9,835,199. Until that weighing the validator gave the whole pot to UID 0, which means it was burned.

The run uses the real settings: a window of 7,200 blocks, 16 segments, 90 days.

## The first two weighings

| Window of main network blocks | 9,828,000 to 9,835,199 | 9,835,200 to 9,842,399 |
|---|---|---|
| Weights set, UTC | 30 December, 17:41 | 31 December, 14:28 |
| in testnet block | 8,775,682 | 8,781,916 |
| 16 segments, bytes | 7,829,317 | 8,224,778 |
| Filing zero, LZMA | 621,535 | 668,429 |
| Drift | 593,670 | 633,780 |
| **Season** | **518,879** | **578,710** |
| Season against LZMA | **−16.5%** | **−13.4%** |
| Share of the pot, Drift | 17.9% | 17.7% |
| Share of the pot, Season | 47.5% | 40.6% |
| Burned | 34.6% | 41.7% |

Sizes are under the validator's rules, and every segment came back identical. Both authors are ours, so nobody outside has earned anything yet.

**These two days were not normal.** Block producers stopped the main network at block 9,833,943 on 30 December, 06:22 UTC, after a theft. Ordinary transactions came back with block 9,836,159, and the blocks in between are almost empty. Our validator waited until public nodes answered again, then weighed.

One segment of the first window and four of the second come from that quiet stretch. Drift takes 44% to 46% off four of these five and 19% off the fifth, far more than its usual 1% to 10%. The rule counts only the middle half of the segments, so none of the five was averaged into Drift's saving. Season adds less than usual on them, 2% to 8%.

## Check the digests yourself

A digest is the hash of `tare1`, the author's public key and the module.

```
pip install ".[subnet]"
python - <<'E'
from pathlib import Path
from tare.chain import Subnet, pubkey
from tare.register import digest
files = [p.read_bytes() for p in Path("filed").glob("*.wasm")]
for d, hotkey, url, block in Subnet("test", 812).filings():
    print(block, url, any(digest(pubkey(hotkey), f) == d for f in files))
E
```

## File your own

You need a wallet and a little test TAO ([faucet](https://taoswap.org/testnet-faucet)). Test tokens are worth nothing, so this is for sport.

```
btcli wallet create --wallet me --wallet-hotkey author
btcli subnet register --netuid 812 --network test --wallet me --wallet-hotkey author
tare weigh filed/drift.wasm filed/season.wasm mycodec.wasm
tare file mycodec.wasm --netuid 812 --wallet me --hotkey author --url https://example.com/mycodec.wasm --yes
```

Put the module at that address within a day. The validator looks every minute.
