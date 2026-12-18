import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ENCOUNTER_SLOT_FIELD_COUNT = 70

_TABLE_HEADER = re.compile(
    r'^\s*(?:"([^"]+)"|(0x[0-9a-fA-F]{16}))\s+\(Lv\.'
)
_WEIGHT_LINE = re.compile(r"^\s*-\s*[\d.]+%\s*$")
_AREA_SPAWNER = re.compile(
    r'Spawner @ "([^"]+)"_[0-9a-fA-F]{16}.*?@\s*'
    r"\(([-+\d.eE]+),\s*([-+\d.eE]+),\s*([-+\d.eE]+)\)"
)
_AREA_SLOT_WEIGHT = re.compile(r"^\s*-\s*([\d.]+)%\s*$")
_AREA_CONTEXT = re.compile(r"^\s*([^/\r\n]+)/([^\r\n:]+):\s*$")
_PERFECT_IVS = re.compile(r"\bPerfectIvs=(\d+)\b")
AREA_DUMP_CODES = {
    "Obsidian Fieldlands": "01",
    "Crimson Mirelands": "02",
    "Cobalt Coastlands": "03",
    "Coronet Highlands": "04",
    "Alabaster Icelands": "05",
}
AREA_SPAWNER_MATCH_DISTANCE = 25.0
AREA_SPAWNER_AMBIGUITY_MARGIN = 2.0


@dataclass(frozen=True)
class EncounterSlot:
    species: int
    form: int
    weight: float
    is_alpha: bool


@dataclass(frozen=True)
class EncounterOutcome:
    species: str
    is_alpha: bool
    guaranteed_ivs: int
    contexts: tuple[str, ...]


@dataclass(frozen=True)
class AreaSpawner:
    table_name: str
    position: tuple[float, float, float]


