"""Plan 004 driver: stage 0 (5 steps, each using the previous winner), stage 1, contingency.

Decisions are mechanical (plan 004 §Sim plan). After every step the aggregates and decisions are
saved to sim/out/004/aggs.pkl, so `--report-only` and `--resume` work from any point.
"""

from __future__ import annotations

import pickle
import time
from pathlib import Path

from engine import RULES_VERSION
from engine.bots import scripted as sb
from engine.game import ROUNDS, SPEC
from sim import plan as pl

# stage-0 selection rules (plan 004 §Sim plan; thresholds from the A40 / A42 rows)
CONFIRM_4P_MIN = 0.26  # pick: 4p win (1 vs 3 drafter003) at least this
TIE_PP = 0.015  # within this of the best 2p win: fewer non-003 weights wins
A40_2P, A40_4P = 0.55, 0.27
A42_2P = 0.515
SIX_DICE = sb.SIX_DICE


def win(res: dict, cid: str, bot: str) -> float:
    r = res.get(cid)
    return r[1].mean(f"win|{bot}") if r else float("nan")


def calibrate(res: dict) -> dict:
    """Joker value per game = mean score gain of builder-with-joker over plain builder (2p).

    Rules (003, ratified): V = gift delta (six-dice jokers / 0.55), clip 2..60; Scrapper V = max of
    gift_scrapper and scratcher_gift at the default keep; v_pull = gift_pull delta / 13.
    """
    out = {}

    def delta(cid: str, bot: str) -> float:
        r = res.get(cid)
        return r[1].mean(f"score|{bot}") - r[1].mean("score|builder") if r else float("nan")

    for j in SPEC["jokers"]:
        d = delta(f"gift/{j}/2p", f"gift_{j}")
        if j == "scrapper":
            d2 = delta("scr/scratcher_k3/2p", "scratcher_gift")
            d = max(x for x in (d, d2) if x == x) if (d == d or d2 == d2) else d
        if d == d:
            out[j] = round(min(60.0, max(2.0, d / (0.55 if j in SIX_DICE else 1.0))), 1)
    d = delta("gift/pull/2p", "gift_pull")
    if d == d:
        out["pull"] = round(min(12.0, max(1.0, d / ROUNDS)), 2)
    return out


def choose_confirmed(res: dict, top: list) -> tuple:
    """0b pick. Returns (rung or None, rows). rows = [(rung, win2, win4)]."""
    rows = [
        (r, win(res, f"conf/{pl.rung_name(r)}/2p", pl.rung_name(r)),
         win(res, f"conf/{pl.rung_name(r)}/4p", pl.rung_name(r)))
        for r in top
    ]  # fmt: skip
    elig = [x for x in rows if x[2] >= CONFIRM_4P_MIN]
    if not elig:
        return None, rows
    best = max(x[1] for x in elig)
    near = [x for x in elig if best - x[1] <= TIE_PP]
    pick = min(near, key=lambda x: (pl.n_changed(x[0]), -x[1]))
    return pick[0], rows


def choose_add_v(res: dict) -> tuple:
    """0c pick: best of addv{0,3,6} by 2p win; adopt iff >= 51.5%, else 9."""
    rows = [(v, win(res, f"addv/{v}/2p", f"addv{v}"), win(res, f"addv/{v}/4p", f"addv{v}"))
            for v in pl.ADDVS]  # fmt: skip
    best = max(rows, key=lambda x: x[1])
    return (float(best[0]) if best[1] >= A42_2P else sb.CORE003["add_v"]), rows


def pull_ok(res: dict, rush2: str, rush4: str, mir2: str, mir4: str) -> bool:
    """A4 + A35 at the flat minimum bid, from stage-1 configs."""
    d = "drafter"
    for n, rush, mir in ((2, rush2, mir2), (4, rush4, mir4)):
        if rush not in res or mir not in res:
            return True
        a = res[mir][1]
        pick = a.cnt[f"pick|{d}|upgrade_pull"] / max(1, a.cnt[f"place|{d}"])
        first = a.cnt[f"first|{d}|pull"] / max(1, a.cnt[f"pg|{d}"])
        rw = res[rush][1].mean("win|rush_pull")
        lo, hi = (0.45, 0.55) if n == 2 else (0.20, 0.30)
        if not (0.05 <= pick <= 0.20 and lo <= rw <= hi):
            return False
        if first > 0.50 or a.mean(f"pullmax|{d}") > 0.60:
            return False
    return True


