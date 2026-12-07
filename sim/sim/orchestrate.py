"""Plan 005 driver: gifts (calibration pass), then core / matchups / baselines / tinker / smoke.

Aggregates are saved to sim/out/005/aggs.pkl so `--report-only` and `--resume` work.
"""

from __future__ import annotations

import pickle
import time
from pathlib import Path

from engine import RULES_VERSION
from engine.bots import scripted as sb
from sim import plan as pl

GIFT_BUDGET_S = 6 * 60  # plan 005 budget rule: gifts projected above this run at x2000 (refs x1000)
CLIP = (2.0, 60.0)


def calibrate(res: dict) -> dict:
    """V = gift delta vs builder (2p), clipped 2..60, for the five reworked jokers.

    Silver Lining uses the default X (10); Tinker uses step2.
    """
    src = {
        "loophole": "gift/loophole/2p",
        "silver_lining": "gift/silver_lining_x10/2p",
        "low_ball": "gift/low_ball/2p",
        "couples": "gift/couples/2p",
        "tinker": "gift/tinker_step2/2p",
    }
    out = {}
    for j, cid in src.items():
        if cid not in res:
            continue
        a = res[cid][1]
        d = a.mean(f"score|gift_{j}") - a.mean("score|builder")
        if d == d:
            out[j] = round(min(CLIP[1], max(CLIP[0], d)), 1)
    return out


def run_plan_005(a, out: Path) -> None:
    from sim.__main__ import measure_throughput, run_configs

    od = out / a.plan
    od.mkdir(parents=True, exist_ok=True)
    pkl = od / "aggs.pkl"
    saved = pickle.loads(pkl.read_bytes()) if (a.resume or a.report_only) and pkl.exists() else {}
    res: dict = saved.get("res", {})
    dec: dict = saved.get("dec", {"time": {}})

    def save() -> None:
        pkl.write_bytes(pickle.dumps({"res": res, "dec": dec}))

    def step(name: str, cfgs: list, idx: int, priors=None) -> None:
        if a.report_only or (a.resume and name in dec["time"]):
            return
        t = time.time()
        g = sum(c["games"] for c in cfgs)
        print(f"[{name}] {len(cfgs)} configs, {g} games", flush=True)
        res.update(run_configs(cfgs, a.seed + idx * 10_000_019, a.workers, od, priors, name))
        dec["time"][name] = time.time() - t
        print(f"[{name}] done in {dec['time'][name]:.0f}s", flush=True)
        save()

    if not a.report_only:
        t0 = time.time()
        dec.update(rules=RULES_VERSION, workers=a.workers, scale=a.scale)
        dec["tp"] = dec.get("tp") or measure_throughput()
        print(f"rules v{RULES_VERSION}; throughput {dec['tp']:.1f} games/s/core", flush=True)
        cfgs = pl.gifts(a.scale)
        proj = sum(c["games"] for c in cfgs) / (dec["tp"] * a.workers)
        dec["gift_proj_s"] = proj
        dec["gift_games"] = "3000 (refs 3000)"
        if proj > GIFT_BUDGET_S:  # budget rule
            cfgs = pl.gifts(a.scale * 2000 / pl.GIFT_N)
            for c in cfgs:
                if c["id"].split("/")[1] in pl.REFS:
                    c["games"] = max(4, int(1000 * a.scale))
            dec["gift_games"] = "2000 (refs 1000), budget rule"
        step("gifts", cfgs, 0)
        priors = calibrate(res)
        dec["priors"] = priors
        sb.PRIOR.update(priors)
        print("calibrated:", priors, flush=True)
        step("rest", pl.rest(a.scale), 1, priors)
        dec["runtime"] = time.time() - t0 + dec.get("prior_runtime", 0.0)
        save()
    dec.setdefault("runtime", sum(dec["time"].values()))
    from sim.report import R, render

    meta = {"plan": a.plan, "rules": RULES_VERSION, "seed": a.seed, "dec": dec}
    md = render(R(res, meta))
    rp = Path("sim/reports") / f"{a.plan}.md"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(md)
    print(f"wrote {rp} ({dec['runtime']:.0f}s)")


PLANS = {"005": run_plan_005}
