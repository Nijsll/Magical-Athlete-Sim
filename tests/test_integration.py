import itertools
import json
import math
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from magical_athlete.cli import main, analyze
from magical_athlete.game.game import play, DEFAULT_BOARDS
from magical_athlete.reporting.events import Console, EventLog
from magical_athlete.simulation.batch import assignment
from magical_athlete.simulation.statistics import Statistics, wilson
from magical_athlete.strategies.policy import BaselinePolicy


def read_log(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def normalized(events):
    return [{k:v for k,v in e.items() if k != "run_id"} for e in events]


class IntegrationTests(unittest.TestCase):
    def run_cli(self, directory, mode, extra=()):
        prompts = []
        console = lambda m: Console(m, read=lambda prompt: prompts.append(prompt), output=lambda *args: None)
        with patch("magical_athlete.cli.Console", side_effect=console), redirect_stdout(StringIO()):
            code = main(["simulate","--mode",mode,"--games","2","--seed","42",
                         "--players","3","--pool","Alchemist,Blimp,Hare",
                         "--log-dir",str(directory), *extra])
        self.assertEqual(code, 0)
        return prompts, read_log(next(Path(directory).glob("*.jsonl")))

    def test_console_modes_preserve_events_and_pause(self):
        with tempfile.TemporaryDirectory() as root:
            results = {}
            for mode in ("full","verbose","short","fast","none"):
                results[mode] = self.run_cli(Path(root)/mode, mode)
            reference = normalized(results["none"][1])
            for _, events in results.values():
                self.assertEqual(normalized(events), reference)
            turns = sum(e["event_type"] == "turn" for e in reference)
            self.assertEqual(len(results["full"][0]), turns-1)
            for mode in ("verbose","short"):
                self.assertEqual(len(results[mode][0]), 1)
            for mode in ("fast","none"):
                self.assertEqual(results[mode][0], [])

    def test_replay_and_analysis(self):
        with tempfile.TemporaryDirectory() as root:
            _, original = self.run_cli(Path(root)/"original", "none", ("--balanced",))
            source = next((Path(root)/"original").glob("*.jsonl"))
            out = Path(root)/"replay"
            with redirect_stdout(StringIO()):
                code = main(["replay",str(source),"--game","1","--mode","none","--log-dir",str(out)])
            self.assertEqual(code, 0)
            replay = read_log(next(out.glob("*.jsonl")))
            def game_events(events):
                return [(e["event_type"],e["actor"],e["turn"],e["race"],e["details"])
                        for e in events if e["game"] == 1 and e["event_type"] != "run_end"]
            self.assertEqual(game_events(original), game_events(replay))
            stats = analyze(source).summary()
            self.assertEqual(stats["games"], 2)
            self.assertEqual(sum(r["samples"] for r in stats["racers"]), 24)

    def test_interruption_marks_incomplete(self):
        with tempfile.TemporaryDirectory() as root:
            def interrupt(_):
                raise EOFError
            console = lambda m: Console(m, read=interrupt, output=lambda *args: None)
            with patch("magical_athlete.cli.Console", side_effect=console), redirect_stdout(StringIO()):
                code = main(["simulate","--mode","short","--games","2","--log-dir",root])
            self.assertEqual(code, 1)
            last = read_log(next(Path(root).glob("*.jsonl")))[-1]
            self.assertFalse(last["details"]["complete"])

    def test_results_only_preserves_outcomes(self):
        with tempfile.TemporaryDirectory() as root:
            _, full = self.run_cli(Path(root)/"full", "none")
            _, compact = self.run_cli(Path(root)/"compact", "none", ("--log-level", "results"))
            def outcomes(events):
                return [(e["event_type"], e["game"], e["race"], e["details"]) for e in events
                        if e["event_type"] in ("game_start", "race_result", "game_result")]
            self.assertEqual(outcomes(full), outcomes(compact))
            self.assertLess(len(compact), len(full))
            self.assertNotIn("roll", [e["event_type"] for e in compact])
            self.assertEqual(analyze(next((Path(root)/"full").glob("*.jsonl"))).summary(),
                             analyze(next((Path(root)/"compact").glob("*.jsonl"))).summary())

    def test_balanced_pairs_and_seats(self):
        pool = list("ABCDE")
        seats, pairs = Counter(), Counter()
        for i in range(math.comb(5,3)*3):
            group = assignment(42, i, pool, 3, True)
            seats.update((name, seat) for seat,name in enumerate(group))
            pairs.update(tuple(sorted(pair)) for pair in itertools.combinations(group, 2))
        self.assertEqual(set(seats.values()), {6})
        self.assertEqual(set(pairs.values()), {9})

    def test_exhaustive_assignments_and_report(self):
        pool = list("ABCDE")
        groups = [tuple(assignment(42, i, pool, 4, exhaustive=True)) for i in range(math.perm(5, 4))]
        self.assertEqual(set(groups), set(itertools.permutations(pool, 4)))
        with tempfile.TemporaryDirectory() as root:
            report = Path(root) / "report.md"
            with redirect_stdout(StringIO()):
                code = main(["simulate", "--mode", "none", "--all-assignments", "--players", "3",
                             "--pool", "Alchemist,Blimp,Hare", "--log-level", "results",
                             "--log-dir", root, "--report", str(report)])
            self.assertEqual(code, 0)
            self.assertIn("6 / 6 games", report.read_text(encoding="utf-8"))
            self.assertIn("Every ordered assignment exactly once", report.read_text(encoding="utf-8"))
            events = read_log(next(Path(root).glob("*.jsonl")))
            self.assertEqual(len({tuple(e["details"]["racers"]) for e in events
                                  if e["event_type"] == "game_start"}), 6)

    def test_stopped_race_keeps_points_and_later_races(self):
        class FakeRace:
            calls = 0
            def __init__(self, names, *args, **kwargs):
                from magical_athlete.engine.model import Racer
                self.racers = [Racer(n) for n in names]
                self.stopped = FakeRace.calls == 0
                FakeRace.calls += 1
            def run(self):
                self.racers[0].points = 2
                return [] if self.stopped else [r.name for r in self.racers[:2]]
        with tempfile.TemporaryDirectory() as root:
            log = EventLog(root)
            stats = Statistics()
            try:
                with patch("magical_athlete.game.game.Race", FakeRace):
                    game = play(["A","B","C"], DEFAULT_BOARDS, None, BaselinePolicy(), log, stats, 0)
            finally:
                log.close()
            self.assertEqual(FakeRace.calls, 4)
            self.assertEqual(game.scores["A"], 8+4+4+5)
            self.assertEqual(stats.stopped_races, 1)
            a = stats.samples[("A","mild-mile",3,"baseline-v1")]
            self.assertEqual((a.count,a.resolved,a.stopped), (2,1,1))

    def test_intervals(self):
        self.assertIsNone(wilson(0,0))
        lo, hi = wilson(5,10)
        self.assertLess(lo, .5)
        self.assertGreater(hi, .5)

    def test_invalid_pool_rejected(self):
        with self.assertRaises(SystemExit) as exc, patch("sys.stderr", new=StringIO()):
            main(["simulate","--pool","Egg,Twin,Alchemist"])
        self.assertEqual(exc.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