def run_plan_004(a, out: Path) -> None:
    from sim.__main__ import BUDGET_S, measure_throughput, run_configs

    od = out / a.plan
    od.mkdir(parents=True, exist_ok=True)
    pkl = od / "aggs.pkl"
    scale = a.scale
    saved = pickle.loads(pkl.read_bytes()) if (a.resume or a.report_only) and pkl.exists() else {}
    res: dict = saved.get("res", {})
    dec: dict = saved.get("dec", {"time": {}})

    def save() -> None:
        pkl.write_bytes(pickle.dumps({"res": res, "dec": dec}))

    def step(name: str, cfgs: list, idx: int, priors=None, core=None) -> None:
        if a.report_only or (a.resume and name in dec["time"]):
            return
        t = time.time()
        g = sum(c["games"] for c in cfgs)
        print(f"[{name}] {len(cfgs)} configs, {g} games", flush=True)
        res.update(run_configs(cfgs, a.seed + idx * 10_000_019, a.workers, od, priors, name, core))
        dec["time"][name] = time.time() - t
        print(f"[{name}] done in {dec['time'][name]:.0f}s", flush=True)
        save()

    if not a.report_only:
        t0 = time.time()
        dec["rules"] = RULES_VERSION
        dec["workers"] = a.workers
        dec["scale"] = scale
        dec["tp"] = dec.get("tp") or measure_throughput()
        print(f"rules v{RULES_VERSION}; throughput {dec['tp']:.1f} games/s/core", flush=True)
        # ---- stage 0
        step("0a", pl.step_0a(scale), 0)
        lad = sorted(
            pl.RUNGS, key=lambda r: -win(res, f"lad/{pl.rung_name(r)}/2p", pl.rung_name(r))
        )
        dec["top"] = lad[:4]
        step("0b", pl.step_0b(dec["top"], scale), 1)
        pick, rows = choose_confirmed(res, dec["top"])
        dec["confirm"] = rows
        dec["pick"] = pick
        dec["a40"] = bool(
            pick
            and next(x for x in rows if x[0] == pick)[1] >= A40_2P
            and next(x for x in rows if x[0] == pick)[2] >= A40_4P
        )
        core = dict(sb.CORE003)
        if pick and dec["a40"]:
            core.update(k=pick[0], u=pick[1], c=pick[2])
        dec["core"] = core
        sb.CORE.update(core)
        print(f"chosen rung {pick}; A40 {dec['a40']}; core {core}", flush=True)
        step("0c", pl.step_0c(scale), 2, None, core)
        adv, arows = choose_add_v(res)
        dec["addv_rows"] = arows
        core["add_v"] = adv
        dec["core"] = core
        sb.CORE.update(core)
        print(f"ADD_V rows {arows}; adopted {adv}; core {core}", flush=True)
        step("0de", pl.step_0de(scale), 3, None, core)
        priors = calibrate(res)
        dec["priors"] = priors
        sb.PRIOR.update(priors)
        print("calibrated:", priors, flush=True)
        t_s0 = sum(dec["time"].get(k, 0) for k in ("0a", "0b", "0c", "0de"))
        u0 = sum(c["games"] * c["n"] for c, _x in res.values())
        st1 = pl.stage_1(scale)
        u1 = sum(c["games"] * c["n"] for c in st1)
        proj = t_s0 + u1 * t_s0 / max(1, u0)
        factor = 1.0
        if proj > BUDGET_S:
            factor = min(1.0, max(0.6, (BUDGET_S - t_s0) / max(1.0, proj - t_s0)))
            st1 = pl.rescale(st1, factor)
        dec["budget"] = {"stage0_s": t_s0, "projected_s": proj, "scale1": factor}
        print(f"stage 0 {t_s0:.0f}s; projected total {proj:.0f}s; stage-1 scale {factor:.2f}",
              flush=True)  # fmt: skip
        step("1", st1, 4, priors, core)
        mir = [f"core/{pl.D}/{n}p" for n in (2, 4)]
        if not pull_ok(res, "pull/rush/14/2p", "pull/rush/14/4p", *mir):
            dec["contingency"] = True
            step("c16", pl.contingency(scale), 5, priors, core)
        else:
            dec["contingency"] = False
        dec["runtime"] = time.time() - t0 + dec.get("prior_runtime", 0.0)
        save()
    dec.setdefault("runtime", sum(dec["time"].values()))
    from sim.report import R, render

    meta = {
        "plan": a.plan,
        "rules": RULES_VERSION,
        "seed": a.seed,
        "dec": dec,
        "workers": dec.get("workers", a.workers),
    }
    md = render(R(res, meta))
    rp = Path("sim/reports") / f"{a.plan}.md"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(md)
    print(f"wrote {rp} ({dec['runtime']:.0f}s)")


PLANS = {"004": run_plan_004}
