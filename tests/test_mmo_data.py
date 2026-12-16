import struct

import pytest

from pla_rng.mmo_data import (
    AREA_NAMES,
    MMO_AREA_SIZE,
    MMO_BLOCK_SIZE,
    MMO_SPAWNER_SIZE,
    parse_mmo_block,
)


def test_parse_mmo_block_reads_area_and_spawner_parameters():
    data = bytearray(MMO_BLOCK_SIZE)
    area_hash = next(iter(AREA_NAMES))
    struct.pack_into("<Q", data, 0, area_hash)
    data[8] = 1

    spawner_offset = 0x10
    struct.pack_into("<fff", data, spawner_offset, 1.5, 2.5, 3.5)
    data[spawner_offset + 0x10] = 2
    struct.pack_into("<H", data, spawner_offset + 0x14, 25)
    struct.pack_into("<H", data, spawner_offset + 0x18, 1)
    struct.pack_into(
        "<QQQQ", data, spawner_offset + 0x38, 0x1234, 0x5678, 0x9ABC, 0xDEF0
    )
    struct.pack_into("<Q", data, spawner_offset + 0x58, 0x1122334455667788)
    data[spawner_offset + 0x60] = 4
    struct.pack_into("<I", data, spawner_offset + 0x64, 3)
    struct.pack_into("<Q", data, spawner_offset + 0x68, 0xAABBCCDD)
    data[spawner_offset + 0x74] = 2

    areas = parse_mmo_block(bytes(data))

    assert len(areas) == 5
    assert areas[0].name == AREA_NAMES[area_hash]
    assert areas[0].active
    spawner = areas[0].spawners[0]
    assert spawner.position == (1.5, 2.5, 3.5)
    assert (spawner.display_species, spawner.display_form) == (25, 1)
    assert spawner.base_table == 0x1234
    assert spawner.bonus_table == 0x5678
    assert spawner.group_seed == 0x1122334455667788
    assert (spawner.base_count, spawner.bonus_count, spawner.spawned_count) == (
        4,
        2,
        3,
    )
    assert spawner.has_base_table
    assert spawner.has_bonus_table
    assert areas[1].name == "Empty area"


@pytest.mark.parametrize("size", [0, MMO_BLOCK_SIZE - 1, MMO_BLOCK_SIZE + 1])
def test_parse_mmo_block_rejects_incorrect_sizes(size):
    with pytest.raises(ValueError, match="exactly"):
        parse_mmo_block(bytes(size))


def test_mmo_structure_sizes_match_five_area_layout():
    assert MMO_BLOCK_SIZE == 5 * MMO_AREA_SIZE
    assert MMO_AREA_SIZE >= 0x10 + 20 * MMO_SPAWNER_SIZE
