"""Placement rates use completed races only. Points include stopped races."""
from dataclasses import dataclass, field
from math import sqrt


def wilson(successes, count):
    if not count:
        return None
    z = 1.96
    p = successes / count
    denominator = 1 + z*z/count
    center = (p + z*z/(2*count)) / denominator
    margin = z * sqrt(p*(1-p)/count + z*z/(4*count*count)) / denominator
    return [max(0, center-margin), min(1, center+margin)]


@dataclass
class Sample:
    count: int = 0
    resolved: int = 0
    first: int = 0
    top_two: int = 0
    stopped: int = 0
    invalid: int = 0
    points: float = 0
    squares: float = 0

    def add(self, place, points, status):
        self.count += 1
        self.points += points
        self.squares += points*points
        if status != "complete":
            if status == "stopped":
                self.stopped += 1
            else:
                self.invalid += 1
            return
        self.resolved += 1
        self.first += place == 1
        self.top_two += place in (1, 2)

    def summary(self):
        mean = self.points / self.count if self.count else 0
        variance = max(0, (self.squares-self.count*mean*mean)/(self.count-1)) if self.count > 1 else 0
        error = 1.96*sqrt(variance/self.count) if self.count > 1 else None
        return dict(samples=self.count, resolved=self.resolved, stopped=self.stopped,
                    invalid=self.invalid, first_rate=self.first/self.resolved if self.resolved else None,
                    top_two_rate=self.top_two/self.resolved if self.resolved else None,
                    first_ci=wilson(self.first, self.resolved),
                    top_two_ci=wilson(self.top_two, self.resolved),
                    mean_points=mean, points_ci=[mean-error, mean+error] if error is not None else None)


@dataclass
class Statistics:
    samples: dict = field(default_factory=dict)
    game_points: dict = field(default_factory=dict)
    game_samples: dict = field(default_factory=dict)
    game_wins: dict = field(default_factory=dict)
    games: int = 0
    stopped_races: int = 0
    invalid_races: int = 0

    def race(self, board, size, policy, places, points, status):
        self.stopped_races += status == "stopped"
        self.invalid_races += status == "invalid"
        for name, value in points.items():
            key = (name, board, size, policy)
            place = places.index(name)+1 if name in places else None
            self.samples.setdefault(key, Sample()).add(place, value, status)

    def game(self, scores):
        self.games += 1
        best = max(scores.values()) if scores else None
        for name, value in scores.items():
            self.game_points[name] = self.game_points.get(name, 0) + value
            self.game_samples[name] = self.game_samples.get(name, 0) + 1
            self.game_wins[name] = self.game_wins.get(name, 0) + (value == best)

    def summary(self):
        rows = [dict(racer=n, board=b, race_size=s, policy=p, **sample.summary())
                for (n,b,s,p), sample in sorted(self.samples.items())]
        return dict(games=self.games, stopped_races=self.stopped_races,
                    invalid_races=self.invalid_races, game_points=self.game_points,
                    game_samples=self.game_samples, game_wins=self.game_wins, racers=rows)
