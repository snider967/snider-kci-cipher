"""v06d stage 2: re-score the best stage-1 tables at full settings (decisions D-067, D-068, D-069).

Stage 1 ranked tables at screen settings on 16 tuning decks, and picking the highest worst of 16 noisy costs favours
tables that were lucky. Stage 2 takes the last N tables the stage-1 search accepted (its N best, since each accepted
table beat the one before), and scores each on all 32 tuning decks (6000-6031) at E-023's full settings
(kci_compare pnbtopk 6 3 24 12 8, --seedx 1). Every deck is scored: no pruning, so the tables can be compared in full.

The best table is the one with the highest worst deck, ties broken by the next-worst (the stage-1 rule). D-069's stop
rule is then read against E-023's ChaCha20 reference at the same settings, 141.1: if the best table's worst tuning deck
is below it (as printed, to 0.1 bit), the target is reported as unreachable by rotation choice and no v06d is frozen.
This script reports; it freezes nothing.

The log (JSON lines, one record per deck run) is a cache, so a stopped run resumes where it left off. Tables are run
best-first.

    python3 -I tools/analysis/v06d_confirm.py --stage1 FILE --log FILE [--top N] [--binary PATH]
"""
import argparse, importlib.util, json, os, sys

_spec = importlib.util.spec_from_file_location(   # -I leaves the script's folder off sys.path
    "v06d_search", os.path.join(os.path.dirname(os.path.abspath(__file__)), "v06d_search.py"))
vs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vs)

SETTINGS = ("6", "3", "24", "12", "8")   # E-023's settings
SEEDX = "1"
DECKS = tuple(range(6000, 6032))         # the full tuning set; stage 1 used the first 16
CHACHA_REF = 141.1                        # E-023 config A, median of five seeds (E-023-results.md, section 2)


def stage1_tables(path, top):
    """The last `top` tables the stage-1 search accepted, best first."""
    acc = {}
    for line in open(path):
        r = json.loads(line)
        if r.get("event") == "accept":
            acc[r["step"]] = r["table"]
    return [vs.parse(acc[s]) for s in sorted(acc, reverse=True)[:top]]


def summary(costs, ref=CHACHA_REF):
    worst_deck = min(costs, key=lambda d: (costs[d], d))
    return {"worst": costs[worst_deck], "worst_deck": worst_deck,
            "below_ref": sum(1 for c in costs.values() if c < ref), "sorted": sorted(costs.values())}


def confirm(scorer, tables, decks=DECKS, report=print):
    """Score every table on every deck; return (best table, its costs, {spec: summary})."""
    results = {}
    for t in tables:
        results[vs.spec(t)] = (t, vs.score(scorer, t, decks))
        s = summary(results[vs.spec(t)][1])
        report(f"{vs.spec(t)} worst {s['worst']} (deck {s['worst_deck']}), {s['below_ref']} decks below {CHACHA_REF}")
    best = None
    for t, costs in results.values():
        if best is None or vs.beats(costs, best[1]):
            best = (t, costs)
    return best[0], best[1], {k: summary(c) for k, (_, c) in results.items()}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--stage1", required=True, help="stage-1 search log")
    p.add_argument("--log", required=True, help="stage-2 log (cache and record)")
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--binary", default="./build/kci_compare")
    a = p.parse_args(argv)
    tables = stage1_tables(a.stage1, a.top)
    scorer = vs.Scorer(a.log, lambda t, d: vs.run_deck(a.binary, t, d, SETTINGS, SEEDX))
    best, costs, _ = confirm(scorer, tables, report=lambda s: print(s, flush=True))
    s = summary(costs)
    verdict = "below" if s["worst"] < CHACHA_REF else "not below"
    scorer.note({"event": "best", "table": vs.spec(best), **s, "verdict": verdict})
    print(f"best {vs.spec(best)} worst {s['worst']} (deck {s['worst_deck']}): {verdict} ChaCha20 {CHACHA_REF}; "
          f"{scorer.runs} new deck runs")
    if verdict == "below":
        print("D-069 stop rule: the best table's worst tuning deck is below ChaCha20; stop and report, freeze nothing")


if __name__ == "__main__":
    sys.exit(main())