class EncounterCatalog:
    def __init__(
        self,
        table_names: dict[int, str],
        table_slots: dict[int, tuple[EncounterSlot, ...]],
        species_names: dict[str, tuple[str, ...]],
        dump_directory: Path,
    ):
        self._table_names = table_names
        self._table_slots = table_slots
        self._species_names = species_names
        self._dump_directory = dump_directory
        self._area_cache = {}

    @classmethod
    def load(cls, dump_directory: str | Path) -> "EncounterCatalog":
        directory = Path(dump_directory)
        encounters_path = directory / "allEncounters.csv"
        report_path = directory / "Encounters_All.txt"
        missing = [
            path.name for path in (encounters_path, report_path) if not path.is_file()
        ]
        if missing:
            raise ValueError(
                "Dump folder must contain " + " and ".join(missing)
            )

        table_names: dict[int, str] = {}
        slot_variants: dict[int, set[tuple[EncounterSlot, ...]]] = defaultdict(set)
        with encounters_path.open(encoding="utf-8-sig", newline="") as file:
            rows = csv.DictReader(file, delimiter="\t")
            required_columns = {"TableID", "TableName", "Table"}
            if rows.fieldnames is None or not required_columns.issubset(rows.fieldnames):
                raise ValueError(
                    "allEncounters.csv is missing TableID, TableName, or Table columns"
                )
            for row in rows:
                try:
                    table_id = int(row["TableID"], 16)
                    slots = cls._parse_slots(row["Table"])
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Invalid encounter table row for ID {row.get('TableID', '')!r}"
                    ) from error
                table_names.setdefault(table_id, row["TableName"])
                slot_variants[table_id].add(slots)

        table_slots = {}
        for table_id, variants in slot_variants.items():
            if len(variants) == 1:
                table_slots[table_id] = next(iter(variants))

        species_names = cls._parse_species_names(report_path)
        return cls(table_names, table_slots, species_names, directory)

    def resolve_area_spawn(
        self,
        area_name: str,
        position: tuple[float, float, float],
        slot_roll: float,
    ) -> tuple[str, tuple[EncounterOutcome, ...]] | None:
        if not 0.0 <= slot_roll < 1.0:
            raise ValueError("slot roll must be in the range [0, 1)")
        area_code = AREA_DUMP_CODES.get(area_name)
        if area_code is None:
            raise ValueError(f"Unknown Hisui area: {area_name}")

        spawners, tables = self._load_area_report(area_code)
        nearest = [
            (
                (
                    (position[0] - spawner.position[0]) ** 2
                    + (position[2] - spawner.position[2]) ** 2
                )
                ** 0.5,
                spawner,
            )
            for spawner in spawners
        ]
        nearest.sort(key=lambda item: item[0])
        if not nearest or nearest[0][0] > AREA_SPAWNER_MATCH_DISTANCE:
            return None

        nearest_distance, nearest_spawner = nearest[0]
        for distance, spawner in nearest[1:]:
            if distance - nearest_distance >= AREA_SPAWNER_AMBIGUITY_MARGIN:
                break
            if spawner.table_name != nearest_spawner.table_name:
                return None

        context_slots = tables.get(nearest_spawner.table_name)
        if not context_slots:
            return None

        outcomes: dict[tuple[str, bool, int], list[str]] = defaultdict(list)
        for context, slots in context_slots.items():
            total_weight = sum(slot[0] for slot in slots)
            if total_weight <= 0:
                continue
            target = slot_roll * total_weight
            for weight, species, is_alpha, guaranteed_ivs in slots:
                if target < weight:
                    outcomes[(species, is_alpha, guaranteed_ivs)].append(context)
                    break
                target -= weight

        resolved = tuple(
            EncounterOutcome(species, is_alpha, guaranteed_ivs, tuple(contexts))
            for (species, is_alpha, guaranteed_ivs), contexts in outcomes.items()
        )
        if not resolved:
            return None
        return nearest_spawner.table_name, resolved

    def _load_area_report(self, area_code: str):
        if area_code in self._area_cache:
            return self._area_cache[area_code]

        report_path = self._dump_directory / f"Encounters_ha_area{area_code}.txt"
        if not report_path.is_file():
            raise ValueError(f"Dump folder is missing {report_path.name}")

        spawners = []
        tables: dict[str, dict[str, list[tuple[float, str, bool, int]]]] = {}
        current_table = None
        current_context = None
        with report_path.open(encoding="utf-8-sig") as file:
            for line in file:
                header = _TABLE_HEADER.match(line)
                if header is not None:
                    current_table = (header.group(1) or header.group(2)).casefold()
                    tables.setdefault(current_table, {})
                    current_context = None
                    continue
                if current_table is None:
                    continue

                marker = _AREA_SPAWNER.search(line)
                if marker is not None:
                    spawners.append(
                        AreaSpawner(
                            current_table,
                            (
                                float(marker.group(2)),
                                float(marker.group(3)),
                                float(marker.group(4)),
                            ),
                        )
                    )
                    continue

                context = _AREA_CONTEXT.match(line)
                if context is not None:
                    current_context = (
                        f"{context.group(1).strip()}/{context.group(2).strip()}"
                    )
                    tables[current_table].setdefault(current_context, [])
                    continue

                if current_context is None:
                    continue
                columns = line.lstrip().rstrip("\r\n").split("\t")
                if len(columns) < 2:
                    continue
                weight_match = _AREA_SLOT_WEIGHT.match(columns[0])
                if weight_match is None:
                    continue
                species = columns[1].strip()
                if not species:
                    continue
                attributes = "\t".join(columns[2:])
                iv_match = _PERFECT_IVS.search(attributes)
                tables[current_table][current_context].append(
                    (
                        float(weight_match.group(1)),
                        species,
                        "AlphaLevel=" in attributes or "Oybn=Type1" in attributes,
                        int(iv_match.group(1)) if iv_match else 0,
                    )
                )

        self._area_cache[area_code] = (tuple(spawners), tables)
        return self._area_cache[area_code]

    @staticmethod
    def _parse_slots(serialized_table: str) -> tuple[EncounterSlot, ...]:
        fields = serialized_table.split("|")
        if len(fields) % ENCOUNTER_SLOT_FIELD_COUNT:
            raise ValueError("serialized encounter table has an invalid field count")

        slots = []
        for offset in range(0, len(fields), ENCOUNTER_SLOT_FIELD_COUNT):
            slot = fields[offset : offset + ENCOUNTER_SLOT_FIELD_COUNT]
            slots.append(
                EncounterSlot(
                    species=int(slot[0]),
                    form=int(slot[3]),
                    weight=float(slot[29]),
                    is_alpha=slot[64].lower() == "true"
                    or slot[65].lower() == "true",
                )
            )
        return tuple(slots)

    @staticmethod
    def _parse_species_names(report_path: Path) -> dict[str, tuple[str, ...]]:
        names: dict[str, list[str]] = defaultdict(list)
        current_table = None
        with report_path.open(encoding="utf-8-sig") as file:
            for line in file:
                header = _TABLE_HEADER.match(line)
                if header is not None:
                    current_table = (header.group(1) or header.group(2)).casefold()
                    continue
                if current_table is None:
                    continue

                columns = line.lstrip().rstrip("\r\n").split("\t")
                if len(columns) < 2 or not _WEIGHT_LINE.match(columns[0]):
                    continue
                species = columns[1].strip()
                if not species:
                    continue
                if "AlphaLevel=" in line or "Oybn=Type1" in line:
                    species = f"Alpha {species}"
                if species not in names[current_table]:
                    names[current_table].append(species)

        return {name: tuple(species) for name, species in names.items()}

    def table_species(self, table_id: int) -> tuple[str, ...] | None:
        slots = self._table_slots.get(table_id)
        if slots is None:
            return None

        table_name = self._table_names[table_id].casefold()
        names = self._species_names.get(table_name)
        if names:
            return names

        return tuple(
            self._format_species(slot.species, slot.form, slot.is_alpha)
            for slot in slots
        )

    @staticmethod
    def _format_species(species: int, form: int, is_alpha: bool) -> str:
        result = f"Species #{species}"
        if form:
            result += f" (form {form})"
        if is_alpha:
            result = f"Alpha {result}"
        return result
