# Magical Athlete simulator design

## Purpose and scope

Build a Python simulator to compare racer strength on Mild Mile and Wild. Rules are based on `docs/Rules.txt`, `docs/Racers.txt` and the decisions in `docs/OPEN_DECISIONS.md`. This document records the agreed simulation format and interpretations.

The default experiment assigns each player one racer at random, without duplicates within a game. The same racer competes in all four races of that game. Each race starts with fresh positions, trip status, ability state and race-local points. Game points accumulate across races. This format replaces official drafting and choosing a different racer for each race. The two-player version is excluded, as are Egg and Twin. Official drafting and racer selection are outside the initial scope.

Support individual races for focused tests and experiments. For default games, use 3–6 players and alternate Mild, Wild, Mild, Wild. Use seeded randomness for assignments, decisions and ties.

## Architecture

```text
src/magical_athlete/
  engine/          # race state, turn scheduling, movement, event resolution
  racers/          # ability implementations and registry
  boards/          # validated board definitions and loader
  game/            # fixed racer assignment, race sequence, scoring
  strategies/      # optional ability, prediction and target decisions
  simulation/      # seeded batch execution and aggregation
  reporting/       # console views, full log writer, summaries
  cli.py           # command-line entry point
tests/             # unit, interaction, replay and integration tests
```

Use a small standard-library core with dataclasses, enums, random, argparse and json. Use unittest or pytest for tests. Add pandas and Matplotlib for optional analysis and charts. Keep the engine independent of terminal input and output.

## Boards

Both boards have Start at 0 and Finish at 30. Corners are at 12 and 15. Mild Mile has no special spaces. On Wild, unlisted spaces are normal.

| Wild space | Effect |
| --- | --- |
| 1 | Gain 1 point |
| 5 | Trip |
| 7 | Move forward 3 |
| 11 | Move forward 1 |
| 13 | Gain 1 point |
| 16 | Move backward 4 |
| 17 | Trip |
| 23 | Move forward 2 |
| 24 | Move backward 2 |
| 26 | Trip |

Each star is worth one point. Arrow movement is a separate move, not a main move. Validate positions and effects when loading board definitions.

## State and movement

A `BoardDefinition` holds the finish, corners and space effects. A `RacerState` holds identity, effective ability, position, trip status, elimination/finish status and ability-specific state. `RaceState` tracks active racers, clockwise order, current turn, finish order, pending actions and the board. `GameState` tracks assigned racers, accumulated points and race number.

Distinguish main moves, additional moves, pushes and warps. Zero-space moves do not trigger movement. Warps do not count as moves or passing. A push can trigger abilities that activate on landing at the destination, as specified for Huge Baby. Track passing and stopping separately. Clamp backward movement at Start and apply finish rules, including Stickler's exact-count restriction.

Resolve simultaneous effects in board-space, current racer, then clockwise racer order. Before-move and roll-specific effects occur at their specified timing. Do not interrupt an action in progress where the rules forbid it. Use an action queue with context to resolve chained effects. Enforce once-per-turn restrictions where the rules require them.

Normally a race ends on the second finish. Handle eliminations and other early endings according to the supplied rules, recording unawarded places. Finishers stop affecting the race unless their ability explicitly says otherwise.

## Timing rulings and safeguards

* Duelist and Baba Yaga: resolve the duel movement and trip the affected racer at its resulting space.
* Huge Baby and Banana: a push triggers landing abilities at the destination. Preserve the distinction between a push and an ordinary move.
* Scoocher and Huge Baby: track every triggered ability name within each turn. If the list exceeds 100 entries, stop that race and log the trigger history. Continue with the remaining races in the game. This is a safety cutoff and may also stop a long finite chain.
* Copy Cat: reevaluate its copied ability after racers have moved and immediate movement effects have resolved. Choose randomly among eligible tied leaders. Do not switch during an action that still needs to resolve.
* Inchworm, Skipper and Lackey: resolve triggered abilities in racer order, with Skipper last. Skipper schedules the next turn.
* Suckerfish: resolve its movement-triggered effects separately from the followed racer's effects. The followed racer finishes first when both cross.
* Rocket Scientist: apply the trip after the full doubled movement and its resulting arrows or additional movement effects resolve.
* Mastermind: cancel the prediction if Mastermind is eliminated. If the predicted racer is eliminated, the prediction remains recorded but cannot succeed.
* Party Animal: resolve multiple triggers in racer order, with the Huge Baby interaction handled as described in the racer rules.

A stopped race has no invented finishing places. Preserve points already earned, including stars, and record the race as stopped. Continue later races and count their points in game totals and statistics. Report stopped races separately so their missing placements do not distort finish-rate denominators.

