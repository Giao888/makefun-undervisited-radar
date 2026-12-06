# makefun-undervisited-radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Giao888/makefun-undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Giao888/makefun-undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Entry for make.fun's "Undervisited Radar: Rank the Next Roblox Breakout" bounty ($500): a Python 3.13 (stdlib only) forecaster that reads one snapshot of Roblox game records and ranks the under-25,000-visit games most likely to pass 100,000 visits within the next 30 days.

## How it works

- **Growth slope**: the Theil–Sen (median pairwise) slope of log daily visits over a game's nonzero days. Theil–Sen is used because a single spike day badly distorts an ordinary least-squares slope, and spike-then-fade games are the main trap in this data.
- **Current level**: the log-linear fit's value at the most recent day.
- **Need**: (100,000 − visits) / level — how many times its current daily level the game must still earn over the next 30 days.
- **Empirical table**: P(breakout) for each (slope bucket, need bucket) cell, fitted on the 12 public practice snapshots (2,325 eligible games, 68 breakouts). High slope + low need is where breakouts live; flat games and games needing >400× their current level almost never break out. New launches (fewer than 4 nonzero days) get their own row.
- **Week kind**: the median log-slope of the established (ineligible) games measures the platform drift of the week. Drift below −0.016 marks a week where nothing breaks out, so the answer is an empty list. Drift above +0.015 marks a viral week (11–18 breakouts), worth a full 10 picks; otherwise (quiet/normal weeks, 2–8 breakouts) only the top 6 picks are listed, because extra picks past the breakout count only dilute the score.

Deterministic: no randomness, no time, no network; the same input bytes give the same output bytes. Runs in ~100 ms on a 340-game snapshot (cap: 2 s).

## Run it

The grader runs `python3 main.py` with the snapshot mounted at `/input/<id>.in`; the answer is written to `/output/<id>.out`. For local testing the paths can be overridden:

```sh
RADAR_INPUT_DIR=./in RADAR_OUTPUT_DIR=./out python3 main.py
# or: python3 main.py ./in ./out
# or a single file: python3 main.py ./in/p01.in ./out
```

## Practice scores (kit checker, bar 0.4; leave-one-snapshot-out estimate: 10/13)

| example | score | | example | score |
|---|---|---|---|---|
| ex1 | 1.000 | | p07 | 0.738 |
| p01 | 0.151 | | p08 | 0.839 |
| p02 | 0.494 | | p09 | 0.691 |
| p03 | 0.494 | | p10 | 1.000 |
| p04 | 0.433 | | p11 | 1.000 |
| p05 | 0.494 | | p12 | 1.000 |
| p06 | 0.429 | | | |

The three no-breakout weeks (p10–p12) are correctly answered with an empty list. p01 is the miss: one of its two breakouts is a 3-day-old launch whose daily visits were already declining at the snapshot, which the table rates as a long shot.

---

<sub>Entered on [make.fun](https://make.fun/?ref=nj6rb5vc&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
