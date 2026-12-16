import struct
from dataclasses import dataclass

MMO_SPAWNER_SIZE = 0x90
MMO_AREA_SIZE = 0xB80
MMO_AREA_COUNT = 5
MMO_SPAWNERS_PER_AREA = 20
MMO_BLOCK_SIZE = 0x3980
MMO_EMPTY_AREA_HASH = 0xCBF29CE484222645

AREA_NAMES = {
    0xE3BBEF047A645A1D: "Obsidian Fieldlands",
    0xE3BBEC047A645504: "Crimson Mirelands",
    0xE3BBED047A6456B7: "Cobalt Coastlands",
    0xE3BBEA047A64519E: "Coronet Highlands",
    0xE3BBEB047A645351: "Alabaster Icelands",
}


@dataclass(frozen=True)
class MMOSpawner:
    index: int
    position: tuple[float, float, float]
    status: int
    display_species: int
    display_form: int
    base_table: int
    bonus_table: int
    aguav_seed: int
    count_seed: int
    group_seed: int
    base_count: int
    spawned_count: int
    spawner_name: int
    bonus_count: int

    @property
    def has_base_table(self) -> bool:
        return self.base_table not in (0, MMO_EMPTY_AREA_HASH)

    @property
    def has_bonus_table(self) -> bool:
        return self.bonus_table not in (0, MMO_EMPTY_AREA_HASH)


@dataclass(frozen=True)
class MMOArea:
    area_hash: int
    active: bool
    spawners: tuple[MMOSpawner, ...]

    @property
    def name(self) -> str:
        if self.area_hash in (0, MMO_EMPTY_AREA_HASH):
            return "Empty area"
        return AREA_NAMES.get(self.area_hash, f"Unknown area (0x{self.area_hash:016X})")


def parse_mmo_block(data: bytes) -> tuple[MMOArea, ...]:
    if len(data) != MMO_BLOCK_SIZE:
        raise ValueError(
            f"MMO block must be exactly {MMO_BLOCK_SIZE:#x} bytes; got {len(data):#x}"
        )

    areas = []
    for area_index in range(MMO_AREA_COUNT):
        area_offset = area_index * MMO_AREA_SIZE
        area_hash = struct.unpack_from("<Q", data, area_offset)[0]
        active = data[area_offset + 0x8] == 1
        spawners = []

        for spawner_index in range(MMO_SPAWNERS_PER_AREA):
            offset = area_offset + 0x10 + spawner_index * MMO_SPAWNER_SIZE
            spawners.append(
                MMOSpawner(
                    index=spawner_index,
                    position=struct.unpack_from("<fff", data, offset),
                    status=data[offset + 0x10],
                    display_species=struct.unpack_from("<H", data, offset + 0x14)[0],
                    display_form=struct.unpack_from("<H", data, offset + 0x18)[0],
                    base_table=struct.unpack_from("<Q", data, offset + 0x38)[0],
                    bonus_table=struct.unpack_from("<Q", data, offset + 0x40)[0],
                    aguav_seed=struct.unpack_from("<Q", data, offset + 0x48)[0],
                    count_seed=struct.unpack_from("<Q", data, offset + 0x50)[0],
                    group_seed=struct.unpack_from("<Q", data, offset + 0x58)[0],
                    base_count=data[offset + 0x60],
                    spawned_count=struct.unpack_from("<I", data, offset + 0x64)[0],
                    spawner_name=struct.unpack_from("<Q", data, offset + 0x68)[0],
                    bonus_count=data[offset + 0x74],
                )
            )

        areas.append(MMOArea(area_hash, active, tuple(spawners)))

    return tuple(areas)
