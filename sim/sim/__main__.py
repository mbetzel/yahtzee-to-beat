"""Monte Carlo runner.

Single config:  uv run python -m sim -n 10000 --bots builder,greedy --seed 1 [--opt k=v ...]
Plan:           uv run python -m sim --plan 003 [--scale 0.1] [--workers 8]
"""

from __future__ import annotations

import argparse
import csv
import multiprocessing as mp
import pickle
import time
from pathlib import Path

from engine import RULES_VERSION
from engine.bots import BOTS

CHUNK = 40
BUDGET_S = 42 * 60  # plan 003: scale stage 1 if the projected run exceeds this


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="sim")
    p.add_argument("-n", "--games", type=int, default=1000)
    p.add_argument("--bots", default="random,random", help="comma list, one per seat")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", default="sim/out", help="raw output dir (git-ignored)")
    p.add_argument("--plan", help="run a plan's sim sweep, e.g. 003")
    p.add_argument("--scale", type=float, default=1.0, help="games multiplier for --plan")
    p.add_argument("--workers", type=int, default=mp.cpu_count())
    p.add_argument("--opt", action="append", default=[], help="rules option k=v (repeatable)")
    p.add_argument(
        "--report-only", action="store_true", help="re-render report from saved aggregates"
    )
    a = p.parse_args(argv)
    a.bots = a.bots.split(",")
    unknown = set(a.bots) - BOTS.keys()
    if unknown:
        p.error(f"unknown bots: {sorted(unknown)}; have {sorted(BOTS)}")
    return a


def _opts(items: list[str]) -> dict:
    out: dict = {}
    for it in items:
        k, v = it.split("=", 1)
        try:
            v = float(v) if "." in v else int(v)
        except ValueError:
            pass
        out[k] = v
    return out


def run_configs(
    cfgs: list, seed: int, workers: int, outdir: Path | None, priors: dict | None = None, tag=""
) -> dict:
    from sim.runner import Agg, run_chunk

    tasks = []
    for ci, c in enumerate(cfgs):
        seed0 = seed + ci * 1_000_003
        for g0 in range(0, c["games"], CHUNK):
            tasks.append(
                (
                    c["id"],
                    c["n"],
                    c["bots"],
                    c["opts"],
                    g0,
                    min(c["games"], g0 + CHUNK),
                    seed0,
                    priors,
                )
            )
    tasks.sort(key=lambda t: -t[1])  # 4p first for load balance
    res = {c["id"]: (c, Agg()) for c in cfgs}
    w = None
    if outdir:
        outdir.mkdir(parents=True, exist_ok=True)
        fh = open(outdir / f"games{tag}.csv", "w", newline="")  # noqa: SIM115
        w = csv.writer(fh)
        w.writerow(["config", "game", "seed", "bots_by_seat", "scores..."])
    t0 = time.time()
    done = 0
    with mp.Pool(workers) as pool:
        for cid, agg, rows in pool.imap_unordered(run_chunk, tasks, chunksize=1):
            res[cid][1].merge(agg)
            if w:
                w.writerows(rows)
            done += 1
            if done % 400 == 0:
                print(f"  {done}/{len(tasks)} chunks, {time.time() - t0:.0f}s", flush=True)
    if outdir:
        fh.close()
    return res


def measure_throughput(games: int = 60) -> float:
    """games/s on one core, 4p drafter mirror, default rules (no other load on the process)."""
    from sim.runner import run_chunk

    t0 = time.time()
    run_chunk(("tp", 4, ["drafter"] * 4, {}, 0, games, 777))
    return games / (time.time() - t0)


