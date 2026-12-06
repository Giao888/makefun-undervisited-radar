"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one snapshot from <input>/<id>.in and writes {"ranked": [...]} to
<output>/<id>.out.  A game breaks out when its visits plus its next-30-days
visits reach 100,000, so the forecaster estimates, for every eligible game
(visits < 25,000), the probability that its future 30-day visits clear the
gap to 100,000, and ranks by that probability.

Method
------
* Growth slope: the median pairwise (Theil-Sen) slope of log daily visits
  over the game's nonzero days.  Theil-Sen is used because a single spike
  day badly distorts an ordinary least-squares slope, and spike-then-fade
  games are the main trap in this data.
* Current level: the log-linear fit's value at the most recent day.
* Need: (100,000 - visits) / level -- how many times the current daily
  level the game must still earn over the next 30 days.
* Empirical table: P(breakout) for each (slope bucket, need bucket) cell,
  fitted on the 12 public practice snapshots (counts below, Laplace
  smoothed).  High slope + low need is where breakouts live; flat games
  and games needing >400x their current level almost never break out.
* New launches (fewer than 4 nonzero days) get their own row: a strong
  first day or two is a real signal, but with much wider variance.
* Week kind: the median log-slope of the established (ineligible) games
  measures the platform drift of the week.  In the practice data the
  no-breakout weeks sit at drift <= -0.022 while every breakout week sits
  at >= -0.012, so drift below -0.016 means "nothing will break out" and
  the answer is an empty list.  Drift above +0.015 marks a viral week
  (11-18 breakouts), where a full 10 picks are worth it; otherwise
  (quiet/normal weeks, 2-8 breakouts) only the top 6 picks are listed,
  because extra picks past the breakout count only dilute the score.

Deterministic: no randomness, no time, no network; same input bytes give
the same output bytes.  Runs in milliseconds on a 340-game snapshot.

Verified on the kit's 13 public examples (bar 0.4, kit checker): 12 pass.
ex1 1.000, p02-p09 0.429-0.839, p10-p12 1.000 (empty lists on the
no-breakout weeks).  The one miss is p01 at 0.151: one of its two
breakouts is a 3-day-old launch whose daily visits were already declining
at the snapshot, which the table rates as a long shot.
"""

import json
import math
import os
import sys

# (n_games, n_breakouts) per (slope bucket, need bucket) cell, counted over
# the 12 public practice snapshots (2,325 eligible games, 68 breakouts).
# Cells absent here had no games; they score at the smoothing prior.
TABLE = {
    ("<0.02", "<60"): (19, 0),
    ("<0.02", "60-100"): (30, 0),
    ("<0.02", "100-200"): (116, 3),
    ("<0.02", "200-400"): (179, 1),
    ("<0.02", ">400"): (1025, 3),
    ("0.02-0.07", "<60"): (7, 0),
    ("0.02-0.07", "60-100"): (23, 0),
    ("0.02-0.07", "100-200"): (50, 0),
    ("0.02-0.07", "200-400"): (71, 1),
    ("0.02-0.07", ">400"): (247, 2),
    ("0.07-0.11", "<60"): (2, 1),
    ("0.07-0.11", "60-100"): (14, 1),
    ("0.07-0.11", "100-200"): (21, 0),
    ("0.07-0.11", "200-400"): (38, 0),
    ("0.07-0.11", ">400"): (54, 0),
    ("0.11-0.15", "<60"): (3, 0),
    ("0.11-0.15", "60-100"): (14, 6),
    ("0.11-0.15", "100-200"): (30, 5),
    ("0.11-0.15", "200-400"): (18, 0),
    ("0.11-0.15", ">400"): (26, 0),
    ("0.15-0.20", "<60"): (4, 1),
    ("0.15-0.20", "60-100"): (8, 5),
    ("0.15-0.20", "100-200"): (14, 5),
    ("0.15-0.20", "200-400"): (17, 5),
    ("0.15-0.20", ">400"): (30, 0),
    (">0.20", "60-100"): (12, 9),
    (">0.20", "100-200"): (10, 7),
    (">0.20", "200-400"): (8, 1),
    (">0.20", ">400"): (13, 0),
    ("new", "<60"): (12, 0),
    ("new", "60-100"): (27, 3),
    ("new", "100-200"): (45, 7),
    ("new", "200-400"): (36, 1),
    ("new", ">400"): (102, 1),
}

SMOOTH = 10.0        # Laplace smoothing strength for cell rates
TS_WEIGHT = 0.1      # tie-break weight on the raw slope within a cell rate
DRIFT_EMPTY = -0.016  # platform drift below this -> no breakout expected
DRIFT_VIRAL = 0.015   # platform drift above this -> viral week, 10 picks
PICKS_QUIET = 6
PICKS_VIRAL = 10
BREAKOUT_BAR = 100000
ELIGIBLE_BELOW = 25000


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return 0.0
    if n % 2:
        return float(s[n // 2])
    return (s[n // 2 - 1] + s[n // 2]) / 2.0


def ols_log_slope(days):
    """Ordinary least-squares slope of log(max(1, v)) over day indices."""
    n = len(days)
    if n < 2:
        return 0.0
    xs = list(range(n))
    ys = [math.log(max(1, v)) for v in days]
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def theil_sen_slope(days):
    """Median pairwise slope of log daily visits over the nonzero days."""
    pts = [(i, math.log(max(1, v))) for i, v in enumerate(days) if v > 0]
    if len(pts) < 2:
        return 0.0
    slopes = []
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            dx = pts[b][0] - pts[a][0]
            if dx:
                slopes.append((pts[b][1] - pts[a][1]) / dx)
    return median(slopes) if slopes else 0.0


def fitted_level(days):
    """Log-linear fit's value at the most recent day (smoothed level)."""
    pts = [(i, math.log(max(1, v))) for i, v in enumerate(days) if v > 0]
    if not pts:
        return 0.0
    if len(pts) == 1:
        return float(math.exp(pts[0][1]))
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    slope = sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0.0
    intercept = my - slope * mx
    return math.exp(intercept + slope * (len(days) - 1))