## Abilities and decisions

Register all eligible racer abilities from `Racers.txt`, excluding Egg and Twin. Give abilities hooks for relevant events such as before a race, before a main move, after a roll, after movement, sharing a space and end of turn. Hooks emit actions through the resolver. Keep ability-specific state separate from common racer state.

Use a `DecisionPolicy` interface to separate optional actions, targets and predictions from mandatory rules.

* Use an optional movement power when the resulting position is farther forward than without it. Use other optional powers when they improve the user's position or push another racer backward. Otherwise decline.
* Choose the target that gives the user the greatest forward position. Where the benefit is pushing another racer backward, use the general optional-power rule.
* Reroll on 3 or lower when permitted. Make the threshold configurable per racer and apply it to successive rerolls within the permitted limit.
* Genius always predicts 1. Mastermind chooses a racer at random.
* Copy Cat chooses randomly among tied eligible leaders.
* Break ties randomly using the seeded generator.

Log available choices, the selected choice and policy identifier. Rankings depend on these policies and the opponent distribution.

## Scoring and game progression

Assign distinct racers randomly at game start. Reset race-local state between races, retaining game scores. Do not redraft or reselect racers.

| Race | First-place trophy | Second-place rosette |
| --- | --- | --- |
| 1 | 3 | 1 |
| 2 | 4 | 2 |
| 3 | 4 | 2 |
| 4 | 5 | 3 |

The repeated values for races 2 and 3 are intentional. Add star points and any ability-specific points to game totals. The highest total wins; tied players share victory. Award points from subsequent races even when an earlier race stopped at the trigger limit.

## Logging and console behavior

Every simulation writes a full chronological log regardless of console mode. Generate structured events once and route them independently to a full file sink and the console renderer.

| Mode | Console output | Pause |
| --- | --- | --- |
| Full | All results, rolls, decisions, movements and effects | Enter before the next turn |
| Verbose | Same detail as Full | Enter before the next game |
| Short | Each game result, racers and placements | Enter before the next game |
| Fast | One line per game with its result | None |
| None | Final aggregate results only | None |

All modes print the final aggregate summary. A game contains four races in game mode and one race in race-only mode. Full mode pauses at turn boundaries, including before the first turn of a following game. Verbose and Short pause only when another game remains. Keep prompts in the console controller with an injectable input function. On EOF or interruption, stop cleanly, flush the log and mark the run incomplete. Noninteractive modes never request input.

Use one UTF-8 JSON Lines log per batch, with a unique run identifier in the filename under a configurable `logs/` directory. Events include run ID, game and race index, turn, sequence number, event type, actor, relevant state before/after and details. Record configuration, board version, seed, policy versions, dice results, decisions, triggers, movement type, placements, points and run completion status. Stream events to disk. Surface write failures and stop the run if full logging fails.

## Reproducibility and analysis

Inject a seeded random generator. Derive and record a stable seed for each game from the batch seed and game index so games can be replayed independently. Record engine version and board definitions or their hashes alongside configuration. Replay should reproduce decisions and results under the same versions.

Aggregate first-place rate, top-two rate, mean points, sample count and uncertainty intervals by racer, board, race size and policy. Track game points separately from race placements. Balance opponent selection and starting positions for fair comparisons. Track stopped and invalid races separately, including any points actually earned. Exclude unresolved placements from placement-rate denominators and report those exclusions. Compare policies and report sample sizes.

## Interface

Proposed commands, once implemented

```text
magical-athlete simulate --mode short --games 10 --seed 42
magical-athlete simulate --mode none --games 10000 --seed 42
magical-athlete simulate --format race --board mild-mile --mode full --seed 42
```

Expose game/race format, game count, seed, board sequence, racer pool, race size, policy and log directory. Validate combinations before starting, including enough distinct eligible racers for the player count. Show the log path and final aggregate results. Default to a small interactive run.

## Validation and delivery

1. Implement board loading, basic dice and movement, turn scheduling and a plain racer on a test board. Test boundaries, arrows, trips and stars.
2. Implement the event resolver and abilities incrementally. Write focused tests for every eligible racer and interaction tests for the timing rulings, rerolls, finish ordering and eliminations. Use deterministic dice sequences.
3. Implement full logging and console renderers. Test all five modes against identical seeds, assert identical outcomes and full event content, and verify pause counts and no prompts in Fast or None.
4. Add fixed-racer games, scoring, batch aggregation and replay. Test race resets, distinct assignments, and continuation and scoring after a stopped race.
5. Benchmark representative batches and optimize after profiling. Review traces against worked examples from the rules.

