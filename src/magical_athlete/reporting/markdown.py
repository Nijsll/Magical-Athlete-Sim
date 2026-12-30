"""Human-readable, checkpointable batch reports."""
from datetime import datetime, timezone
from pathlib import Path

from magical_athlete.simulation.statistics import wilson


def percent(value):
    return "—" if value is None else f"{value:.2%}"


def write_report(path, stats, config, log_path, status, elapsed):
    data = stats.summary()
    total = config["games"]
    lines = [
        "# Magical Athlete simulation",
        "",
        f"**Status:** {status}  ",
        f"**Progress:** {data['games']:,} / {total:,} games  ",
        f"**Updated (UTC):** {datetime.now(timezone.utc).isoformat(timespec='seconds')}  ",
        f"**Elapsed:** {elapsed:.1f} seconds  ",
        f"**Stopped races:** {data['stopped_races']:,}  ",
        f"**Invalid races:** {data['invalid_races']:,}",
        "",
        "## Configuration",
        "",
        f"- Seed: {config['seed']}",
        f"- Players per game: {config['players']}",
        f"- Eligible pool ({len(config['pool'])}): {', '.join(config['pool'])}",
        f"- Assignment: {'Every ordered assignment exactly once' if config['exhaustive'] else 'Balanced rotations' if config['balanced'] else 'Random'}",
        f"- Boards: {' → '.join(config['boards'])}",
        f"- Policy: {config['policy']}",
        f"- Log level: {config['log_level']}",
        f"- Engine version: {config['version']}",
        f"- Python: {config['python']}",
        f"- Engine hash: `{config['engine_hash']}`",
        f"- Board hash: `{config['board_hash']}`",
        f"- JSONL log: `{log_path}`",
        "",
        "Each racer stays with the same player for all races in a game. "
        "Game wins use total points; tied winners each receive a win. "
        "Placement rates exclude stopped and invalid races. Points include points earned in stopped races.",
        "",
        "## Game results",
        "",
        "| Racer | Games | Wins | Win rate | 95% Wilson interval | Mean game points |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name in sorted(data["game_samples"], key=lambda n: (
            -data["game_wins"][n] / data["game_samples"][n], n)):
        count, wins = data["game_samples"][name], data["game_wins"][name]
        interval = wilson(wins, count)
        lines.append(f"| {name} | {count:,} | {wins:,} | {percent(wins/count)} | "
                     f"{percent(interval[0])}–{percent(interval[1])} | {data['game_points'][name]/count:.2f} |")
    lines += ["", "## Race results by board", "",
              "| Racer | Board | Samples | Resolved | First | Top two | Mean points | Stopped | Invalid |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in data["racers"]:
        lines.append(f"| {row['racer']} | {row['board']} | {row['samples']:,} | {row['resolved']:,} | "
                     f"{percent(row['first_rate'])} | {percent(row['top_two_rate'])} | "
                     f"{row['mean_points']:.2f} | {row['stopped']:,} | {row['invalid']:,} |")
    lines += ["", "Intervals are descriptive binomial approximations. Games share opponents and "
              "each assignment receives one seeded trial, so these intervals do not capture all sources of uncertainty.", ""]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8")
    temporary.replace(path)