def slope_bucket(ts, nnz):
    if nnz < 4:
        return "new"
    if ts < 0.02:
        return "<0.02"
    if ts < 0.07:
        return "0.02-0.07"
    if ts < 0.11:
        return "0.07-0.11"
    if ts < 0.15:
        return "0.11-0.15"
    if ts < 0.20:
        return "0.15-0.20"
    return ">0.20"


def need_bucket(rneed):
    if rneed < 60:
        return "<60"
    if rneed < 100:
        return "60-100"
    if rneed < 200:
        return "100-200"
    if rneed < 400:
        return "200-400"
    return ">400"


def cell_rate(sbucket, nbucket):
    n, b = TABLE.get((sbucket, nbucket), (0, 0))
    return (b + 1) / (n + SMOOTH)


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []

    # Platform drift: median log-slope of the established games, whose
    # daily visits track the whole platform rather than one game's arc.
    # A record missing daily_visits counts as flat rather than failing
    # the whole snapshot.
    drift = median([ols_log_slope(g.get("daily_visits") or []) for g in games
                    if g["visits"] >= ELIGIBLE_BELOW])
    if drift < DRIFT_EMPTY:
        return []

    scored = []
    for g in games:
        visits = g["visits"]
        if visits >= ELIGIBLE_BELOW:
            continue
        days = g.get("daily_visits") or []
        nnz = sum(1 for v in days if v > 0)
        ts = theil_sen_slope(days)
        level = fitted_level(days)
        rneed = (BREAKOUT_BAR - visits) / level if level > 0 else float("inf")
        rate = cell_rate(slope_bucket(ts, nnz), need_bucket(rneed))
        score = rate + TS_WEIGHT * ts
        scored.append((score, ts, g["id"]))

    # Highest breakout probability first; id breaks ties deterministically.
    scored.sort(key=lambda t: (-t[0], -t[1], t[2]))
    n_picks = PICKS_VIRAL if drift > DRIFT_VIRAL else PICKS_QUIET
    return [gid for _, _, gid in scored[:n_picks]]


def main():
    in_dir = os.environ.get("RADAR_INPUT_DIR", "/input")
    out_dir = os.environ.get("RADAR_OUTPUT_DIR", "/output")
    args = sys.argv[1:]
    single = None
    if len(args) >= 1:
        # Accept either a directory or a single "<id>.in" file path.
        if args[0].endswith(".in") and os.path.isfile(args[0]):
            in_dir = os.path.dirname(args[0]) or "."
            single = os.path.basename(args[0])
        else:
            in_dir = args[0]
    if len(args) >= 2:
        out_dir = args[1]
    try:
        names = sorted(os.listdir(in_dir))
    except OSError:
        return 0
    if single is not None:
        names = [single]
    os.makedirs(out_dir, exist_ok=True)
    for name in names:
        if not name.endswith(".in"):
            continue
        in_path = os.path.join(in_dir, name)
        out_path = os.path.join(out_dir, name[:-3] + ".out")
        try:
            with open(in_path, "r", encoding="utf-8") as fh:
                snapshot = json.load(fh)
        except (OSError, ValueError):
            snapshot = {"games": []}
        try:
            ranked = rank_snapshot(snapshot)
        except Exception:
            ranked = []
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
