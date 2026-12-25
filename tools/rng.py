"""Repeatable random choices.

Only random.random() is promised to give the same numbers in every Python version,
so everything here is built on it.
"""
import random
from statistics import NormalDist


class Rng:
    def __init__(self, *key):
        """Each part of the generator has its own key, so a change in one does not disturb the others."""
        self.random = random.Random(":".join(map(str, key))).random

    def chance(self, p):
        return self.random() < p

    def integer(self, low, high):
        """Both ends included."""
        return low + int(self.random() * (high - low + 1))

    def normal(self, mean, deviation):
        return NormalDist(mean, deviation).inv_cdf(self.random())

    def pick(self, items):
        return items[self.integer(0, len(items) - 1)]

    def weighted(self, weights):
        """A key of {key: weight}. Keys with weight 0 are never chosen."""
        weights = {k: w for k, w in weights.items() if w > 0}
        left = self.random() * sum(weights.values())
        for key, w in weights.items():
            left -= w
            if left < 0:
                break
        return key
