from pla_rng.generation import generate_from_seed
from pla_rng.rng import Xoroshiro128Plus
import pytest


def test_xoroshiro_seed_sequence():
    rng = Xoroshiro128Plus(0)
    assert rng.next() == 0x82A2B175229D6A5B


def test_fixed_seed_generation_is_deterministic():
    first = generate_from_seed(0, rolls=1, guaranteed_ivs=3)
    second = generate_from_seed(0, rolls=1, guaranteed_ivs=3)
    assert first == second
    assert len(first.ivs) == 6


@pytest.mark.parametrize(
    "kwargs",
    [{"rolls": 0}, {"guaranteed_ivs": -1}, {"guaranteed_ivs": 7}],
)
def test_fixed_seed_generation_rejects_invalid_generation_options(kwargs):
    with pytest.raises(ValueError):
        generate_from_seed(0, **kwargs)
