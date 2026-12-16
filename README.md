# PLA-RNG-Checker

An emulator-assisted RNG checker for Pokémon Legends: Arceus.

The project is designed as a desktop successor to CitraRNG with the MMO,
outbreak, and spawner calculations from `pla-multi-checker`.

## Supported targets

| Emulator | Status |
| --- | --- |
| Ryujinx | Planned: Windows process memory backend |
| Ryujinx forks (Sudachi, Eden, Suyu, Ruzu) | Planned: common process backend |
| Manual seed input | Available |

## Current features

- XOROSHIRO128+ implementation.
- Fixed-seed Pokémon generation.
- Emulator process discovery and memory reading on Windows.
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
memory layouts differ between releases.
