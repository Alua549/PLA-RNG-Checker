import struct
from dataclasses import dataclass

from .memory import MemoryReader

MMO_SPAWNER_SIZE = 0x90
MMO_AREA_SIZE = 0xB80
MMO_AREA_COUNT = 5
MMO_SPAWNERS_PER_AREA = 20
MMO_BLOCK_SIZE = 0x3980
MMO_EMPTY_AREA_HASH = 0xCBF29CE484222645
MMO_SINGLETON_OFFSET = 0x42BA6B0
MMO_POINTER_OFFSETS = (0x2B0, 0x58, 0x18)
MMO_BLOCK_OFFSET = 0x1B0
MMO_READ_CHUNK_SIZE = 0x400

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

    @property
    def effective_bonus_count(self) -> int:
        return self.bonus_count if self.has_bonus_table else 0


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


def read_live_mmo_block(reader: MemoryReader, main_nso_base: int) -> bytes:
    if main_nso_base <= 0:
        raise ValueError("main NSO base must be a positive address")

    pointer = reader.read_u64(main_nso_base + MMO_SINGLETON_OFFSET)
    if pointer == 0:
        raise RuntimeError("PLA MMO singleton pointer is null")

    for offset in MMO_POINTER_OFFSETS:
        pointer = reader.read_u64(pointer + offset)
        if pointer == 0:
            raise RuntimeError("PLA MMO data pointer is null")

    block_address = pointer + MMO_BLOCK_OFFSET
    data = bytearray()
    for offset in range(0, MMO_BLOCK_SIZE, MMO_READ_CHUNK_SIZE):
        size = min(MMO_READ_CHUNK_SIZE, MMO_BLOCK_SIZE - offset)
        data.extend(reader.read_bytes(block_address + offset, size))
    return bytes(data)
