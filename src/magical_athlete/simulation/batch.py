"""Seeded game assignment and independently replayable batch execution."""
import hashlib
import math
import random
from functools import lru_cache
from magical_athlete.game.game import play


def derive_seed(seed, index):
    return int.from_bytes(hashlib.sha256(f"{seed}:{index}".encode()).digest()[:8], "big")


@lru_cache(maxsize=32)
def permutation_order(seed, count):
    rng = random.Random(derive_seed(seed, count))
    multiplier = rng.randrange(1, count + 1)
    while math.gcd(multiplier, count) != 1:
        multiplier = multiplier % count + 1
    return multiplier, rng.randrange(count)


def assignment(seed, index, pool, size, balanced=False, exhaustive=False):
    if exhaustive:
        count = math.perm(len(pool), size)
        if not 0 <= index < count:
            raise ValueError("Exhaustive assignment index out of range")
        multiplier, offset = permutation_order(seed, count)
        rank = (multiplier * index + offset) % count
        available = list(pool)
        group = []
        for remaining in range(size, 0, -1):
            block = math.perm(len(available)-1, remaining-1)
            choice, rank = divmod(rank, block)
            group.append(available.pop(choice))
        return group
    if not balanced:
        return random.Random(derive_seed(seed, index)).sample(list(pool), size)
    block, offset = divmod(index, size)
    # Visit every combination once per cycle, with each seat rotated equally.
    # An affine permutation avoids lexicographic runs of similar opponents.
    count = math.comb(len(pool), size)
    cycle, block = divmod(block, count)
    rng = random.Random(derive_seed(seed, cycle))
    multiplier = rng.randrange(1, count + 1)
    while math.gcd(multiplier, count) != 1:
        multiplier = multiplier % count + 1
    rank = (multiplier * block + rng.randrange(count)) % count
    group = []
    start = 0
    for remaining in range(size, 0, -1):
        for i in range(start, len(pool)):
            possibilities = math.comb(len(pool)-i-1, remaining-1)
            if rank < possibilities:
                group.append(pool[i])
                start = i + 1
                break
            rank -= possibilities
    return group[offset:] + group[:offset]


def run_game(seed, index, pool, size, boards, policy, log, stats, balanced=False, exhaustive=False):
    game_seed = derive_seed(seed, index)
    names = assignment(seed, index, pool, size, balanced, exhaustive)
    log.game, log.race = index, None
    log.write("game_start", details=dict(seed=game_seed, racers=names, balanced=balanced,
                                        exhaustive=exhaustive))
    # Separate the race stream from the assignment stream for replay.
    rng = random.Random(game_seed ^ 0xA57E)
    return play(names, boards, rng, policy, log, stats, index)
