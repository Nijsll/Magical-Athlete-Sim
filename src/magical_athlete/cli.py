"""Command-line entry point for the simulator."""

import argparse

from magical_athlete import __version__


def main(argv: list[str] | None = None) -> int:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="magical-athlete",
        description="Magical Athlete simulator. Simulation commands are not implemented yet.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args(argv)
    parser.print_help()
    return 0
