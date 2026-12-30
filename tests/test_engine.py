import itertools
import random
import unittest
from magical_athlete.engine.model import Board, BOARDS
from magical_athlete.engine.race import Race


def make(names, board="mild-mile", rolls=(3,)):
    events = []
    dice = itertools.cycle(rolls)
    race = Race(names, board, random.Random(12), events.append if False else lambda **e: events.append(e),
                dice=lambda: next(dice))
    return race, race.racers, events


def one_turn(names, rolls=(3,), board="mild-mile", positions=None):
    race, racers, events = make(names, board, rolls)
    if positions:
        for r, p in zip(racers, positions):
            r.position = p
    emit = race.emit
    def capture(**e):
        emit(**e)
        if e["event_type"] == "turn_end":
            race.stopped = True
    race.emit = capture
    race.run()
    return race, racers, events


class MovementTests(unittest.TestCase):
    def test_board_validation(self):
        for effects in ({0: ("trip", 0)}, {31: ("star", 1)}, {3: ("arrow", 0)}, {2: ("bad", 0)}):
            with self.assertRaises(ValueError):
                Board("bad", effects)

    def test_arrows_stars_trips_and_clamp(self):
        race, (r, *_), events = make(["A","B","C"], "wild")
        race.move(r, 1)
        self.assertEqual(r.points, 1)
        race.move(r, 6)
        self.assertEqual(r.position, 10)
        race.move(r, -5)
        self.assertTrue(r.tripped)
        race.move(r, -100)
        self.assertEqual(r.position, 0)
        self.assertEqual([e["details"]["movement"] for e in events if e["event_type"] == "move"][:3],
                         ["additional", "additional", "additional"])

    def test_zero_and_warp_do_not_pass(self):
        race, (a,b,c), events = make(["A","Banana","C"])
        b.position = 2
        race.move(a, 0)
        race.warp(a, 4)
        self.assertFalse(a.tripped)
        race.warp(a, 0)
        race.move(a, 4)
        self.assertTrue(a.tripped)

    def test_stickler_exact(self):
        race, (a,b,c), _ = make(["A","Stickler","C"])
        a.position = 28
        race.move(a, 3)
        self.assertEqual(a.position, 28)
        race.move(a, 2)
        self.assertEqual(race.finished, ["A"])

    def test_tripped_turn_recovers(self):
        race, racers, _ = make(["A","B","C"])
        racers[0].tripped = True
        emit = race.emit
        def stop(**e):
            emit(**e)
            if e["event_type"] == "turn_end":
                race.stopped = True
        race.emit = stop
        race.run()
        self.assertFalse(racers[0].tripped)
        self.assertEqual(racers[0].position, 0)


