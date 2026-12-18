from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence


def shuffle_words(tokens: Sequence[str], seed: int) -> list[str]:
    """Return a seeded permutation of ``tokens``."""
    output = list(tokens)
    random.Random(seed).shuffle(output)
    return output


def shuffle_glyphs_within_words(tokens: Sequence[str], seed: int) -> list[str]:
    """Shuffle glyphs inside each word, preserving word lengths."""
    rng = random.Random(seed)
    output: list[str] = []
    for token in tokens:
        chars = list(token)
        rng.shuffle(chars)
        output.append("".join(chars))
    return output


def unigram_random(
    tokens: Sequence[str], seed: int, n: int | None = None
) -> list[str]:
    """Sample tokens independently from their empirical unigram distribution."""
    if not tokens:
        return []
    count = len(tokens) if n is None else n
    if count <= 0:
        return []
    rng = random.Random(seed)
    frequencies = Counter(tokens)
    population = list(frequencies)
    weights = [frequencies[token] for token in population]
    return rng.choices(population, weights=weights, k=count)


def bigram_markov(
    tokens: Sequence[str], seed: int, n: int | None = None
) -> list[str]:
    """Generate tokens from a first-order token Markov chain with fallback."""
    if not tokens:
        return []
    count = len(tokens) if n is None else n
    if count <= 0:
        return []
    rng = random.Random(seed)
    frequencies = Counter(tokens)
    population = list(frequencies)
    weights = [frequencies[token] for token in population]

    bigrams: dict[str, Counter[str]] = {}
    for left, right in zip(tokens, tokens[1:]):
        bigrams.setdefault(left, Counter())[right] += 1

    current = rng.choices(population, weights=weights, k=1)[0]
    output = [current]
    while len(output) < count:
        next_counts = bigrams.get(current)
        if next_counts:
            next_population = list(next_counts)
            next_weights = [next_counts[token] for token in next_population]
            current = rng.choices(
                next_population, weights=next_weights, k=1
            )[0]
        else:
            current = rng.choices(population, weights=weights, k=1)[0]
        output.append(current)
    return output


def self_citation(
    tokens: Sequence[str],
    seed: int,
    copy_prob: float = 0.7,
    mutate_prob: float = 0.2,
) -> list[str]:
    """Approximate the Timm-Schinner self-citation generator.

    This is an approximation for null comparison, not exact replication.
    """
    if not tokens:
        return []
    rng = random.Random(seed)
    frequencies = Counter(tokens)
    population = list(frequencies)
    weights = [frequencies[token] for token in population]
    alphabet = sorted({char for token in tokens for char in token})

    output: list[str] = []
    for index in range(len(tokens)):
        if index > 0 and rng.random() < copy_prob:
            candidate = output[-1]
        else:
            candidate = rng.choices(population, weights=weights, k=1)[0]
        if candidate and alphabet and rng.random() < mutate_prob:
            chars = list(candidate)
            position = rng.randrange(len(chars))
            chars[position] = rng.choice(alphabet)
            candidate = "".join(chars)
        output.append(candidate)
    return output


def grille_generate(
    tokens: Sequence[str], seed: int, n: int | None = None
) -> list[str]:
    """Approximate a Rugg-style grille generator.

    This is an approximation, not exact replication.
    """
    if not tokens:
        return []
    count = len(tokens) if n is None else n
    if count <= 0:
        return []
    rng = random.Random(seed)
    width = max(1, len(tokens))
    grid = [
        [tokens[(row * width + column) % len(tokens)] for column in range(width)]
        for row in range(width)
    ]
    output: list[str] = []
    for index in range(count):
        row = index % width
        column = rng.randrange(width)
        token = grid[row][column]
        if not token:
            output.append("a")
            continue
        syllable_length = rng.randint(1, min(2, len(token)))
        start = rng.randrange(0, len(token) - syllable_length + 1)
        output.append(token[start : start + syllable_length])
    return output
