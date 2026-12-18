import struct

import pytest

from pla_rng.encounter_data import EncounterCatalog
from pla_rng.mmo_data import (
    AREA_NAMES,
    MMO_AREA_SIZE,
    MMO_BLOCK_SIZE,
    MMO_SPAWNER_SIZE,
    parse_mmo_block,
    read_live_mmo_block,
)


def _serialized_slot(species, form=0, weight=100, is_alpha=False):
    fields = ["0"] * 70
    fields[0] = str(species)
    fields[3] = str(form)
    fields[29] = str(weight)
    fields[64] = "True" if is_alpha else "False"
    return "|".join(fields)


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
    assert spawner.effective_bonus_count == 2
    assert areas[1].name == "Empty area"


def test_effective_bonus_count_is_zero_without_bonus_table():
    data = bytearray(MMO_BLOCK_SIZE)
    spawner_offset = 0x10
    struct.pack_into("<Q", data, spawner_offset + 0x38, 0x1234)
    struct.pack_into("<Q", data, spawner_offset + 0x40, 0xCBF29CE484222645)
    data[spawner_offset + 0x74] = 6

    spawner = parse_mmo_block(data)[0].spawners[0]

    assert spawner.bonus_count == 6
    assert spawner.effective_bonus_count == 0


@pytest.mark.parametrize("size", [0, MMO_BLOCK_SIZE - 1, MMO_BLOCK_SIZE + 1])
def test_parse_mmo_block_rejects_incorrect_sizes(size):
    with pytest.raises(ValueError, match="exactly"):
        parse_mmo_block(bytes(size))


def test_mmo_structure_sizes_match_five_area_layout():
    assert MMO_BLOCK_SIZE == 5 * MMO_AREA_SIZE
    assert MMO_AREA_SIZE >= 0x10 + 20 * MMO_SPAWNER_SIZE


def test_encounter_catalog_resolves_table_ids_to_reported_species(tmp_path):
    table_id = 0x1234
    (tmp_path / "allEncounters.csv").write_text(
        "TableName\tTableID\tTable\n"
        f"eve_ex_01\t{table_id:016X}\t"
        f"{_serialized_slot(25)}|{_serialized_slot(25, weight=2, is_alpha=True)}\n",
        encoding="utf-8",
    )
    (tmp_path / "Encounters_All.txt").write_text(
        '"eve_ex_01" (Lv. 25-25):\n'
        "  Dawn/None:\n"
        "\t- 98.04%\tPikachu\tShinyLock=Never\n"
        "\t- 01.96%\tPikachu\tAlphaLevel=40\n",
        encoding="utf-8",
    )

    catalog = EncounterCatalog.load(tmp_path)

    assert catalog.table_species(table_id) == ("Pikachu", "Alpha Pikachu")


def test_encounter_catalog_rejects_ambiguous_table_variants(tmp_path):
    table_id = 0x1234
    (tmp_path / "allEncounters.csv").write_text(
        "TableName\tTableID\tTable\n"
        f"eve_ex_01\t{table_id:016X}\t{_serialized_slot(25)}\n"
        f"eve_ex_01\t{table_id:016X}\t{_serialized_slot(26)}\n",
        encoding="utf-8",
    )
    (tmp_path / "Encounters_All.txt").write_text(
        '"eve_ex_01" (Lv. 25-25):\n', encoding="utf-8"
    )

    catalog = EncounterCatalog.load(tmp_path)

    assert catalog.table_species(table_id) is None


def test_encounter_catalog_requires_both_dump_files(tmp_path):
    with pytest.raises(ValueError, match="allEncounters.csv and Encounters_All.txt"):
        EncounterCatalog.load(tmp_path)


