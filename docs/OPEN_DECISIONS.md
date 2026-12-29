# Open decisions worksheet

Fill in the sections below. Leave unknown items blank or mark them `Unknown`. Add references to rulebook pages, component photos or official rulings where available.

## 1. Board layouts

Record each space from Start to Finish. Use `normal`, `arrow +N`, `arrow -N`, `trip` or `star` for effects. Add rows as needed and note any other effects.

### Mild Mile

- Start position: 0
- Finish position: 30
- Corner positions, if relevant: 12, 15

| Space | Effect | Notes |
| --- | --- | --- |
| | | |

### Wild

- Start position: 0
- Finish position: 30
- Corner positions, if relevant: 12, 15

| Space | Effect | Notes |
| --- | --- | --- |
| 1 | Gain 1 point | |
| 5 | Trip | | |
| 7 | 3 Forward | | 
| 11 | 1 Forward | | 
| 13 | Gain 1 point | | 
| 16 | 4 Backwards | | 
| 17 | Trip | | 
| 23 | 2 Forward | | 
| 24 | 2 Backwards | | 
| 26 | Trip | | 

- Source for layouts:

## 2. Two-player rules

The 2 Player version of the game will not be simulated

## 3. Scoring chips

| Race | First-place trophy value | Second-place rosette value | Notes |
| --- | --- | --- | --- |
| 1 | 3 | 1 |  |
| 2 | 4 | 2 |  |
| 3 | 4 | 2 |  |
| 4 | 5 | 3 |  |

- Star value (rules currently say 1 point):
- Chip stack order and any exceptions:
- Source:

## 4. Baseline decision strategies

Describe the behavior the simulator should use when a player has a choice. Write `Use recommended baseline` for any item you want the developer to decide.

In a game, each player gets assigned a Racer at random (no duplicates in a Game), and that Player uses that same Racer for all 4 races in the game.

Optional movement power should be used if the resulting space the users ends is higher than the space if they would not use it.

If possible, dice are rerolled on a 3 or lower. But, make this a configurable constant for each Racer. 

When targetting, choose the target with which the user goes forward the most.

The Genius always guesses 1, the mastermind picks a racer at random.

Copy Cat picks a leading Racer at random if needed. Egg and Twin do not need to be included in the simulation.

Optional power are used if the user ends further than they otherwise would, or cause another Racer to end up further back than otherwise. 

In the case of ties, decide a winner at random

- Draft picks:
- Choosing a racer for each race:
- Optional movement powers (Alchemist, Rocket Scientist, Legs):
- Rerolls (Magician, Dicemonger):
- Targets and swaps (Hypnotist, Flip Flop, Third Wheel):
- Predictions (Genius, Mastermind):
- Copied powers (Copy Cat, Egg, Twin):
- Other optional powers (e.g. Cheerleader, Duelist, Suckerfish):
- Tie-breaking preferences:

## 5. Timing and ambiguous interactions

Add one entry per ambiguity. Include a worked example if possible. The design already follows the timing explicitly described in the supplied rules.

### Duelist + Baba Yaga

Both powers can trigger when they share a space. The rules say the Duelist still trips. How should the trip apply if the duel moves a racer away?

The Racer still moves, but will be Tripped on the new space

### Huge Baby + Banana

The rules give an example where a pushed Banana triggers a trip. Clarify how push displacement interacts with passing effects in other cases.

When a Racer has an ability that triggers upon landing on a space, that ability is also triggered when the Racer is pushed onto a space.

### Scoocher + Huge Baby

The rules say to complete an infinite loop once. How should the loop be identified and stopped if other abilities also trigger?

For each turn, keep track of each ability name that was triggered. If that list is ever longer than 100, stop the Race, note that this happened, and continue with the next Race.

### Copy Cat tied for the lead

Copy Cat chooses a power when leaders are tied and cannot switch during an action. When is a new choice allowed?

The Copy Cat changes its ability (or can pick) every time Racers have moved, and no other Racers need to be moved immediately.

### Inchworm + Skipper + Lackey

The rules give an example with Inchworm and Skipper on a roll of one. How should roll-triggered effects be ordered when other powers also trigger, such as Lackey on a six or during rerolls?

Trigger in order of the Racers, with the exception of the Skipper, which always triggers last.

### Suckerfish + finishing racer

The followed racer finishes before Suckerfish. How should other movement-triggered effects resolve while Suckerfish follows?

Suckerfish movement triggers movement-triggered effect seperately from the followed Racer's movement.

### Rocket Scientist + board effects

Rocket Scientist trips after doubled movement. When does the trip apply if the move lands on an arrow or triggers another movement ability?

The Rocket Scientist at the end of the full movement, so after arrows or other additional effects triggered by his movement. 

### Mastermind + M.O.U.T.H.

What happens to the prediction if the predicted racer or Mastermind is eliminated?

The prediction is stopped if the Mastermind is eliminated.

### Party Animal + simultaneous movement

The rules give an example involving Huge Baby. How should movement and triggers resolve when several racers move onto or through shared spaces?

Multiple triggers are resolved in Racer order, with the exception of the Party Animal & Huge Baby interaction described in the rules.
