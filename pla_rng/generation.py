from dataclasses import dataclass

from .rng import MASK32, Xoroshiro128Plus
from .rng import MASK64

XOROSHIRO_DEFAULT_STATE = 0x82A2B175229D6A5B


@dataclass(frozen=True)
class PokemonData:
    ec: int
    pid: int
    ivs: tuple[int, int, int, int, int, int]
    ability: int
    gender_value: int
    nature: int
    shiny: bool
    square: bool


@dataclass(frozen=True)
class SpawnPreview:
    generator_seed: int
    group_seed: int
    pokemon_seed: int
    slot_roll: float
    pokemon: PokemonData


def preview_spawn_from_generator_seed(
    generator_seed: int,
    rolls: int = 1,
    guaranteed_ivs: int = 0,
    fixed_gender: bool = False,
) -> SpawnPreview:
    group_seed = (generator_seed - XOROSHIRO_DEFAULT_STATE) & MASK64
    group_rng = Xoroshiro128Plus(group_seed)
    if group_rng.next() != generator_seed:
        raise ValueError("generator seed is outside the unsigned 64-bit range")

    group_rng.next()
    fixed_rng = Xoroshiro128Plus(generator_seed)
    slot_roll = fixed_rng.next() / 2**64
    pokemon_seed = fixed_rng.next()
    pokemon = generate_from_seed(
        pokemon_seed,
        rolls=rolls,
        guaranteed_ivs=guaranteed_ivs,
        fixed_gender=fixed_gender,
    )
    return SpawnPreview(generator_seed, group_seed, pokemon_seed, slot_roll, pokemon)


def generate_from_seed(
    seed: int,
    rolls: int = 1,
    guaranteed_ivs: int = 0,
    fixed_gender: bool = False,
) -> PokemonData:
    if rolls < 1:
        raise ValueError("rolls must be at least 1")
    if not 0 <= guaranteed_ivs <= 6:
        raise ValueError("guaranteed_ivs must be between 0 and 6")

    rng = Xoroshiro128Plus(seed)
    ec = rng.next_u32()
    sidtid = rng.next_u32()
    pid = 0
    shiny = False
    square = False

    for _ in range(rolls):
        pid = rng.next_u32()
        shiny_value = (
            (pid >> 16)
            ^ (sidtid >> 16)
            ^ (pid & 0xFFFF)
            ^ (sidtid & 0xFFFF)
        )
        shiny = shiny_value < 0x10
        square = shiny_value == 0
        if shiny:
            break

    ivs = [-1] * 6
    for _ in range(guaranteed_ivs):
        index = rng.rand(6)
        while ivs[index] != -1:
            index = rng.rand(6)
        ivs[index] = 31

    for index in range(6):
        if ivs[index] == -1:
            ivs[index] = rng.rand(32)

    ability = rng.rand(2)
    gender = -1 if fixed_gender else rng.rand(252) + 1
    nature = rng.rand(25)

    return PokemonData(
        ec=ec & MASK32,
        pid=pid & MASK32,
        ivs=tuple(ivs),
        ability=ability,
        gender_value=gender,
        nature=nature,
        shiny=shiny,
        square=square,
    )
