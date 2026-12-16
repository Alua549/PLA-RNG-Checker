import argparse

from .emulators import find_emulator_processes
from .generation import generate_from_seed


def main() -> int:
    parser = argparse.ArgumentParser(description="PLA RNG checker")
    parser.add_argument("--seed", default="0", help="Fixed Pokémon seed or decimal seed")
    parser.add_argument("--rolls", type=int, default=1)
    parser.add_argument("--ivs", type=int, default=0)
    args = parser.parse_args()

    seed_text = args.seed.lower()
    seed = int(seed_text, 16 if seed_text.startswith("0x") else 10)
    pokemon = generate_from_seed(
        seed,
        rolls=args.rolls,
        guaranteed_ivs=args.ivs,
    )

    print(f"Seed: {seed:016X}")
    print(f"EC: {pokemon.ec:08X}")
    print(f"PID: {pokemon.pid:08X}")
    print(f"IVs: {'/'.join(map(str, pokemon.ivs))}")
    print(f"Ability: {pokemon.ability}")
    print(f"Gender value: {pokemon.gender_value}")
    print(f"Nature: {pokemon.nature}")
    print(f"Shiny: {'yes' if pokemon.shiny else 'no'}")
    print(f"Square: {'yes' if pokemon.square else 'no'}")

    processes = find_emulator_processes()
    if processes:
        print("Emulators:")
        for process in processes:
            print(f"- {process.name} (PID {process.pid})")
    else:
        print("Emulators: none detected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
