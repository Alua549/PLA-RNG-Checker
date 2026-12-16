# PLA-RNG-Checker

An emulator-assisted RNG checker for Pokémon Legends: Arceus.

The project is designed as a desktop successor to CitraRNG with the MMO,
outbreak, and spawner calculations from `pla-multi-checker`.

## Supported targets

| Emulator | Status |
| --- | --- |
| Eden | GDB remote reader (`localhost:1234` by default), detects `main.nss` at runtime |
| Ryujinx | Windows process reader; live seed read requires the Main NSO base |
| Ryujinx forks (Sudachi, Suyu, Ruzu/RyuZux) | Windows process reader; live seed read requires the Main NSO base |
| Manual seed input | Available |

## Current features

- XOROSHIRO128+ implementation.
- Fixed-seed Pokémon generation.
- Emulator process discovery and memory reading on Windows.
- Live PLA group and spawn-pair seed reads using verified PLA structure offsets.
- Automatic `main.nss` base detection and live reads via Eden's GDB remote server.
- Group, generator, and fixed Pokémon seed derivation with spawn previews.
- A small Tk desktop interface for manual and emulator-assisted seeds.
- Seed and group-spawn sample CLI.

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
- [`BDSP-CheatEngine-Lua`](https://github.com/Andres-p8/BDSP-CheatEngine-Lua)
  was consulted as an emulator-memory tooling reference. Its BDSP-specific
  signatures and offsets are not used by this PLA tool.

These references are credited for research and design context; this project is
an independent implementation. Please also see each upstream repository's
license and attribution requirements.
