"""Streaming, chronological event log and console output."""
import json
import uuid
from pathlib import Path


class EventLog:
    RESULT_EVENTS = frozenset({"config", "game_start", "race_start", "race_result",
                               "game_result", "run_end", "stopped"})

    def __init__(self, directory, level="full"):
        if level not in ("full", "results"):
            raise ValueError("Unknown log level")
        self.level = level
        self.run_id = uuid.uuid4().hex
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / (self.run_id + ".jsonl")
        self.file = self.path.open("x", encoding="utf-8")
        self.sequence = 0
        self.game = self.race = self.turn = None
        self.listener = None

    @property
    def quiet(self):
        return self.level == "results" and self.listener is None

    def write(self, event_type, actor=None, turn=None, details=None, **extra):
        if self.level == "results" and event_type not in self.RESULT_EVENTS:
            if self.listener:
                self.listener(dict(event_type=event_type, actor=actor, details=details or {}))
            return None
        self.sequence += 1
        event = dict(run_id=self.run_id, sequence=self.sequence, game=self.game,
                     race=self.race, turn=turn if turn is not None else self.turn,
                     event_type=event_type, actor=actor, details=details or {})
        event.update(extra)
        self.file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
        if self.listener:
            self.listener(event)
        return event

    def close(self):
        self.file.close()


class Console:
    def __init__(self, mode, read=input, output=print):
        self.mode, self.read, self.output = mode, read, output
        self.started_turn = False

    def event(self, event):
        if self.mode not in ("full", "verbose"):
            return
        if event["event_type"] == "turn":
            if self.mode == "full" and self.started_turn:
                self.read("Press Enter for the next turn ")
            self.started_turn = True
        self.output(f'{event["event_type"]}: {event["actor"] or ""} {event["details"]}')

    def game_result(self, index, scores, races):
        if self.mode == "none":
            return
        if self.mode == "fast":
            self.output(f"Game {index + 1}: {scores}")
        else:
            self.output(f"Game {index + 1}: {scores}")
            if self.mode == "short":
                for race in races:
                    self.output(f'  {race["board"]}: {race["places"]} {race["status"]}')

    def between_games(self):
        if self.mode in ("short", "verbose"):
            self.read("Press Enter for the next game ")
