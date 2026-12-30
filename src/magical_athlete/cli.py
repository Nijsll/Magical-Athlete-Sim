"""Command-line simulation, replay and analysis."""
import argparse
import hashlib
import json
import math
import platform
import time
from importlib.resources import files
from pathlib import Path
from magical_athlete import __version__
from magical_athlete.engine.model import BOARDS
from magical_athlete.racers.registry import RACERS
from magical_athlete.game.game import DEFAULT_BOARDS
from magical_athlete.reporting.events import EventLog, Console
from magical_athlete.reporting.markdown import write_report
from magical_athlete.simulation.batch import run_game
from magical_athlete.simulation.statistics import Statistics
from magical_athlete.strategies.policy import BaselinePolicy


def default_log_dir():
    """Use the source project's logs directory, or the working directory when installed."""
    project = Path(__file__).resolve().parents[2]
    if (project / "pyproject.toml").is_file() and (project / "src" / "magical_athlete").is_dir():
        return project / "logs"
    return Path.cwd() / "logs"


def board_hash():
    data = {n: dict(finish=b.finish, corners=b.corners, effects=b.effects) for n,b in BOARDS.items()}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def engine_hash():
    digest = hashlib.sha256()
    def visit(directory):
        for item in sorted(directory.iterdir(), key=lambda p: p.name):
            if item.name.startswith("__pycache__"):
                continue
            if item.is_dir():
                visit(item)
            elif item.name.endswith((".py", ".json")):
                digest.update(item.name.encode())
                digest.update(item.read_bytes())
    visit(files("magical_athlete"))
    return digest.hexdigest()


def parse_thresholds(values):
    result = {}
    for value in values:
        name, sep, number = value.rpartition("=")
        if not sep or name not in RACERS or not number.isdigit() or not 0 <= int(number) <= 6:
            raise ValueError("Thresholds must be eligible racer names followed by =0 through =6")
        result[name] = int(number)
    return result


def parser():
    p = argparse.ArgumentParser(prog="magical-athlete")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command")
    s = sub.add_parser("simulate", help="Run a seeded batch")
    s.add_argument("--mode", choices=["full","verbose","short","fast","none"], default="short")
    s.add_argument("--games", type=int)
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--format", choices=["game","race"], default="game")
    s.add_argument("--board", choices=sorted(BOARDS), default="mild-mile")
    s.add_argument("--boards", help="Comma-separated sequence of four boards")
    s.add_argument("--players", "--race-size", type=int, choices=range(3,7), default=4)
    s.add_argument("--pool", help="Comma-separated eligible racer names")
    s.add_argument("--policy", choices=["baseline"], default="baseline")
    s.add_argument("--reroll-threshold", action="append", default=[], metavar="RACER=N")
    s.add_argument("--balanced", action="store_true", help="Rotate starting seats within sampled groups")
    s.add_argument("--all-assignments", action="store_true",
                   help="Run every ordered assignment exactly once")
    s.add_argument("--log-dir", default=default_log_dir())
    s.add_argument("--log-level", choices=["full", "results"], default="full",
                   help="Save every event or only game and race results")
    s.add_argument("--summary", help="Write aggregate JSON to this path")
    s.add_argument("--report", help="Write a checkpointed Markdown report to this path")
    r = sub.add_parser("replay", help="Replay one game from a log")
    r.add_argument("log")
    r.add_argument("--game", type=int, default=0, help="Zero-based game index")
    r.add_argument("--log-dir", default=default_log_dir())
    r.add_argument("--log-level", choices=["full", "results"], default="full")
    r.add_argument("--mode", choices=["full","verbose","short","fast","none"], default="verbose")
    a = sub.add_parser("analyze", help="Summarize a JSONL log")
    a.add_argument("log", nargs="+", help="One or more JSONL logs to compare")
    a.add_argument("--summary")
    a.add_argument("--chart", help="Export a top-two-rate chart using the analysis extra")
    return p


