import tkinter as tk
from tkinter import ttk

from .emulators import find_emulator_processes
from .generation import generate_from_seed


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PLA-RNG-Checker")
        self.geometry("520x420")
        self.resizable(False, False)

        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text="Fixed Pokémon seed (hex or decimal)").grid(
            column=0, row=0, sticky="w"
        )
        self.seed = ttk.Entry(frame, width=30)
        self.seed.insert(0, "0")
        self.seed.grid(column=1, row=0, sticky="ew", padx=(8, 0))

        ttk.Label(frame, text="Rolls").grid(column=0, row=1, sticky="w")
        self.rolls = ttk.Spinbox(frame, from_=1, to=100, width=10)
        self.rolls.set("1")
        self.rolls.grid(column=1, row=1, sticky="w", padx=(8, 0), pady=4)

        ttk.Label(frame, text="Guaranteed IVs").grid(column=0, row=2, sticky="w")
        self.ivs = ttk.Spinbox(frame, from_=0, to=6, width=10)
        self.ivs.set("0")
        self.ivs.grid(column=1, row=2, sticky="w", padx=(8, 0), pady=4)

        ttk.Button(frame, text="Generate", command=self.generate).grid(
            column=0, row=3, columnspan=2, pady=8
        )

        self.output = tk.Text(frame, height=16, width=58, state="disabled")
        self.output.grid(column=0, row=4, columnspan=2, pady=(8, 0))

        self.emulator_label = ttk.Label(frame, text="")
        self.emulator_label.grid(column=0, row=5, columnspan=2, sticky="w", pady=(8, 0))
        self.refresh_emulators()

    def refresh_emulators(self) -> None:
        processes = find_emulator_processes()
        if processes:
            names = ", ".join(f"{p.name} ({p.pid})" for p in processes)
            self.emulator_label.config(text=f"Detected: {names}")
        else:
            self.emulator_label.config(text="No supported emulator process detected")

    def generate(self) -> None:
        text = self.seed.get().strip().lower()
        seed = int(text, 16 if text.startswith("0x") else 10)
        pokemon = generate_from_seed(
            seed,
            rolls=int(self.rolls.get()),
            guaranteed_ivs=int(self.ivs.get()),
        )

        lines = [
            f"Seed: {seed:016X}",
            f"EC: {pokemon.ec:08X}",
            f"PID: {pokemon.pid:08X}",
            f"IVs: {'/'.join(map(str, pokemon.ivs))}",
            f"Ability: {pokemon.ability}",
            f"Gender value: {pokemon.gender_value}",
            f"Nature: {pokemon.nature}",
            f"Shiny: {'yes' if pokemon.shiny else 'no'}",
            f"Square: {'yes' if pokemon.square else 'no'}",
        ]
        self.output.config(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", "\n".join(lines))
        self.output.config(state="disabled")


def main() -> int:
    app = MainWindow()
    app.mainloop()
    return 0
