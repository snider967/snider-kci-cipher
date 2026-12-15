"""v06d rotation-table search (decisions D-067, D-068, D-069; screen settings from gate 2, 2026-12-15).

Local search from the frozen v06c table. A candidate differs from the incumbent in one rotation, in the space kci_rotsearch
searched: rho1 and rho3 in {8, 16, 24}, rho2 and rho4 in 1..31. A table's score is its PNB attack cost on every tuning
deck at screen settings (kci_compare pnbtopk 6 3 20 12 8, --seedx 1); "best" is the highest worst deck (D-069), ties
broken by the next-worst deck and so on. First improvement: candidates of the incumbent are tried in a seeded random
order and the first that beats it becomes the incumbent.

A candidate is rejected as soon as one deck costs less than the incumbent's worst deck: its worst can then only be lower.
Decks are tried in the incumbent's order, weakest first, so most rejections cost one or two decks. This is exact, not a
heuristic: the pruned search takes the same steps as scoring every deck.

Every deck run is appended to the log (JSON lines) before it is used, so a stopped search resumes where it left off
and the log is the complete record. The search stops at a local optimum (no candidate of the incumbent beats it) or at
the budget. Stage 2 (full settings) and the stop rule against ChaCha20 are separate steps.

    python3 -I tools/analysis/v06d_search.py --log FILE [--hours H] [--max-candidates N] [--binary PATH]
"""
import argparse, json, math, os, random, re, subprocess, sys, time

SETTINGS = ("6", "3", "20", "12", "8")   # R r LOGN LOGG K: gate 2, Spearman 0.906 against E-023
SEEDX = "1"
TUNING_DECKS = tuple(range(6000, 6016))  # 16 decks, never used before 2026-12-15
ORDER_SEED = 0x6d06                       # neighbour order
V06C = "8,11,16,3;8,11,16,25;8,13,16,25;8,11,16,14;8,5,16,21;8,13,16,17;8,13,16,23;8,13,16,12"
BYTE_ROT = (8, 16, 24)


def parse(spec):
    loops = [tuple(int(v) for v in g.split(",")) for g in spec.split(";")]
    if len(loops) != 8 or any(len(l) != 4 for l in loops):
        raise ValueError(f"not 8 loops of 4: {spec}")
    return tuple(loops)


def spec(table):
    return ";".join(",".join(str(v) for v in loop) for loop in table)


def neighbours(table):
    """Every table that differs from `table` in exactly one rotation, within the search space."""
    out = []
    for l, loop in enumerate(table):
        for j in range(4):
            for v in (BYTE_ROT if j in (0, 2) else range(1, 32)):
                if v != loop[j]:
                    new = list(loop); new[j] = v
                    out.append(table[:l] + (tuple(new),) + table[l + 1:])
    return out


def run_deck(binary, table, deck):
    """Screen cost of one deck under `table` (math.inf if unmeasurable)."""
    out = subprocess.run([binary, "--table", spec(table), "--seedx", SEEDX, "pnbtopk", *SETTINGS, str(deck)],
                         capture_output=True, text=True, check=True).stdout
    m = re.search(rf"^topk kci_deck{deck} min (\S+)", out, re.M)
    if not m:
        raise RuntimeError(f"no topk line for deck {deck}:\n{out}")
    return math.inf if m.group(1) == "unmeasurable" else float(m.group(1))


class Scorer:
    """Deck costs with a cache that is the append-only log."""

    def __init__(self, log, cost_fn):
        self.log, self.cost_fn, self.cache, self.logged_steps = log, cost_fn, {}, set()
        if log and os.path.exists(log):
            for line in open(log):
                r = json.loads(line)
                if "deck" in r:
                    self.cache[(r["table"], r["deck"])] = math.inf if r["cost"] is None else r["cost"]
                elif r.get("event") == "accept":
                    self.logged_steps.add(r["step"])
        self.runs = 0

    def cost(self, table, deck):
        key = (spec(table), deck)
        if key not in self.cache:
            c = self.cost_fn(table, deck)
            self.runs += 1
            self.note({"table": key[0], "deck": deck, "cost": None if c == math.inf else c})
            self.cache[key] = c
        return self.cache[key]

    def note(self, record):
        if self.log:
            with open(self.log, "a") as f:
                f.write(json.dumps(record) + "\n")


def score(scorer, table, decks):
    return {d: scorer.cost(table, d) for d in decks}


def beats(cand, inc):
    """Highest worst deck, ties broken by the next-worst (sorted cost vectors compared from the bottom)."""
    return sorted(cand.values()) > sorted(inc.values())


def try_candidate(scorer, cand, inc_costs):
    """Cand's costs if it beats the incumbent, else None. Stops at the first deck below the incumbent's worst."""
    floor = min(inc_costs.values())
    costs = {}
    for d in sorted(inc_costs, key=lambda d: (inc_costs[d], d)):   # incumbent's weakest decks first
        costs[d] = scorer.cost(cand, d)
        if costs[d] < floor:
            return None
    return costs if beats(costs, inc_costs) else None


def climb(scorer, start, decks, max_candidates=None, deadline=None, report=print):
    inc, inc_costs = start, score(scorer, start, decks)
    chain = [(inc, inc_costs)]
    report(f"start {spec(inc)} worst {min(inc_costs.values())}")
    tried, step = 0, 0
    while True:
        order = neighbours(inc)
        random.Random(f"{ORDER_SEED}:{spec(inc)}").shuffle(order)
        for cand in order:
            if (max_candidates is not None and tried >= max_candidates) or (deadline is not None and time.time() > deadline):
                report(f"budget reached after {tried} candidates, {step} steps")
                return chain, "budget"
            tried += 1
            got = try_candidate(scorer, cand, inc_costs)
            if got is not None:
                step += 1
                inc, inc_costs = cand, got
                chain.append((inc, inc_costs))
                if step not in scorer.logged_steps:   # a resumed search replays earlier steps without logging them again
                    scorer.logged_steps.add(step)
                    scorer.note({"event": "accept", "step": step, "table": spec(inc), "worst": min(got.values()),
                                 "sorted": sorted(got.values())})
                report(f"step {step} after {tried} candidates: {spec(inc)} worst {min(got.values())}")
                break
        else:
            report(f"local optimum after {tried} candidates, {step} steps")
            return chain, "local-optimum"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--log", required=True)
    p.add_argument("--hours", type=float)
    p.add_argument("--max-candidates", type=int)
    p.add_argument("--binary", default="./build/kci_compare")
    a = p.parse_args(argv)
    scorer = Scorer(a.log, lambda t, d: run_deck(a.binary, t, d))
    deadline = time.time() + 3600 * a.hours if a.hours else None
    chain, why = climb(scorer, parse(V06C), TUNING_DECKS, a.max_candidates, deadline,
                       report=lambda s: print(s, flush=True))
    scorer.note({"event": "stop", "why": why, "steps": len(chain) - 1})
    print(f"stop {why}; incumbent {spec(chain[-1][0])} worst {min(chain[-1][1].values())}; {scorer.runs} new deck runs")


if __name__ == "__main__":
    sys.exit(main())
