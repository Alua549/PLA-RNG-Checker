from dataclasses import dataclass

from .rng import MASK32, Xoroshiro128Plus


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
