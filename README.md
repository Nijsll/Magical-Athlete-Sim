# Magical Athlete Simulator

A seeded Python simulator for comparing Magical Athlete racers on Mild Mile and Wild. Each game assigns distinct racers to 3–6 players and keeps those racers for all four races. Race state resets between races. The default board sequence is Mild, Wild, Mild, Wild. Egg, Twin, drafting and two-player rules are excluded.

## Setup

Python 3.11 or newer is required. From PowerShell in the project directory

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
```

If activation is restricted, use `.\.venv\Scripts\python.exe` directly. Without installation, set `$env:PYTHONPATH="src"` before running `python -m magical_athlete` or the tests.

## Simulate

```powershell
magical-athlete simulate --mode short --games 10 --seed 42
magical-athlete simulate --mode none --games 10000 --seed 42 --balanced
magical-athlete simulate --format race --board wild --mode full --seed 42
magical-athlete simulate --players 3 --pool "Alchemist,Coach,Hare" --mode fast
```

Use `--help` or `simulate --help` for options.

- `--boards mild-mile,wild,wild,mild-mile` changes the four-race sequence.
- `--pool` accepts comma-separated racer names. The default includes every eligible racer.
- `--reroll-threshold "Magician=4"` overrides the baseline threshold of 3 for a racer. Repeat the option for multiple racers.
- `--balanced` rotates each sampled group through starting seats. Over a full cycle of all combinations, each pair and seat occurs equally often. Short batches may remain uneven.
- Logs default to the project's `logs/` folder, which Git ignores. `--log-dir` overrides the location. Every run streams a unique UTF-8 JSONL file.
- `--summary results.json` exports aggregate results and intervals.
- `--log-level results` saves configuration, assignments, race and game results, and stop diagnostics. It skips individual turns, rolls, moves and decisions. The default is `full`.

For large batches, use `magical-athlete simulate --mode none --log-level results --games 10000 --seed 123 --balanced`.

## Console modes

| Mode | Output | Pause |
| --- | --- | --- |
| full | Every event | Before each subsequent turn |
| verbose | Every event | Between games |
| short | Game scores and race placements | Between games |
| fast | One line per game | None |
| none | Final aggregate only | None |

All console modes produce the same outcomes. At full log level they write the same events. Interrupting a prompt marks the run incomplete. A logging failure stops the run.

## Replay and analysis

```powershell
magical-athlete replay logs/<run-id>.jsonl --game 0 --mode verbose
magical-athlete analyze logs/<run-id>.jsonl --summary results.json
python -m pip install -e ".[analysis]"
magical-athlete analyze logs/<run-id>.jsonl --chart top-two.png
```

Game indices are zero-based. Replay checks the engine source hash, board hash, package version and Python version. Each game has its own derived seed. Logs include decisions, rolls, movements, triggers, points, placements and completion status.

Pass multiple log paths to `analyze` to compare policies and race sizes.

Statistics group by racer, board, race size and policy. First-place and top-two rates use completed races, with stopped and invalid races reported separately. Points earned in stopped races remain included. Rate intervals use Wilson intervals and point intervals use a normal approximation. Repeated races within a game can be correlated, so treat these intervals as descriptive.

## Rules and implementation

The supplied rules and interpretations are in `docs/Rules.txt`, `docs/Racers.txt` and `docs/OPEN_DECISIONS.md`. The implementation follows `docs/DESIGN.md`. Optional decisions use the baseline policy, with seeded tie breaking. The 100-trigger safety cutoff stops only the affected race. A separate 10,000-turn guard prevents pathological races from running indefinitely.

The package is organized into boards, engine, racers, strategies, game, simulation and reporting modules. Board definitions are validated from the bundled JSON file. The core uses the standard library. Pandas and Matplotlib are optional for chart export.
