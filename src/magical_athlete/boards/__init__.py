"""Validated board definitions, bundled with the package."""
from dataclasses import dataclass
from importlib.resources import files
import json
from pathlib import Path


@dataclass(frozen=True)
class Board:
    name: str
    effects: dict[int, tuple[str, int]]
    finish: int = 30
    corners: tuple[int, int] = (12, 15)

    def __post_init__(self):
        if self.finish < 1 or any(not 0 < c < self.finish for c in self.corners):
            raise ValueError("Invalid board boundaries")
        for position, (effect, value) in self.effects.items():
            if not 0 < position < self.finish or effect not in {"star", "trip", "arrow"}:
                raise ValueError("Invalid board effect")
            if (effect == "arrow" and value == 0 or effect == "star" and value < 1
                    or effect == "trip" and value != 0):
                raise ValueError("Invalid board effect value")


def load_boards(path=None):
    source = Path(path) if path is not None else files(__package__).joinpath("definitions.json")
    data = json.loads(source.read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Unsupported board definition version")
    return {name: Board(name, {int(p): tuple(e) for p,e in b["effects"].items()},
                        b["finish"], tuple(b["corners"]))
            for name,b in data["boards"].items()}


BOARDS = load_boards()
