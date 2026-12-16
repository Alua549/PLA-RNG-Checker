from dataclasses import dataclass

from .memory import MemoryReader

SPAWN_SINGLETON_OFFSET = 0x42A6EE0
SPAWN_GROUP_LIST_OFFSET = 0x330
SPAWN_GROUP_COUNT_OFFSET = 0x18
SPAWN_GROUP_LIST_DATA_OFFSET = 0x70
SPAWN_GROUP_SIZE = 0x440
SPAWN_GROUP_SEED_OFFSET = 0x408
SPAWN_PAIR_SIZE = 0x80
SPAWN_DATA_SIZE = 0x38
SPAWN_SEED_OFFSET = 0x20
SPAWN_PAIR_COUNT = 8
MAX_SPAWN_GROUPS = 512


@dataclass(frozen=True)
class SpawnGroupSeeds:
    group_index: int
    group_seed: int
    spawn_pair_seeds: tuple[tuple[int, int], ...]


def read_spawn_group_seeds(
    reader: MemoryReader,
    main_nso_base: int,
    group_index: int,
) -> SpawnGroupSeeds:
    if not 0 <= group_index < MAX_SPAWN_GROUPS:
        raise ValueError(f"group index must be between 0 and {MAX_SPAWN_GROUPS - 1}")
    if main_nso_base <= 0:
        raise ValueError("main NSO base must be a positive address")

    singleton = reader.read_u64(main_nso_base + SPAWN_SINGLETON_OFFSET)
    if singleton == 0:
        raise RuntimeError("PLA SpawnSingleton pointer is null")

    group_list = reader.read_u64(singleton + SPAWN_GROUP_LIST_OFFSET)
    if group_list == 0:
        raise RuntimeError("PLA spawn group list pointer is null")

    group_count_bytes = reader.read_u32(group_list + SPAWN_GROUP_COUNT_OFFSET)
    group_count = min(group_count_bytes // SPAWN_GROUP_SIZE, MAX_SPAWN_GROUPS)
    if group_index >= group_count:
        raise ValueError(
            f"spawn group {group_index} is not present; PLA reports {group_count} groups"
        )

    group = group_list + SPAWN_GROUP_LIST_DATA_OFFSET + group_index * SPAWN_GROUP_SIZE
    group_seed = reader.read_u64(group + SPAWN_GROUP_SEED_OFFSET)
    pair_seeds = []

    for pair_index in range(SPAWN_PAIR_COUNT):
        pair = group + pair_index * SPAWN_PAIR_SIZE
        first_seed = reader.read_u64(pair + SPAWN_SEED_OFFSET)
        second_seed = reader.read_u64(
            pair + SPAWN_DATA_SIZE + SPAWN_SEED_OFFSET
        )
        pair_seeds.append((first_seed, second_seed))

    return SpawnGroupSeeds(group_index, group_seed, tuple(pair_seeds))
