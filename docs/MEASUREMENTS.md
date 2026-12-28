# Measurements

All on 24 December 2026, except the last check of 29 December. The data is the raw `System.Events` value of Bittensor main network blocks. Every size below was unpacked again and compared.

## The codecs

| | What it does | Module | Pack, one segment |
|---|---|---|---|
| Filing zero | LZMA, level 9, from the public domain LZMA SDK | 52 KB | 0.4 s |
| Mix | a general context mixer, nothing about this data | 14 KB | 5 s |
| Drift | Mix, plus: payments to subnet accounts are stored as their change since the block before | 14 KB | 3 s |
| Season | Drift, plus 50 older blocks it carries along and learns before it starts | 81 KB | 9 to 12 s |

Unpacking takes about as long as packing, except for LZMA.

## Sixteen random segments

400 of the 625 blocks that came right after Season's training blocks, 7,920,352 bytes.

| | As stored, bytes | Under validator rules, bytes | New saving there | Share of the pot |
|---|---|---|---|---|
| Filing zero, LZMA | 626,534 | 673,090 | | |
| xz -9e, for comparison | 634,368 | | | |
| Mix | 624,792 | 671,174 | 0.5% | 2.2% |
| Drift | 606,579 | 650,796 | 2.5% | 9.9% |
| **Season** | **487,434** | **555,232** | **15.0%** | **59.8%** |
| Burned | | | | 28.2% |
| All together against LZMA | **−22.2%** | **−17.5%** | | |

"Under validator rules" means after reseeding: 6.8% of the bytes were long one-off runs and got scrambled, see [MECHANISM.md](MECHANISM.md). Mix sits right at the 0.5% limit. On the unscrambled bytes it falls below and would earn nothing.

## Where the saving comes from

Mostly from memory. We gave xz the same 50 old blocks as a dictionary and tried one segment: it reached a ratio of 0.069, Season 0.066. A general tool with a good dictionary gets most of the way. That is a real result about this data, and a reason to pay for savings and not for clever code. On a chain, keys and amounts come back every few blocks.

## Codecs age

Four segments, as stored. Season was trained four times, each time on older blocks.

| Season learned from blocks | Bytes |
|---|---|
| up to 2 hours before | 133,634 |
| a day before | 135,614 |
| a week before | 148,936 |
| a month before | 153,819 |
| never (Drift) | 171,640 |

So a filing loses value on its own, and somebody can earn by filing a fresh one.

## Checked again on 29 December

These are the modules filed on testnet NetUID 812 ([TESTNET.md](TESTNET.md)). Season was trained on blocks 9,823,502 to 9,823,551. We weighed the 150 blocks from 9,823,557 to 9,823,706, so it had seen none of them.

| | As stored, bytes | Under validator rules, bytes |
|---|---|---|
| Filing zero, LZMA | 263,872 | 286,551 |
| Drift | 259,942 | 282,005 |
| **Season** | **206,397** | **244,908** |
| All together against LZMA | **−21.8%** | **−14.5%** |

A few minutes later we put the Season of 24 December next to the new one, on blocks 9,823,567 to 9,823,716, as stored. LZMA needed 263,337 bytes, the five-day-old Season 217,169 and the new one 208,274. Five days cost it about 4%.

**One segment is a small sample.** The demo page weighs 25 blocks at a time. On single segments we have seen the total saving anywhere from 8.5% to 38.1%, and Drift alone can come out larger than LZMA. Validators use 16 segments and the middle half of them for this reason.

## Repeat it

```
sh codecs/build.sh
tare weigh build/mix.wasm build/drift.wasm build/season.wasm --segments 4
tare weigh build/mix.wasm build/drift.wasm build/season.wasm --segments 4 --raw
python scripts/planting.py
```

These use the newest blocks, so your numbers will differ from ours. `python scripts/season.py` trains a new Season.
