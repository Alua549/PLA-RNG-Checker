# PLA-RNG-Checker

An emulator-assisted RNG checker for Pokémon Legends: Arceus.

The project is designed as a desktop successor to CitraRNG with the MMO,
outbreak, and spawner calculations from `pla-multi-checker`.

## Supported targets

| Emulator | Status |
| --- | --- |
| Ryujinx | Windows process reader; live seed read requires the Main NSO base |
| Ryujinx forks (Sudachi, Eden, Suyu, Ruzu/RyuZux) | Windows process reader; live seed read requires the Main NSO base |
| Manual seed input | Available |

## Current features

- XOROSHIRO128+ implementation.
- Fixed-seed Pokémon generation.
- Emulator process discovery and memory reading on Windows.
- Live PLA group and spawn-pair seed reads using verified PLA structure offsets.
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

Address profiles must be verified for each PLA build and emulator because
memory layouts differ between releases. In the GUI, enter the process address
of PLA's Main NSO base in hexadecimal. The BDSP Lua scripts identify the
emulator memory mapping, but their BDSP-specific signature cannot identify
PLA's base automatically. The PLA offsets used after that base are based on
[CaptureSight's Arceus structures](https://github.com/zaksabeast/CaptureSight/tree/main/libs/csight-core/src/arceus)
and [`pla-multi-checker`](https://github.com/Andres-p8/pla-multi-checker).
The [`pla-reverse`](https://github.com/lincoln-lm/pla-reverse) repository covers
seed reversal/generation; it does not include emulator connection instructions
or a memory signature for locating PLA's Main NSO base.
