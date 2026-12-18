from pla_rng.generation import (
    XOROSHIRO_DEFAULT_STATE,
    generate_from_seed,
    preview_spawn_from_generator_seed,
)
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


def test_spawn_preview_recovers_group_and_pokemon_seeds():
    group_seed = 0x123456789ABCDEF0
    group_rng = Xoroshiro128Plus(group_seed)
    generator_seed = group_rng.next()
    preview = preview_spawn_from_generator_seed(generator_seed)
    fixed_rng = Xoroshiro128Plus(generator_seed)
    fixed_rng.next()

    assert preview.group_seed == group_seed
    assert preview.generator_seed == generator_seed
    assert preview.pokemon_seed == fixed_rng.next()
    assert generator_seed == (group_seed + XOROSHIRO_DEFAULT_STATE) & ((1 << 64) - 1)


def test_spawn_preview_exposes_encounter_slot_roll():
    group_seed = 0x123456789ABCDEF0
    generator_seed = Xoroshiro128Plus(group_seed).next()
    rng = Xoroshiro128Plus(generator_seed)

    preview = preview_spawn_from_generator_seed(generator_seed)

    assert preview.slot_roll == rng.next() / 2**64
    assert preview.pokemon_seed == rng.next()
