# Magical Athlete Simulator

A Python project for simulating Magical Athlete and comparing racer performance. The package is scaffolded; the race engine and simulation commands are not implemented yet.

See [the design](docs/DESIGN.md) and [the decisions worksheet](docs/OPEN_DECISIONS.md) for the intended behavior.

## Setup

Install Python 3.11 or newer. From the project directory, create and activate a virtual environment on Windows PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

If PowerShell prevents activation, use `.\.venv\Scripts\python.exe` directly for the commands below.

## Check the project

```powershell
python -m unittest discover -s tests -v
python -m magical_athlete --version
magical-athlete --help
```

## Layout

- `src/magical_athlete/` contains the package and its command-line entry point.
- `engine/`, `racers/` and `boards/` are reserved for game mechanics.
- `game/`, `strategies/` and `simulation/` are reserved for game progression and experiments.
- `reporting/` is reserved for console output and full file logs.
- `tests/` contains automated tests.
- `docs/` contains rules and design decisions.
