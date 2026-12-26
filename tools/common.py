"""The layer that the history and the game of the player share: goods, special places, traits of the races."""
import goods
import places
import races


def generate(seed=1):
    return goods.generate(seed) | places.generate(seed) | races.generate()
