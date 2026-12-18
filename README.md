# PLA-RNG-Checker

An emulator-assisted RNG checker for Pokémon Legends: Arceus.

The project is designed based on the concept of CitraRNG and includes calculations for MMOs, outbreaks, and spawners, derived from `pla-multi-checker`.

This tool was created with the assistance of GitHub’s AI; therefore, intellectual property rights and acknowledgments belong to the respective parties.

## Supported targets

| Emulator | Status |
| --- | --- |
| Eden | GDB remote reader (`localhost:1234` by default), detects `main.nss` at runtime |
| Ryujinx and forks | Live memory reads are not currently validated; the Windows process address space cannot be assumed to match the game's guest address space |
| Manual seed input | Available |

## Current features

- XOROSHIRO128+ implementation.
- Fixed-seed Pokémon generation.
- Live PLA group and spawn-pair seed reads using verified PLA structure offsets.
- Automatic `main.nss` base detection and live reads via Eden's GDB remote server.
- Experimental read-only Main RNG monitoring via Eden GDB for PLA 1.1.1.
- Group, generator, and fixed Pokémon seed derivation with spawn previews.
- MMO base and bonus encounter-table species display using local dump files.
- A small Tk desktop interface for manual and emulator-assisted seeds.
- Seed and group-spawn sample CLI.

## Area and encounter-data scope

PLA spawner predictions are area- and spawner-specific. The
[`pla-reverse-gui`](https://github.com/lincoln-lm/pla-reverse-gui) reference
indexes encounter and spawner tables for Obsidian Fieldlands, Crimson
Mirelands, Cobalt Coastlands, Seaside Hollow, Coronet Highlands, and Alabaster
Icelands. It distinguishes single, multi, variable-multi, mass-outbreak, and
massive-mass-outbreak spawners; generation also depends on the encounter table
and, for some spawners, time, weather, or outbreak wave.

For ordinary live spawns, select the area manually, load the local
`PLA-Dump-Wild/Dump` folder, and choose the shiny-roll count before reading
spawns through Eden GDB. The checker reads active spawn positions and seeds,
matches each position to a nearby spawner in that area's encounter report, and
uses the generator's slot roll to resolve the species, Alpha status, and
guaranteed IV count. It then displays the resulting EC, PID, IVs, nature, and
shiny status. The dump must include `allEncounters.csv`, `Encounters_All.txt`,
and `Encounters_ha_areaXX.txt` for the selected area.
Active slots whose memory positions are still zero or invalid are skipped and
counted rather than being matched against the origin.

Area selection and shiny rolls are manual. If the nearest spawner is too far
away or ambiguous, the table is not resolved. Time and weather are not read
from memory; when those contexts produce different species or guaranteed IV
counts, the checker displays the possible outcomes rather than claiming one
is current. Treat live position matching and encounter predictions as
experimental until validated against the target game version and emulator.
The Spawners tab's separate fixed-seed generator remains available for manual
seed calculations.

The GUI separates Main RNG, Spawners, MO, and MMO into tabs. The MMO tab can
inspect an exported `mmo.bin` block, showing recognized areas, active status,
and per-spawner table identifiers, seeds, and counts. Load the `Dump` folder
from `PLA-Dump-Wild` to resolve base and bonus encounter-table IDs to their
candidate species. These are table contents, not necessarily the
RNG-selected Pokémon when a table contains multiple species. The MMO tab can
read live data through Eden GDB using an experimental pointer chain, or inspect
an exported block. Validate the live pointer offsets against the game's
version before relying on them. MO remains a placeholder.
Main RNG monitoring follows ParLiAment's PLA 1.1.1 pointer chain and samples
the two Xoroshiro state words through Eden's GDB server. Each sample briefly
pauses the emulator while memory is read, then resumes it; this is experimental
and may not work on other game versions. Advance counts are searched up to
100,000 between samples. MMO live pointer offsets are referenced from
[`pla-multi-checker`](https://github.com/Andres-p8/pla-multi-checker) and have
not been verified against every game version.

## Run

```bash
python -m pla_rng
```

Or use the seed calculator directly:

```bash
python -m pla_rng.cli --seed 0
```

## Architecture

- `pla_rng/rng.py`: RNG algorithms shared by every supported feature.
- `pla_rng/generation.py`: fixed-seed Pokémon generation.
- `pla_rng/mmo_data.py`: exported MMO block parsing and area/spawner metadata.
- `pla_rng/memory.py`: emulator-independent memory read interface.
- `pla_rng/emulators.py`: Windows process discovery and memory adapters.
- `pla_rng/game_profiles.py`: version-specific addresses and pointer profiles.
- `pla_rng/gui.py`: desktop interface.

The Eden GDB reader connects to `localhost:1234`, issues the monitor command
`get info` to find the current `main.nss` base, then reads PLA guest memory
directly. Disconnect the interactive GDB client first if Eden only permits one
GDB connection at a time. After a memory read, it sends the standard GDB
continue command so gameplay resumes. The PLA offsets used after that base are based on
[CaptureSight's Arceus structures](https://github.com/zaksabeast/CaptureSight/tree/main/libs/csight-core/src/arceus)
and [`pla-multi-checker`](https://github.com/Andres-p8/pla-multi-checker).
The [`pla-reverse`](https://github.com/lincoln-lm/pla-reverse) repository covers
seed reversal/generation; it does not include emulator connection instructions
or an emulator reader.

## Credits and references

- [CitraRNG](https://github.com/Andres-p8/CitraRNG) inspired the desktop RNG
  assistant concept and UI direction.
- [`pla-multi-checker`](https://github.com/Andres-p8/pla-multi-checker) informed
  the PLA MMO/spawner seed flow and XOROSHIRO generation behavior.
- [CaptureSight](https://github.com/zaksabeast/CaptureSight) provided reference
  structures and offsets for PLA spawn groups and individual spawners.
- [`pla-reverse`](https://github.com/lincoln-lm/pla-reverse) informed PLA seed
  reversal and generation research.
- [`pla-reverse-gui`](https://github.com/lincoln-lm/pla-reverse-gui) provided
  references for Hisui area coverage, spawner categories, encounter-table
  selection, and the per-spawner RNG flow.
- [`PermuteMMO`](https://github.com/kwsch/PermuteMMO) informed the exported MMO
  block layout, area hashes, and per-spawner seed/table fields used by the MMO
  block inspector. Its implementation and encounter data are not copied.
- [`ParLiAment`](https://github.com/LegoFigure11/ParLiAment) provided a
  reference for reading the Main RNG state and the PLA 1.1.1 pointer chain.
  Its sys-botbase connection is not used by this project's Eden GDB reader.
- [`numba-pokemon-prngs`](https://github.com/Lincoln-LM/numba_pokemon_prngs),
  used by `pla-reverse-gui`, is a reference for PLA encounter resources and RNG
  generation details; its code and bundled resources are not copied here.
- [`BDSP-CheatEngine-Lua`](https://github.com/Andres-p8/BDSP-CheatEngine-Lua)
  was consulted as an emulator-memory tooling reference. Its BDSP-specific
  signatures and offsets are not used by this PLA tool.

These references are credited for research and design context; this project is
an independent implementation. Please also see each upstream repository's
license and attribution requirements.
