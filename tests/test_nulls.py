import unittest

from scripts.nulls import (
    bigram_markov,
    grille_generate,
    self_citation,
    shuffle_glyphs_within_words,
    shuffle_words,
    unigram_random,
)


TOKENS = ["daiin", "chol", "shol", "qokaiin", "otol", "daiin", "chol", "shol"]


class CountingTokens:
    def __init__(self, items):
        self._items = items
        self.reads = 0

    def __len__(self):
        return len(self._items)

    def __getitem__(self, index):
        self.reads += 1
        if self.reads > 500:
            raise AssertionError("grille_generate read too many cells")
        return self._items[index]


class NullTests(unittest.TestCase):
    def test_shuffle_words_is_permutation_and_deterministic(self):
        a = shuffle_words(TOKENS, seed=1)
        b = shuffle_words(TOKENS, seed=1)
        c = shuffle_words(TOKENS, seed=2)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual(sorted(a), sorted(TOKENS))

    def test_shuffle_glyphs_preserves_lengths(self):
        out = shuffle_glyphs_within_words(TOKENS, seed=1)
        self.assertEqual([len(x) for x in out], [len(x) for x in TOKENS])

    def test_unigram_membership(self):
        out = unigram_random(TOKENS, seed=1, n=20)
        self.assertEqual(len(out), 20)
        self.assertTrue(set(out).issubset(set(TOKENS)))

    def test_bigram_and_self_citation_lengths(self):
        self.assertEqual(len(bigram_markov(TOKENS, seed=1, n=20)), 20)
        out = self_citation(TOKENS, seed=1)
        self.assertEqual(len(out), len(TOKENS))

    def test_grille_length(self):
        self.assertEqual(len(grille_generate(TOKENS, seed=1, n=20)), 20)

    def test_grille_generate_does_not_materialize_full_grid(self):
        tokens = CountingTokens(TOKENS * 50)
        output = grille_generate(tokens, seed=1, n=20)
        self.assertEqual(len(output), 20)
        self.assertLess(tokens.reads, 500)
