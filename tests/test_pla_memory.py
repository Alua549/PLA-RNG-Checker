import struct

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
    read_live_spawn_groups,
    read_spawn_group_seeds,
)


class FakeMemory:
    def __init__(self):
        self.values = {}
        self.blocks = {}

    def read_u64(self, address):
        return self.values[address]

    def read_u32(self, address):
        return self.values[address]

    def read_bytes(self, address, size):
        return self.blocks[address][:size]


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


def test_read_live_spawn_groups_returns_active_spawns_and_stops_at_first_empty():
    reader = FakeMemory()
    main_base = 0x10000000
    singleton = 0x20000000
    group_list = 0x30000000
    group_address = group_list + SPAWN_GROUP_LIST_DATA_OFFSET
    reader.values[main_base + SPAWN_SINGLETON_OFFSET] = singleton
    reader.values[singleton + SPAWN_GROUP_LIST_OFFSET] = group_list
    reader.values[group_list + SPAWN_GROUP_COUNT_OFFSET] = 3 * SPAWN_GROUP_SIZE

    active_group = bytearray(SPAWN_GROUP_SIZE)
    for pair_index in range(8):
        pair = pair_index * SPAWN_PAIR_SIZE
        active_group[pair + 0x0B] = 1
        active_group[pair + 0x38 + 0x0B] = 1
    active_group[0x0B] = 0
    active_group[0x38 + 0x0B] = 0
    active_group[0x20:0x28] = (0x1234).to_bytes(8, "little")
    active_group[0x58:0x60] = (0x5678).to_bytes(8, "little")
    active_group[SPAWN_PAIR_SIZE + 0x0B] = 0
    unpositioned_seed_offset = SPAWN_PAIR_SIZE + SPAWN_SEED_OFFSET
    active_group[unpositioned_seed_offset : unpositioned_seed_offset + 8] = (
        0x9ABC
    ).to_bytes(8, "little")
    active_group[0:12] = struct.pack("<fff", 1.0, 2.0, 3.0)
    active_group[0x38:0x44] = struct.pack("<fff", 4.0, 5.0, 6.0)
    active_group[0x408:0x410] = (0x9ABC).to_bytes(8, "little")

    inactive_group = bytearray(SPAWN_GROUP_SIZE)
    for pair_index in range(8):
        inactive_group[pair_index * SPAWN_PAIR_SIZE + 0x0B] = 1
        inactive_group[pair_index * SPAWN_PAIR_SIZE + 0x38 + 0x0B] = 1

    reader.blocks[group_address] = bytes(active_group)
    reader.blocks[group_address + SPAWN_GROUP_SIZE] = bytes(inactive_group)

    groups = read_live_spawn_groups(reader, main_base)

    assert len(groups) == 1
    assert groups[0].group_seed == 0x9ABC
    assert groups[0].unpositioned_spawn_count == 1
    assert [
        (spawn.pair_index, spawn.member_index, spawn.generator_seed, spawn.position)
        for spawn in groups[0].spawns
    ] == [
        (0, 0, 0x1234, (1.0, 2.0, 3.0)),
        (0, 1, 0x5678, (4.0, 5.0, 6.0)),
    ]