def test_encounter_catalog_resolves_live_position_and_slot_across_contexts(tmp_path):
    table_id = 0x1234
    (tmp_path / "allEncounters.csv").write_text(
        "TableName\tTableID\tTable\n"
        f"eve_ex_01\t{table_id:016X}\t{_serialized_slot(25)}\n",
        encoding="utf-8",
    )
    (tmp_path / "Encounters_All.txt").write_text(
        '"eve_ex_01" (Lv. 1-10):\n'
        "\t- 50.00%\tPikachu\tPerfectIvs=0\n"
        "\t- 50.00%\tRaichu\tAlphaLevel=40 PerfectIvs=3\n",
        encoding="utf-8",
    )
    (tmp_path / "Encounters_ha_area01.txt").write_text(
        '"eve_ex_01" (Lv. 1-10):\n'
        '\tSpawner @ "s1"_0123456789ABCDEF @ (10, 0, 20)\n'
        "\tDawn/None:\n"
        "\t\t- 50.00%\tPikachu\tPerfectIvs=0\n"
        "\t\t- 50.00%\tRaichu\tAlphaLevel=40 PerfectIvs=3\n"
        "\tNight/None:\n"
        "\t\t- 100.00%\tPikachu\tPerfectIvs=0\n",
        encoding="utf-8",
    )

    catalog = EncounterCatalog.load(tmp_path)
    resolved = catalog.resolve_area_spawn(
        "Obsidian Fieldlands", (11.0, 3.0, 21.0), 0.75
    )
    same_result = catalog.resolve_area_spawn(
        "Obsidian Fieldlands", (11.0, 3.0, 21.0), 0.25
    )

    assert resolved is not None
    table_name, outcomes = resolved
    assert table_name == "eve_ex_01"
    assert {
        (outcome.species, outcome.is_alpha, outcome.guaranteed_ivs)
        for outcome in outcomes
    } == {("Raichu", True, 3), ("Pikachu", False, 0)}
    assert same_result is not None
    assert len(same_result[1]) == 1
    assert same_result[1][0].species == "Pikachu"
    assert same_result[1][0].contexts == ("Dawn/None", "Night/None")


def test_encounter_catalog_leaves_unmatched_live_position_unresolved(tmp_path):
    table_id = 0x1234
    (tmp_path / "allEncounters.csv").write_text(
        "TableName\tTableID\tTable\n"
        f"eve_ex_01\t{table_id:016X}\t{_serialized_slot(25)}\n",
        encoding="utf-8",
    )
    (tmp_path / "Encounters_All.txt").write_text(
        '"eve_ex_01" (Lv. 1-10):\n', encoding="utf-8"
    )
    (tmp_path / "Encounters_ha_area01.txt").write_text(
        '"eve_ex_01" (Lv. 1-10):\n'
        '\tSpawner @ "s1"_0123456789ABCDEF @ (10, 0, 20)\n',
        encoding="utf-8",
    )

    catalog = EncounterCatalog.load(tmp_path)

    assert (
        catalog.resolve_area_spawn("Obsidian Fieldlands", (100.0, 0.0, 100.0), 0.5)
        is None
    )


def test_read_live_mmo_block_follows_pointer_chain_and_reads_block():
    class FakeMemory:
        def __init__(self):
            self.values = {}
            self.reads = []

        def read_u64(self, address):
            return self.values[address]

        def read_bytes(self, address, size):
            self.reads.append((address, size))
            return bytes(size)

    reader = FakeMemory()
    main_base = 0x10000000
    pointers = (0x20000000, 0x30000000, 0x40000000, 0x50000000)
    reader.values[main_base + 0x42BA6B0] = pointers[0]
    reader.values[pointers[0] + 0x2B0] = pointers[1]
    reader.values[pointers[1] + 0x58] = pointers[2]
    reader.values[pointers[2] + 0x18] = pointers[3]

    data = read_live_mmo_block(reader, main_base)

    assert len(data) == MMO_BLOCK_SIZE
    assert reader.reads[0] == (pointers[3] + 0x1B0, 0x400)
    assert reader.reads[-1][0] + reader.reads[-1][1] == (
        pointers[3] + 0x1B0 + MMO_BLOCK_SIZE
    )


def test_read_live_mmo_block_rejects_null_pointer():
    class FakeMemory:
        def read_u64(self, address):
            return 0

        def read_bytes(self, address, size):
            raise AssertionError("should not read through a null pointer")

    with pytest.raises(RuntimeError, match="singleton pointer is null"):
        read_live_mmo_block(FakeMemory(), 0x10000000)

    with pytest.raises(ValueError, match="main NSO base"):
        read_live_mmo_block(FakeMemory(), 0)