def read_config(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            if e["event_type"] == "config":
                return e["details"]
    raise ValueError("Log has no configuration")


def analyze(paths):
    stats = Statistics()
    if isinstance(paths, (str, Path)):
        paths = [paths]
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f:
                e = json.loads(line)
                d = e["details"]
                if e["event_type"] == "race_result":
                    stats.race(d["board"], d["size"], d["policy"], d["places"], d["points"], d["status"])
                elif e["event_type"] == "game_result":
                    stats.game(d["scores"])
    return stats


def show(stats, summary=None):
    data = stats.summary()
    print(f'Games: {data["games"]} | Stopped races: {data["stopped_races"]} | Invalid races: {data["invalid_races"]}')
    for row in data["racers"]:
        first = "n/a" if row["first_rate"] is None else f'{row["first_rate"]:.1%}'
        top = "n/a" if row["top_two_rate"] is None else f'{row["top_two_rate"]:.1%}'
        print(f'{row["racer"]} | {row["board"]} | {row["race_size"]} players | {row["policy"]} | '
              f'n={row["samples"]} | first {first} | top two {top} | points {row["mean_points"]:.2f}')
    if data["game_samples"]:
        print("Game results")
        for name in sorted(data["game_samples"], key=lambda n: (
                -data["game_wins"][n] / data["game_samples"][n], n)):
            count = data["game_samples"][name]
            print(f'  {name} | n={count} | wins {data["game_wins"][name]} | '
                  f'mean points {data["game_points"][name]/count:.2f}')
    if summary:
        path = Path(summary)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    if not a.command:
        p.print_help()
        return 0
    if a.command == "analyze":
        try:
            stats = analyze(a.log)
            show(stats, a.summary)
            if a.chart:
                from magical_athlete.reporting.charts import chart
                chart(stats, a.chart)
        except (OSError, ValueError, KeyError) as exc:
            p.error(str(exc))
        return 0
    if a.command == "replay":
        try:
            cfg = read_config(a.log)
            if (cfg["version"] != __version__ or cfg["board_hash"] != board_hash()
                    or cfg["engine_hash"] != engine_hash() or cfg["python"] != platform.python_version()):
                p.error("Engine or board version differs from the original run")
            if not 0 <= a.game < cfg["games"]:
                p.error("Game index outside original batch")
        except (OSError, ValueError, KeyError) as exc:
            p.error(str(exc))
            return 2
        indices = [a.game]
        seed, pool, size, boards = cfg["seed"], cfg["pool"], cfg["players"], cfg["boards"]
        thresholds, balanced = cfg["thresholds"], cfg["balanced"]
        exhaustive = cfg.get("exhaustive", False)
    else:
        pool = [n.strip() for n in a.pool.split(",")] if a.pool else list(RACERS)
        if len(set(pool)) != len(pool) or any(n not in RACERS for n in pool) or len(pool) < a.players:
            p.error("Pool must contain enough distinct eligible racer names")
        if a.all_assignments and (a.games is not None or a.balanced):
            p.error("--all-assignments sets the game count and cannot be combined with --games or --balanced")
        a.games = math.perm(len(pool), a.players) if a.all_assignments else (a.games if a.games is not None else 2)
        if a.games < 1:
            p.error("games must be positive")
        if a.format == "race" and a.boards:
            p.error("--boards is for game format; use --board for a race")
        boards = ([a.board] if a.format == "race" else
                  [n.strip() for n in a.boards.split(",")] if a.boards else list(DEFAULT_BOARDS))
        if any(b not in BOARDS for b in boards) or (a.format == "game" and len(boards) != 4):
            p.error("Game format requires four valid boards")
        try:
            thresholds = parse_thresholds(a.reroll_threshold)
        except ValueError as exc:
            p.error(str(exc))
        seed, size, balanced = a.seed, a.players, a.balanced
        exhaustive = a.all_assignments
        indices = range(a.games)
    policy = BaselinePolicy(thresholds)
    console = Console(a.mode)
    stats = Statistics()
    log = None
    status = 0
    started = time.perf_counter()
    report_path = getattr(a, "report", None)
    config = None
    complete = False
    try:
        log = EventLog(a.log_dir, a.log_level)
        config = dict(version=__version__, board_hash=board_hash(),
                  engine_hash=engine_hash(), python=platform.python_version(),
                  seed=seed, pool=pool, players=size, boards=boards, thresholds=thresholds,
                  policy=policy.name, balanced=balanced, exhaustive=exhaustive, log_level=a.log_level,
                  games=(cfg["games"] if a.command == "replay" else a.games))
        log.write("config", details=config)
        if report_path:
            write_report(report_path, stats, config, log.path, "Running", 0)
        if a.mode in ("full", "verbose"):
            log.listener = console.event
        for offset, index in enumerate(indices):
            game = run_game(seed, index, pool, size, boards, policy, log, stats, balanced, exhaustive)
            console.game_result(index, game.scores, game.races)
            if report_path and (offset + 1) % 10000 == 0:
                log.file.flush()
                write_report(report_path, stats, config, log.path, "Running", time.perf_counter() - started)
                print(f"Completed {stats.games:,} games", flush=True)
            if offset + 1 < len(indices):
                console.between_games()
        log.write("run_end", details=dict(complete=True))
        complete = True
    except (EOFError, KeyboardInterrupt):
        status = 1
        if log:
            log.listener = None
            log.write("run_end", details=dict(complete=False, reason="interrupted"))
    except OSError as exc:
        status = 1
        print(f"Logging or output failed: {exc}")
    finally:
        if log:
            try:
                log.close()
            except OSError as exc:
                print(f"Log flush failed: {exc}")
                status = 1
            print(f"Log: {log.path}")
        if report_path and config and log:
            try:
                write_report(report_path, stats, config, log.path,
                             "Complete" if complete and status == 0 else "Incomplete",
                             time.perf_counter() - started)
                print(f"Report: {report_path}")
            except OSError as exc:
                print(f"Report write failed: {exc}")
                status = 1
    show(stats, getattr(a, "summary", None))
    return status
