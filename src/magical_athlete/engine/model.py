from dataclasses import dataclass, field
from magical_athlete.boards import Board, BOARDS

@dataclass(eq=False)
class Racer:
    name: str
    position: int = 0
    tripped: bool = False
    points: int = 0
    finished: bool = False
    eliminated: bool = False
    state: dict = field(default_factory=dict)
