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


@dataclass(frozen=True)
class EncounterSlot:
    species: int
    form: int
    weight: float
    is_alpha: bool


class EncounterCatalog:
    def __init__(
        self,
        table_names: dict[int, str],
        table_slots: dict[int, tuple[EncounterSlot, ...]],
        species_names: dict[str, tuple[str, ...]],
    ):
        self._table_names = table_names
        self._table_slots = table_slots
        self._species_names = species_names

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
        return cls(table_names, table_slots, species_names)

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
