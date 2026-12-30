"""Race resolver. All nested actions finish before the next scheduled turn."""
from collections import deque
from functools import wraps
from .model import BOARDS, Racer
from magical_athlete.strategies.policy import BaselinePolicy


def resolving(method):
    """Drain deferred actions after the outer action and all its effects."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        self._actions += 1
        try:
            return method(self, *args, **kwargs)
        finally:
            self._actions -= 1
            if not self._actions:
                self.drain()
    return wrapped


class Race:
    def __init__(self, names, board, rng, emit=lambda **kw: None, policy=None, dice=None, quiet=False):
        if len(set(names)) != len(names) or len(names) < 3:
            raise ValueError("A race needs at least three distinct racers")
        self.racers = [Racer(n) for n in names]
        self._names = frozenset(names)
        self.board = BOARDS[board] if isinstance(board, str) else board
        self.rng, self.emit = rng, emit
        self.quiet = quiet
        self.policy = policy or BaselinePolicy()
        self.dice = dice or (lambda: rng.randint(1, 6))
        self.turn = 0
        self.finished = []
        self.triggers = []
        self.stopped = False
        self.ended = False
        self.current = None
        self.next_racer = None
        self._sharing = set()
        self._depth = 0
        self._actions = 0
        self._pending = deque()
        self._copy_pending = False
        self._draining = False
        self._initialized = False

    def defer(self, action, **context):
        self._pending.append((action, context))

    def queue_copy(self):
        self._copy_pending = True

    def drain(self):
        if self._draining:
            return
        self._draining = True
        try:
            while self._pending and not self.stopped and not self.ended:
                action, context = self._pending.popleft()
                action(**context)
            if self._copy_pending and not self.stopped and not self.ended:
                self.refresh_copy()
            if self.ended or self.stopped:
                self._pending.clear()
        finally:
            self._draining = False

    def scoocher_step(self, r):
        if not r.finished and not r.eliminated and self.trigger(r, "Scoocher"):
            self.move(r, 1)

    def event(self, kind, actor=None, **details):
        if self.quiet and kind != "stopped":
            return
        self.emit(event_type=kind, actor=actor, turn=self.turn, details=details)

    def active(self):
        return [r for r in self.racers if not r.finished and not r.eliminated]

    def ordered(self, first=None):
        i = self.racers.index(first) if first is not None else 0
        return [r for r in self.racers[i:] + self.racers[:i]
                if not r.finished and not r.eliminated]

    def ability(self, r):
        return r.state.get("copy", "") if r.name == "Copy Cat" else r.name

    def with_ability(self, name):
        if name not in self._names and "Copy Cat" not in self._names:
            return []
        return [r for r in self.ordered(self.current) if self.ability(r) == name]

    def choose(self, r, options, reason):
        choice = self.policy.choose(options, self.rng, reason=reason)
        self.event("decision", r.name, options=[getattr(x, "name", x) for x in options],
                   choice=getattr(choice, "name", choice), policy=self.policy.name, reason=reason)
        return choice

    def optional(self, r, ability, use):
        use = self.policy.use(r.name, ability, use)
        self.event("decision", r.name, options=["decline", "use"],
                   choice="use" if use else "decline", policy=self.policy.name, reason=ability)
        return use and self.trigger(r, ability)

    def preview(self, r, amount):
        """Estimate the landing position after board arrows for movement choices."""
        pos = r.position
        if not amount:
            return pos
        stickler = bool(self.with_ability("Stickler")) and self.ability(r) != "Stickler"
        for _ in range(32):
            target = max(0, pos + max(0, amount)) if _ == 0 else max(0, pos + amount)
            if target > self.board.finish and stickler:
                return pos
            pos = min(target, self.board.finish)
            effect, amount = self.board.effects.get(pos, ("normal", 0))
            if effect != "arrow":
                break
        return pos

    def trigger(self, r, ability):
        if self.stopped or self.ended:
            return False
        self.triggers.append(ability)
        self.event("trigger", r.name, ability=ability)
        if len(self.triggers) > 100:
            self.stopped = True
            self.event("stopped", reason="trigger limit", history=list(self.triggers))
            return False
        if ability != "Scoocher":
            for s in self.with_ability("Scoocher"):
                if s is not r:
                    self.defer(self.scoocher_step, r=s)
        return not self.stopped

    def roll(self, r, kind="roll"):
        n = self.dice()
        if not 1 <= n <= 6:
            raise ValueError("Die must return 1 through 6")
        self.event(kind, r.name, roll=n)
        return n

    def refresh_copy(self):
        self._copy_pending = False
        for c in self.with_ability_identity("Copy Cat"):
            if c.finished or c.eliminated:
                continue
            others = [r for r in self.active() if r is not c and r.name != "Copy Cat"]
            if not others:
                continue
            lead = max(r.position for r in others)
            leaders = [r for r in others if r.position == lead]
            key = tuple(r.name for r in leaders)
            picked = self.choose(c, leaders, "copy leader")
            c.state.update(copy=picked.name, copy_source=picked.name, leaders=key)

    def with_ability_identity(self, name):
        return [r for r in self.racers if r.name == name]

    @resolving
    def party_move(self, party):
        """Move the group together before resolving the resulting encounters."""
        destination = party.position
        moved = []
        for r in self.ordered(party):
            if r is party or r.position == destination:
                continue
            old = r.position
            step = 1 if old < destination else -1
            if self.ability(r) == "Leaptoad":
                # Its movement rule can skip occupied spaces.
                self.move(r, step)
                continue
            r.position += step
            moved.append((r, r.position))
            self.event("move", r.name, before=old, after=r.position, movement="party")
            self.queue_copy()
        # Huge Baby's arrival pushes everyone sharing the destination.
        for r, position in moved:
            if self.stopped or self.ended:
                break
            if r.position == position and self.ability(r) == "Huge Baby":
                if not self.land(r):
                    self.sharing(r)
        for r, position in moved:
            if self.stopped or self.ended:
                break
            if r.position != position or self.ability(r) == "Huge Baby":
                continue
            if not self.land(r):
                self.sharing(r)

    def finish(self, r):
        if r.finished or r.eliminated:
            return
        r.finished = True
        self.finished.append(r.name)
        self.event("finish", r.name, place=len(self.finished))
        if len(self.finished) == 1:
            if self.ability(r) == "Mastermind" and r.state.get("prediction") == r.name:
                r.state["double_award"] = True
                self.event("prediction", r.name, success=True, double_award=True)
                self.ended = True
                return
            for m in self.with_ability("Mastermind"):
                if m.state.get("prediction") == r.name:
                    m.finished = True
                    self.finished.append(m.name)
                    self.event("finish", m.name, place=2, reason="prediction")
                    break
        if len(self.finished) >= 2:
            self.ended = True

    @resolving
    def warp(self, r, position):
        if self.stopped or self.ended or r.finished or r.eliminated:
            return
        old = r.position
        r.position = max(0, min(self.board.finish, position))
        if old != r.position:
            self.queue_copy()
        self.event("warp", r.name, before=old, after=r.position)
        if r.position == self.board.finish:
            self.finish(r)
        elif old != r.position:
            if not self.land(r):
                self.sharing(r)

    def land(self, r):
        if r.finished or r.eliminated or self.stopped or self.ended:
            return False
        effect, value = self.board.effects.get(r.position, ("normal", 0))
        if effect == "star":
            r.points += value
            self.event("star", r.name, points=value)
        elif effect == "trip":
            self.trip(r)
        elif effect == "arrow":
            before = r.position
            self.move(r, value, "additional")
            return r.position != before
        return False

    def trip(self, r):
        if not r.finished and not r.eliminated:
            r.tripped = True
            self.event("trip", r.name)

    @resolving
    def move(self, r, amount, kind="additional"):
        if self.stopped or self.ended or r.finished or r.eliminated or not amount:
            return
        self._depth += 1
        try:
            if self._depth > 150:
                self.stopped = True
                self.event("stopped", reason="action depth", history=list(self.triggers))
                return
            old = r.position
            target = max(0, old + amount)
            if target > self.board.finish and self.ability(r) != "Stickler" and self.with_ability("Stickler"):
                return
            skipped = 0
            if self.ability(r) == "Leaptoad" and kind != "push":
                step = 1 if amount > 0 else -1
                pos, remaining = old, abs(amount)
                occupied = {x.position for x in self.active() if x is not r}
                while remaining and 0 < pos < self.board.finish or remaining and pos == 0 and step > 0:
                    pos += step
                    if pos in occupied and pos not in (0, self.board.finish):
                        skipped += 1
                    else:
                        remaining -= 1
                    if pos <= 0 or pos >= self.board.finish:
                        break
                target = max(0, pos + step * remaining)
            r.position = min(target, self.board.finish)
            if r.position == old:
                return
            self.queue_copy()
            self.event("move", r.name, before=old, after=r.position, movement=kind)
            followers = []
            if kind not in ("push", "follow"):
                followers = [s for s in self.with_ability("Suckerfish")
                             if s is not r and s.position == old and r.position > old]
            if kind != "push":
                for x in list(self.ordered(r)):
                    if x is r:
                        continue
                    if old < x.position < r.position:
                        if self.ability(x) == "Banana" and self.trigger(x, "Banana"):
                            self.trip(r)
                        if self.ability(r) == "Centaur" and self.trigger(r, "Centaur"):
                            self.move(x, -2)
            for _ in range(skipped):
                self.trigger(r, "Leaptoad")
            if r.position == self.board.finish:
                self.finish(r)
            else:
                if not self.land(r):
                    self.sharing(r)
            for s in followers:
                if (not s.finished and not s.eliminated and r.position > s.position
                        and self.optional(s, "Suckerfish", True)):
                    self.move(s, max(0, r.position - s.position), "follow")
        finally:
            self._depth -= 1

    @resolving
    def sharing(self, arrival):
        if self.stopped or self.ended or arrival.finished or arrival.eliminated:
            return
        for r in self.ordered(self.current):
            if self.stopped or self.ended or arrival.finished or arrival.eliminated:
                break
            if r.finished or r.eliminated:
                continue
            a = self.ability(r)
            if a == "Romantic":
                partners = [x for x in self.active() if x is not arrival and x.position == arrival.position]
                key = ("Romantic", arrival.name, arrival.position, r.name)
                if len(partners) == 1 and key not in self._sharing:
                    self._sharing.add(key)
                    try:
                        if self.trigger(r, a):
                            self.move(r, 2)
                    finally:
                        self._sharing.discard(key)
                continue
            if r.position != arrival.position:
                continue
            others = [x for x in self.active() if x is not r and x.position == r.position]
            if not others:
                continue
            key = (a, r.name, tuple(x.name for x in others), r.position)
            if key in self._sharing:
                continue
            self._sharing.add(key)
            try:
                if a == "Huge Baby" and not all(x.position == 0 for x in self.active()):
                    for x in others:
                        if self.trigger(r, a):
                            if self.ability(x) == "Banana" and self.trigger(x, "Banana"):
                                self.trip(r)
                            self.move(x, -1, "push")
                elif a == "Baba Yaga":
                    for x in others:
                        if self.trigger(r, a):
                            self.trip(x)
                elif a == "Duelist":
                    x = self.choose(r, others, "duel target")
                    if self.optional(r, a, True):
                        winner = r if self.roll(r, "duel_roll") >= self.roll(x, "duel_roll") else x
                        self.move(winner, 2)
                        if self.ability(x) == "Baba Yaga" and not r.finished:
                            self.trip(r)
                        if self.ability(r) == "Baba Yaga" and winner is not r:
                            self.trip(x)
                elif a == "M.O.U.T.H." and r is arrival and len(others) == 1:
                    if self.trigger(r, a):
                        x = others[0]
                        x.eliminated = True
                        self.event("eliminate", x.name, by=r.name)
            finally:
                self._sharing.discard(key)

    @resolving
    def before_main(self, r):
        a = self.ability(r)
        bonus = 0
        if a == "Mastermind" and "prediction" not in r.state:
            r.state["prediction"] = self.choose(r, self.active(), "winner prediction").name
            self.trigger(r, a)
        if a == "Loveable Loser" and all(r.position < x.position for x in self.active() if x is not r):
            if self.trigger(r, a):
                r.points += 1
        if a == "Cheerleader":
            last = min(x.position for x in self.active())
            if self.optional(r, a, True):
                for x in list(self.ordered(r)):
                    if x.position == last:
                        self.move(x, 2)
                self.move(r, 1)
        elif a == "Hypnotist":
            opts = [x for x in self.active() if x is not r and x.position > r.position]
            if opts:
                x = self.choose(r, [x for x in opts if x.position == max(y.position for y in opts)], "warp target")
                if self.optional(r, a, True):
                    self.warp(x, r.position)
        elif a == "Third Wheel":
            positions = sorted({x.position for x in self.active()
                                if x is not r and sum(y.position == x.position for y in self.active()) == 2})
            opts = [p for p in positions if p > r.position]
            if opts:
                p = max(opts)
                if self.optional(r, a, True):
                    self.warp(r, p)
        elif a == "Flip Flop":
            opts = [x for x in self.active() if x.position > r.position]
            if opts:
                x = self.choose(r, [x for x in opts if x.position == max(y.position for y in opts)], "swap target")
                if self.optional(r, a, True):
                    old, dest = r.position, x.position
                    r.position, x.position = dest, old
                    self.queue_copy()
                    self.event("swap", r.name, other=x.name, before=old, after=dest)
                    moved_r = self.land(r)
                    moved_x = self.land(x)
                    if not moved_r:
                        self.sharing(r)
                    if not moved_x:
                        self.sharing(x)
                    return None
        elif a == "Party Animal":
            if self.trigger(r, a):
                self.party_move(r)
                bonus = sum(x is not r and x.position == r.position for x in self.active())
        return bonus

    @resolving
    def roll_effects(self, r, roll):
        skip = False
        watchers = self.ordered(r)
        watchers.sort(key=lambda x: self.ability(x) == "Skipper")
        for x in watchers:
            a = self.ability(x)
            if a == "Inchworm" and x is not r and roll == 1:
                if self.trigger(x, a):
                    self.move(x, 1)
                    skip = True
            elif a == "Lackey" and x is not r and roll == 6:
                if self.trigger(x, a):
                    self.move(x, 2)
            elif a == "Skipper" and roll == 1:
                if self.trigger(x, a):
                    self.next_racer = x
        return skip

    def run(self):
        if not self._initialized:
            self._initialized = True
            for r in self.racers:
                if r.name == "Sisyphus":
                    r.points = 4
                    r.state["chips"] = 4
                    self.event("points", r.name, amount=4, reason="before race")
            self.refresh_copy()
        index = 0
        while len(self.finished) < 2 and not self.stopped and not self.ended:
            active = self.active()
            if len(active) <= 1:
                if active:
                    self.finish(active[0])
                break
            if self.turn >= 10000:
                self.stopped = True
                self.event("stopped", reason="turn limit")
                break
            r = self.next_racer if self.next_racer in active else self.racers[index % len(self.racers)]
            self.next_racer = None
            index = (self.racers.index(r) + 1) % len(self.racers)
            if r not in active:
                continue
            self.current = r
            self.turn += 1
            self.triggers = []
            self.event("turn", r.name)
            start = r.position
            if self.ability(r) == "Mastermind" and "prediction" not in r.state:
                r.state["prediction"] = self.choose(r, active, "winner prediction").name
                self.trigger(r, "Mastermind")
            if r.tripped:
                r.tripped = False
                self.event("recover", r.name)
            else:
                bonus = self.before_main(r)
                if bonus is not None and not r.finished and not r.eliminated and not self.stopped:
                    a = self.ability(r)
                    hare_skip = a == "Hare" and all(r.position > x.position for x in self.active() if x is not r)
                    if hare_skip:
                        self.trigger(r, a)
                    else:
                        prediction = None
                        if a == "Genius":
                            prediction = 1
                            self.event("decision", r.name, choice=1, options=list(range(1, 7)), policy=self.policy.name, reason="prediction")
                        if a == "Legs" and self.optional(r, a, True):
                            roll = 5
                            rolled = False
                        else:
                            rolled = True
                            roll = self.roll(r)
                            limit = 2 if a == "Magician" else 0
                            for attempt in range(100):
                                allowed = attempt < limit or any(
                                    d.position < r.position for d in self.with_ability("Dicemonger")
                                )
                                if not allowed:
                                    break
                                reroll = self.policy.reroll(r.name, roll)
                                self.event("decision", r.name, options=["keep", "reroll"],
                                           choice="reroll" if reroll else "keep", policy=self.policy.name)
                                if not reroll:
                                    break
                                if a == "Magician":
                                    self.trigger(r, a)
                                for d in self.with_ability("Dicemonger"):
                                    if d is not r and self.trigger(d, "Dicemonger"):
                                        self.move(d, 1)
                                if a != "Magician":
                                    for s in self.with_ability("Scoocher"):
                                        self.defer(self.scoocher_step, r=s)
                                roll = self.roll(r, "reroll")
                                self.drain()
                            else:
                                self.stopped = True
                                self.event("stopped", reason="reroll limit", history=list(self.triggers))
                        skip = self.roll_effects(r, roll) if rolled else False
                        move = roll
                        if a == "Alchemist" and roll <= 2:
                            use = self.preview(r, 4) > self.preview(r, roll)
                            if self.optional(r, a, use): move = 4
                        elif a == "Hare":
                            if self.trigger(r, a): move += 2
                        elif a == "Blimp":
                            if self.trigger(r, a): move += 3 if start < 15 else -1
                        elif a == "Sisyphus" and roll == 6:
                            if self.trigger(r, a):
                                self.warp(r, 0)
                                if r.state.get("chips", 0):
                                    r.state["chips"] -= 1
                                    r.points -= 1
                                    self.event("points", r.name, amount=-1, reason="Sisyphus")
                            skip = True
                        rocket = False
                        if a == "Rocket Scientist":
                            rocket = self.optional(r, a, self.preview(r, move*2) > self.preview(r, move))
                        if rocket:
                            move *= 2
                        move += bonus
                        for g in self.with_ability("Gunk"):
                            if g is not r and self.trigger(g, "Gunk"):
                                move -= 1
                        for c in self.with_ability("Coach"):
                            if c.position == r.position and self.trigger(c, "Coach"):
                                move += 1
                        if not skip:
                            self.move(r, max(0, move), "main")
                        if rocket:
                            self.trip(r)
                        if prediction == roll and self.trigger(r, "Genius"):
                            if self.next_racer is None:
                                self.next_racer = r
            self.drain()
            for h in self.with_ability("Heckler") if not self.ended else []:
                if h is not r and abs(r.position - start) <= 1 and self.trigger(h, "Heckler"):
                    self.move(h, 2)
            self.drain()
            self.event("turn_end", r.name)
        return self.finished[:2]
