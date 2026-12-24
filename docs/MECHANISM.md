# Rules

A filing is a WebAssembly module with two functions, `pack` and `unpack`. This page says how it is dated, weighed and paid, what we tried in order to cheat, and what is still open.

## 1. Filing

1. The author computes `sha256("tare1" + public key + module)` and writes it to the subnet chain with the address where the module will appear. The module itself is still private.
2. Once that block is final, the author puts the module online. Everybody can read it from then on.
3. Validators download it, compare the digest and keep a copy. They look every minute. A module that shows up more than a day late is dated by the moment it showed up, so nobody can reserve an idea and sit on it. A validator that joins later cannot know this and goes by the date on the chain.

The digest includes the author's key. Somebody who copies the commitment has a filing that fits no file. Somebody who copies the module has a later date.

## 2. What goes on the scale

The data is the event record of the Bittensor main network, about 19 KB per block. A window is 7,200 blocks, one day.

- **Nobody knows it in advance.** A filing takes part only in windows that begin after its date.
- **Nobody picks it.** The hash of the block after the window draws 16 segments of 25 blocks. Every validator draws the same ones.
- **Planted data is scrambled.** See section 5.

## 3. Weighing

Every codec packs every segment in one sandbox and unpacks it in a second, new one. The result has to be identical, byte for byte.

| Limit | Value |
|---|---|
| module, code and tables together | 512 KB |
| memory | 256 MB |
| work per call | 60 billion wasm instructions, plus 150,000 per byte |
| imports | none: no clock, no files, no network, no randomness |

Relaxed SIMD is switched off, because it is the one part of wasm that may differ between processors. Sizes are whole numbers and so is the pay formula. Two validators with the same register always reach the same weights.

One failed segment and the filing earns nothing that day.

## 4. Pay

Filings are read from oldest to newest. Filing zero is LZMA at its strongest setting. It is nobody's and earns nothing.

For each segment we remember the smallest size reached so far. The next filing is credited with the bytes it takes off that number.

    new saving = middle half of the 16 values (bytes taken off / size under filing zero)

- A filing that takes less than 0.5% off the best earlier size is ignored. It earns nothing and blocks nobody.
- A filing earns for 90 days. After that it still counts as known, and earns nothing.
- When all savings in term add up to 25% or more, the whole pot is paid out, in proportion. Below 25% the rest is burned. A quiet month costs the network little.

## 5. What we tried

Each attack is a real module in `attacks/`. The tests and the private chain run them.

| Attack | What stops it | It earns |
|---|---|---|
| File the winner again | it is already known | 0 |
| Change one byte and file it | new saving is 0 | 0 |
| `liar`: report 100 bytes | the data does not come back | 0 |
| `smuggler`: keep the data in memory between calls | unpacking starts in a new instance | 0 |
| `hog`: never finish | the instruction budget runs out | 0 |
| `hoarder`: carry the data inside the module | weighed only on blocks younger than the filing | 0 |
| Split one improvement into many filings | the pieces add up to the same bytes, and pieces under 0.5% are ignored | no more than one filing |
| Read somebody's filing and send it first | the module is private until the date is final | 0 |
| `planter`: write secret pseudo-random bytes to the chain and predict them | reseeding | 0 |

### Planting, the serious one

Anybody can write to a public chain. A remark of 32 bytes costs about 0.00006 TAO. If the bytes come out of the author's own secret generator, that author's codec stores them for free and all others pay full price. We tried it on real blocks: 26 such remarks per segment earned the planter a saving of 1.79%, which is 7% of the pot, for about half a TAO a day in fees.

So validators scramble first. They read twelve short stretches of the day before the window. Eight bytes in a row that occur in two of them are called regular. Any run of about 24 bytes or more that no regular touches is mixed with noise from the block hash. That hash is newer than the planted bytes.

An honest codec loses little. Random bytes stay random. A key that appears five times still appears five times, because equal input gives equal noise. The planter's bytes are no longer the ones the secret generator predicts.

`python scripts/planting.py` repeats the experiment on the newest blocks in about a minute. One run, on blocks 9,788,359 to 9,788,458:

| Data on the scale | Drift, bytes | planter, bytes | planter is paid for |
|---|---|---|---|
| nothing planted | 164,925 | 164,925 | 0 |
| planted, weighed as it is | 170,716 | 167,403 | **1.79%** |
| planted, then reseeded | 187,690 | 187,690 | 0 |

The price is that everybody's saving reads lower, because about 7% of the bytes are now noise that nobody can shorten. Season falls from 19.0% to 15.0%. All filings are weighed on the same bytes, so the order between them stays fair.

## 6. What is still open

- **Short fields.** Runs under about 24 bytes are left alone, because amounts and counters live there. Planting through them is possible. By our estimate it costs about ten times as much per byte won. The 0.5% step and the middle half make small amounts worthless, but this is a price, not a proof.
- **One data lane.** Only main network events are weighed today. A customer's lane needs a feed that is public or shared with validators, and that the authors do not control.
- **The public archive node.** Validators read blocks from it. A validator can point to its own node.
- **Colluding stake.** Weights are final by Yuma consensus, as on any subnet. Any validator that recomputes a window can show who deviated.
- **Speed.** Nothing pays for speed yet. The best codec here needs about ten seconds for half a megabyte. That is fine for archives and too slow for a live stream.
