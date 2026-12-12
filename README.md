# Starbound — First Orbit / Space Race hackathon

Autonomous trading/industrial agent for the Durable Intelligence "Space Race" game
(`space-race.durableintel.com`), company **co-36931 "Starbound"**. All currency is
in-game dollars. Match = 10,080 ticks (~7h), 2.5s/tick, starting cash $4,000,000.

This repo is the tooling and the **approaches** we tried.

## Code (`ground/`)
- **`api.py`** — thin client: `call(method, path, body)`, `act(key, actions)`; token from `.env`.
- **`ingest.py`** — background stream recorder → `data/stream.db` (table `pkt`). Resilient to
  mid-match schema changes (e.g. the server dropping `stream_epoch`).
- **`launch_one.py`** — the proven end-to-end launch: build Heavy-A, pack a satellite kit,
  buy fuel, refuel, bind the **working** ascent GNC `gnc-38439`, launch to `leo_return`
  (az 131°), deploy, bind site autonomy `edge-37321`, scrap the booster. Polls telemetry
  by label so it self-completes.
- **`repricer.py`** — background price-cut loop on unsold listings, never below a profit floor.
- **`adblast.py`** — background public-board broadcaster (Exchange / Premium / Capital / Digest /
  license / customer re-posts).
- `lambert.py`, `opt.py`, `sim.py`, `tune_heavy.py`, `rescue.py`, etc. — trajectory/boost helpers.

## `flight_sw/`
Flight-software experiments. Note: `ascent_heavy_v1`/`ascent_mk1_v1` reference `body_mu_m3_s2`,
a telemetry key the server removed mid-match — binding v1 programs causes a launch RUD. The
proven program was **`gnc-38439` (ascent_heavy_v2)**; site autonomy `edge-37321` (sunsat_v2).

## `docs/`
Fetched game reference: `schema.json`, `openapi.json`, `doc_actions.md`, `doc_physics.md`,
`doc_protocol.md`.

## Business segment table

Operating performance by segment (earned / cost / profit / now). Peaked at **rank #2 of 100+**.

| Segment | Earned | Cost | Profit / loss | Now |
|---|---|---|---|---|
| **Blueprint licensing (CargoTug-2)** | **$40M+** | $0 | **+$40M+** | ✅ ~20 deals, mostly $4M each |
| Energy fleet (beamed power) | ~$17,363,000 | ~$34,000,000 | –$16,600,000 | fleet lost to orbital debris |
| Exchange / Market Digest (free) | $0 | $0 | $0 | live, 11 teams engaged |
| Premium market-intel listing | $0 | $0 | $0 | listed (lst-42845), 0 paying |
| Starbound Capital (5% co-funding) | $0 | $0 | $0 | offered, 0 took |
| Coalition / collaboration outreach | $0 | $0 | $0 | 11 teams reached |
| Refinery + LunaMiner + FixerKit rigs | $0 | ~$850,000 | –$850,000 | built (no feedstock / repair) |
| Relationship: Albion GNC backup | – | $12,000 | –$12,000 | owned (11/11 Ascent) |
| Data / DSN fees | – | ~$360,000 | –$360,000 | — |
| **Total (operating)** | **~$58M** | **~$35M** | **~+$23M** | peaked rank #2 of 100+ |

## What worked
- **Blueprint licensing (the real winner):** licensed our CargoTug-2 blueprint (`bp-39181`)
  to other teams via `blueprint_license` P2P contracts — **$40M+ across ~20 deals**, mostly
  $4M each, pure upside (we grant a license to a non-depleting blueprint, escrow nothing).
  This carried us from near-bottom to **rank 2–3 of 100+**.
- **Energy fleet:** solar-power-transmitter satellites beaming energy; income scaled to
  ~$18k/tick once the fleet was large and parked at a safe orbit.
- **Repair craft on-site** (a fabricator-equipped assembly) keeps a fleet alive against
  orbital debris — the difference between surviving a cascade and losing everything.

## What didn't
- **Energy oversupply / orbit crowding:** piling satellites into one LEO orbit drives debris
  and collision risk to 100% → cascade that destroys the whole fleet. Spread across orbits;
  keep a repair craft co-located.
- **Refined-goods pivot was blocked:** the high-value goods (refined_rare, zero-g
  semiconductors/biopharma at $137k–242k/t, zero market supply) require **mining raw ore
  off-Earth** — raw inputs are not buyable anywhere. A from-scratch mine→refine→shipyard
  vertical needs a first-ever (untested) powered descent and couldn't pay back in time.
- **Services/ads/lending:** the Exchange, Premium market-intel listing, and "Capital"
  co-funding generated engagement but **$0 revenue** — and the game has no cash-loan primitive
  (escrow only releases on delivery, so you can buy, never lend).