class AbilityTests(unittest.TestCase):
    def test_main_move_abilities(self):
        cases = [
            ("Alchemist", (2,), 4), ("Blimp", (2,), 5), ("Hare", (2,), 4),
            ("Legs", (1,), 5), ("Magician", (2, 3, 5), 5),
            ("Rocket Scientist", (3,), 6), ("Gunk", (3,), 3),
        ]
        for name, rolls, expected in cases:
            with self.subTest(name=name):
                _, racers, _ = one_turn([name,"A","B"], rolls)
                self.assertEqual(racers[0].position, expected)
                if name == "Rocket Scientist":
                    self.assertTrue(racers[0].tripped)

    def test_blimp_and_hare_conditions(self):
        _, rs, _ = one_turn(["Blimp","A","B"], (3,), positions=[15,0,0])
        self.assertEqual(rs[0].position, 17)
        _, rs, _ = one_turn(["Hare","A","B"], (3,), positions=[4,2,1])
        self.assertEqual(rs[0].position, 4)

    def test_gunk_coach(self):
        _, rs, _ = one_turn(["A","Gunk","Coach"], (4,))
        self.assertEqual(rs[0].position, 4)

    def test_sisyphus(self):
        _, rs, _ = one_turn(["Sisyphus","A","B"], (6,), positions=[9,0,0])
        self.assertEqual((rs[0].position, rs[0].points), (0,3))

    def test_loveable_loser(self):
        _, rs, _ = one_turn(["Loveable Loser","A","B"], (2,), positions=[0,3,4])
        self.assertEqual(rs[0].points, 1)

    def test_cheerleader_last(self):
        _, rs, _ = one_turn(["Cheerleader","A","B"], (2,), positions=[0,4,5])
        self.assertEqual(rs[0].position, 5)

    def test_hypnotist_flip_and_third_wheel(self):
        _, rs, _ = one_turn(["Hypnotist","A","B"], (2,), positions=[2,9,6])
        self.assertEqual(rs[1].position, 2)
        _, rs, _ = one_turn(["Flip Flop","A","B"], (2,), positions=[2,9,6])
        self.assertEqual((rs[0].position, rs[1].position), (9,2))
        _, rs, _ = one_turn(["Third Wheel","A","B"], (2,), positions=[2,9,9])
        self.assertEqual(rs[0].position, 11)

    def test_banana_centaur_leaptoad(self):
        race, (a,b,c), _ = make(["Centaur","Banana","A"])
        b.position, c.position = 2, 4
        race.move(a, 5)
        self.assertTrue(a.tripped)
        self.assertEqual((b.position,c.position), (0,2))
        race, (a,b,c), _ = make(["Leaptoad","A","B"])
        b.position, c.position = 1, 3
        race.move(a, 3)
        self.assertEqual(a.position, 5)

    def test_baba_duelist(self):
        race, (a,b,c), _ = make(["Duelist","Baba Yaga","A"], rolls=(6,1))
        a.position = b.position = 5
        race.sharing(a)
        self.assertEqual(a.position, 7)
        self.assertTrue(a.tripped)

    def test_huge_baby_banana(self):
        race, (a,b,c), _ = make(["Huge Baby","Banana","A"])
        b.position = 5
        race.move(a, 5)
        self.assertEqual(b.position, 4)
        self.assertTrue(a.tripped)

    def test_mouth_elimination(self):
        race, (a,b,c), _ = make(["M.O.U.T.H.","A","B"])
        b.position = 4
        race.move(a, 4)
        self.assertTrue(b.eliminated)
        race.move(a, 26)
        self.assertEqual(race.run(), ["M.O.U.T.H.","B"])

    def test_romantic_and_heckler(self):
        race, (a,b,c), _ = make(["A","B","Romantic"])
        b.position = 3
        race.move(a, 3)
        self.assertEqual(c.position, 2)
        _, rs, _ = one_turn(["A","Heckler","B"], (1,))
        self.assertEqual(rs[1].position, 2)

    def test_roll_watchers_order(self):
        race, (a,b,c,d), events = make(["A","Skipper","Inchworm","Lackey"])
        race.roll_effects(a, 1)
        self.assertEqual(c.position, 1)
        self.assertIs(race.next_racer, b)
        race.roll_effects(a, 6)
        self.assertEqual(d.position, 2)
        triggers = [e["details"]["ability"] for e in events if e["event_type"] == "trigger"]
        self.assertEqual(triggers[:2], ["Inchworm","Skipper"])

    def test_dicemonger_reroll(self):
        _, rs, events = one_turn(["A","Dicemonger","B"], (2,5), positions=(1,0,0))
        self.assertEqual((rs[0].position, rs[1].position), (6,1))
        self.assertTrue(any(e["event_type"] == "reroll" for e in events))

    def test_dicemonger_cannot_be_used_when_tied_or_ahead(self):
        for position in (1, 2):
            with self.subTest(dicemonger_position=position):
                _, rs, events = one_turn(["A", "Dicemonger", "B"], (2, 5),
                                         positions=(1, position, 0))
                self.assertEqual(rs[0].position, 3)
                self.assertEqual(rs[1].position, position)
                self.assertFalse(any(e["event_type"] == "reroll" for e in events))

    def test_magician_can_still_use_own_rerolls(self):
        _, rs, events = one_turn(["Magician", "Dicemonger", "B"], (2, 5),
                                 positions=(1, 2, 0))
        self.assertEqual(rs[0].position, 6)
        self.assertTrue(any(e["event_type"] == "reroll" for e in events))

    def test_genius_and_mastermind(self):
        race, rs, _ = one_turn(["Genius","A","B"], (1,))
        self.assertIs(race.next_racer, rs[0])
        race, (a,b,c), _ = make(["Mastermind","A","B"])
        a.state["prediction"] = b.name
        b.position = 29
        race.move(b, 1)
        self.assertEqual(race.finished, ["A","Mastermind"])

    def test_mastermind_self_prediction(self):
        race, (a,b,c), _ = make(["Mastermind","A","B"])
        a.state["prediction"] = a.name
        race.move(a, 30)
        self.assertTrue(race.ended)
        self.assertTrue(a.state["double_award"])

    def test_copy_deferred_and_scoocher(self):
        race, (a,b,c), _ = make(["Copy Cat","Blimp","A"])
        b.position = 4
        race.refresh_copy()
        self.assertEqual(race.ability(a), "Blimp")
        race.move(c, 8)
        self.assertEqual(race.ability(a), "A")
        race, (a,b,c), _ = make(["Scoocher","Alchemist","A"])
        race.optional(b, "Alchemist", True)
        race.drain()
        self.assertEqual(a.position, 1)
        for _ in range(101):
            race.trigger(b, "Alchemist")
            if race.stopped:
                break
        self.assertTrue(race.stopped)

    def test_scoocher_huge_baby_loop_stops(self):
        race, (a,b,c), events = make(["Scoocher","Huge Baby","A"])
        b.position = 5
        race.move(a, 5)
        self.assertTrue(race.stopped)
        self.assertEqual(len(race.triggers), 101)
        self.assertEqual(events[-1]["event_type"], "stopped")

    def test_suckerfish_follows_after_leader(self):
        race, (a,b,c), _ = make(["A","Suckerfish","B"])
        a.position = b.position = 28
        race.move(a, 2)
        self.assertEqual(race.finished, ["A","Suckerfish"])

    def test_rocket_trips_after_arrow(self):
        _, rs, events = one_turn(["Rocket Scientist","A","B"], (3,), "wild", [1,0,0])
        self.assertEqual(rs[0].position, 10)
        self.assertTrue(rs[0].tripped)

    def test_party_animal_huge_baby(self):
        _, rs, _ = one_turn(["Party Animal","Huge Baby","A"], (2,), positions=[5,4,7])
        self.assertGreater(rs[0].position, 5)
        race, (party, baby, other), _ = make(["Party Animal","Huge Baby","A"])
        party.position, baby.position, other.position = 5, 4, 6
        race.party_move(party)
        self.assertEqual((party.position,baby.position,other.position), (4,5,4))


if __name__ == "__main__":
    unittest.main()
