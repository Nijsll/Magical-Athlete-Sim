from typing import Protocol, Sequence, TypeVar
import json

T = TypeVar("T")


class DecisionPolicy(Protocol):
    name: str

    def choose(self, options: Sequence[T], rng, *, reason: str) -> T: ...
    def reroll(self, racer: str, roll: int) -> bool: ...
    def use(self, racer: str, ability: str, baseline: bool) -> bool: ...


class BaselinePolicy:
    name = "baseline-v1"

    def __init__(self, thresholds=None):
        self.thresholds = dict(thresholds or {})
        if self.thresholds:
            self.name = "baseline-v1:" + json.dumps(self.thresholds, sort_keys=True, separators=(",", ":"))

    def choose(self, options, rng, *, reason):
        return rng.choice(list(options))

    def reroll(self, racer, roll):
        return roll <= self.thresholds.get(racer, 3)

    def use(self, racer, ability, baseline):
        return baseline
