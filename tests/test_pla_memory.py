import pytest

from pla_rng.pla_memory import (
    SPAWN_GROUP_LIST_DATA_OFFSET,
    SPAWN_GROUP_COUNT_OFFSET,
    SPAWN_GROUP_SEED_OFFSET,
    SPAWN_GROUP_SIZE,
    SPAWN_GROUP_LIST_OFFSET,
    SPAWN_PAIR_SIZE,
    SPAWN_SEED_OFFSET,
    SPAWN_SINGLETON_OFFSET,
    read_spawn_group_seeds,
)


class FakeMemory:
    def __init__(self):
        self.values = {}

    def read_u64(self, address):
        return self.values[address]

    def read_u32(self, address):
        return self.values[address]

    def read_bytes(self, address, size):
        raise NotImplementedError


def test_read_spawn_group_seeds_resolves_plausible_pointer_chain():
    reader = FakeMemory()
    main_base = 0x10000000
    singleton = 0x20000000
    group_list = 0x30000000
    group_index = 2
    group = group_list + SPAWN_GROUP_LIST_DATA_OFFSET + group_index * SPAWN_GROUP_SIZE

    reader.values[main_base + SPAWN_SINGLETON_OFFSET] = singleton
    reader.values[singleton + SPAWN_GROUP_LIST_OFFSET] = group_list
    reader.values[group_list + SPAWN_GROUP_COUNT_OFFSET] = 4 * SPAWN_GROUP_SIZE
    reader.values[group + SPAWN_GROUP_SEED_OFFSET] = 0x1122334455667788
    for pair_index in range(8):
        pair = group + pair_index * SPAWN_PAIR_SIZE
        reader.values[pair + SPAWN_SEED_OFFSET] = pair_index + 1
        reader.values[pair + 0x38 + SPAWN_SEED_OFFSET] = pair_index + 101

    result = read_spawn_group_seeds(reader, main_base, group_index)

    assert result.group_seed == 0x1122334455667788
    assert result.spawn_pair_seeds[0] == (1, 101)
    assert result.spawn_pair_seeds[-1] == (8, 108)


@pytest.mark.parametrize("base,group", [(0, 0x1000), (0x1000, -1), (0x1000, 512)])
def test_read_spawn_group_seeds_rejects_invalid_inputs(base, group):
    with pytest.raises(ValueError):
        read_spawn_group_seeds(FakeMemory(), base, group)


def test_read_spawn_group_seeds_rejects_group_not_in_current_map():
    reader = FakeMemory()
    main_base = 0x10000000
    singleton = 0x20000000
    group_list = 0x30000000
    reader.values[main_base + SPAWN_SINGLETON_OFFSET] = singleton
    reader.values[singleton + SPAWN_GROUP_LIST_OFFSET] = group_list
    reader.values[group_list + SPAWN_GROUP_COUNT_OFFSET] = SPAWN_GROUP_SIZE

    with pytest.raises(ValueError, match="not present"):
        read_spawn_group_seeds(reader, main_base, 1)
