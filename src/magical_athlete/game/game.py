"""Fixed assignments, race resets and championship scoring."""
from dataclasses import dataclass, field
from magical_athlete.engine.race import Race

AWARDS = ((3, 1), (4, 2), (4, 2), (5, 3))
DEFAULT_BOARDS = ("mild-mile", "wild", "mild-mile", "wild")


@dataclass
class GameState:
    racers: tuple
    scores: dict = field(default_factory=dict)
    races: list = field(default_factory=list)

    def __post_init__(self):
        self.scores = dict.fromkeys(self.racers, 0)


def play(names, boards, rng, policy, log, stats, game_index):
    game = GameState(tuple(names))
    for index, board in enumerate(boards):
        log.race = index
        race = Race(names, board, rng, lambda **e: log.write(**e), policy, quiet=log.quiet)
        log.write("race_start", details=dict(board=board, racers=list(names)))
        places = race.run()
        points = {r.name: r.points for r in race.racers}
        valid = (len(places) <= 2 and len(places) == len(set(places))
                 and all(n in points for n in places) and bool(places))
        status = "stopped" if race.stopped else "complete" if valid else "invalid"
        awards = AWARDS[index]
        if status != "invalid":
            for place, name in enumerate(places[:2]):
                points[name] += awards[place]
            for racer in race.racers:
                if racer.state.get("double_award"):
                    points[racer.name] += awards[1]
        for name, value in points.items():
            game.scores[name] += value
        result = dict(board=board, places=places, points=points, status=status)
        game.races.append(result)
        stats.race(board, len(names), policy.name, places, points, status)
        log.write("race_result", details=dict(**result, policy=policy.name, size=len(names)))
    log.race = None
    best = max(game.scores.values())
    log.write("game_result", details=dict(scores=game.scores,
              winners=[n for n, score in game.scores.items() if score == best]))
    stats.game(game.scores)
    return game