def main(argv: list[str] | None = None) -> None:
    a = parse(argv)
    out = Path(a.out)
    if a.plan:
        from sim.plan import plan_003, rescale
        from sim.report import R, calibrate, render

        plans = {"003": plan_003}
        if a.plan not in plans:
            raise SystemExit(f"unknown plan {a.plan}")
        od = out / a.plan
        t0 = time.time()
        extra: dict = {}
        if a.report_only:
            res = pickle.loads((od / "aggs.pkl").read_bytes())
            runtime = res.pop("__runtime__")[0]
            extra = res.pop("__extra__", ({}, None))[0]
        else:
            cfgs = plans[a.plan](a.scale)
            total = sum(c["games"] for c in cfgs)
            print(
                f"rules v{RULES_VERSION}: {len(cfgs)} configs, {total} games, {a.workers} workers",
                flush=True,
            )
            tp = measure_throughput()
            print(f"throughput {tp:.1f} games/s/core (4p drafter mirror)", flush=True)
            st0 = [c for c in cfgs if c["stage"] == 0]
            st1 = [c for c in cfgs if c["stage"] != 0]
            res = run_configs(st0, a.seed, a.workers, od, None, "0")
            t_s0 = time.time() - t0
            g0 = sum(c["games"] for c in st0)
            # budget rule: project stage 1 at the stage-0 rate per player-game (a game costs about
            # its player count); if the total would exceed BUDGET_S scale stage 1 by up to 0.6x
            # (per-config floors apply)
            u0 = sum(c["games"] * c["n"] for c in st0)
            u1 = sum(c["games"] * c["n"] for c in st1)
            proj = t_s0 + u1 * t_s0 / max(1, u0)
            factor = 1.0
            if proj > BUDGET_S:
                factor = min(1.0, max(0.6, (BUDGET_S - t_s0) / max(1.0, proj - t_s0)))
                st1 = rescale(st1, factor)
            print(
                f"stage 0: {g0} games in {t_s0:.0f}s; projected total {proj:.0f}s; "
                f"stage-1 scale {factor:.2f} ({sum(c['games'] for c in st1)} games)",
                flush=True,
            )
            priors = calibrate(res)
            print("calibrated joker values:", priors, flush=True)
            t1 = time.time()
            res.update(run_configs(st1, a.seed, a.workers, od, priors, "1"))
            extra = {
                "stage0_s": t_s0,
                "stage1_s": time.time() - t1,
                "projected_s": proj,
                "scale1": factor,
                "games0": g0,
            }
            res["__priors__"] = ({**priors, "__tp__": tp}, None)
            runtime = time.time() - t0
            od.mkdir(parents=True, exist_ok=True)
            (od / "aggs.pkl").write_bytes(
                pickle.dumps({**res, "__runtime__": (runtime, None), "__extra__": (extra, None)})
            )
        priors = res.pop("__priors__", ({}, None))[0]
        tp = priors.pop("__tp__", None)
        total = sum(c["games"] for c, _ in res.values())
        meta = {
            "plan": a.plan,
            "rules": RULES_VERSION,
            "table": [
                ("rules version", RULES_VERSION),
                (
                    "seed",
                    f"{a.seed} (config offset 1000003 x index; game seed = offset + game index)",
                ),
                ("games scale vs plan", a.scale),
                ("configs / games", f"{len(res)} / {total}"),
                (
                    "seat assignment",
                    "bot list rotated by game index (seats swapped); turn order random at start",
                ),
                ("heavy stats", "option counts and max-box check on every 4th game"),
                ("joker values", "stage 0: plan M2 priors, v_pull 6.2; stage 1: calibrated"),
                ("runtime", f"{runtime:.0f}s on {a.workers} workers"),
                (
                    "throughput",
                    f"{tp:.1f} games/s/core (4p drafter mirror, single process)" if tp else "-",
                ),
                (
                    "budget rule",
                    f"stage 0 {extra.get('stage0_s', 0):.0f}s; projected total "
                    f"{extra.get('projected_s', 0):.0f}s vs {BUDGET_S}s; stage-1 scale "
                    f"{extra.get('scale1', 1.0):.2f}",
                ),
            ],
        }
        meta["priors"] = priors
        meta["throughput"] = tp
        meta["runtime"] = runtime
        meta["workers"] = a.workers
        meta["extra"] = extra
        md = render(R(res, meta))
        rp = Path("sim/reports") / f"{a.plan}.md"
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(md)
        print(f"wrote {rp} ({runtime:.0f}s)")
        return
    from sim.runner import Agg, run_chunk

    cfg = {"id": "adhoc", "n": len(a.bots), "bots": a.bots, "opts": _opts(a.opt), "games": a.games}
    _, agg, _ = run_chunk(("adhoc", cfg["n"], cfg["bots"], cfg["opts"], 0, a.games, a.seed))
    print(f"rules v{RULES_VERSION}: {a.games} games, bots={a.bots}")
    for b in dict.fromkeys(a.bots):
        print(
            f"  {b}: score {agg.mean(f'score|{b}'):.1f} ±{agg.ci(f'score|{b}'):.1f} "
            f"(sd {agg.sd(f'score|{b}'):.1f}), win {agg.mean(f'win|{b}'):.3f}"
        )
    _ = Agg


if __name__ == "__main__":
    main()
