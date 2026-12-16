import tkinter as tk
from tkinter import messagebox, ttk

from .emulators import WindowsProcessMemory, find_emulator_processes
from .gdb_remote import GdbRemoteMemory
from .generation import generate_from_seed, preview_spawn_from_generator_seed
from .pla_memory import read_spawn_group_seeds


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PLA-RNG-Checker")
        self.geometry("700x740")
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

        ttk.Separator(frame).grid(column=0, row=5, columnspan=2, sticky="ew", pady=8)
        ttk.Label(frame, text="Emulator process").grid(column=0, row=6, sticky="w")
        self.process = ttk.Combobox(frame, state="readonly", width=28)
        self.process.grid(column=1, row=6, sticky="ew", padx=(8, 0))
        ttk.Button(frame, text="Refresh", command=self.refresh_emulators).grid(
            column=2, row=6, padx=(4, 0)
        )

        ttk.Label(frame, text="Main NSO base (hex)").grid(column=0, row=7, sticky="w")
        self.main_base = ttk.Entry(frame, width=30)
        self.main_base.grid(column=1, row=7, sticky="ew", padx=(8, 0), pady=4)
        ttk.Label(frame, text="Spawn group").grid(column=0, row=8, sticky="w")
        self.group_index = ttk.Spinbox(frame, from_=0, to=511, width=10)
        self.group_index.set("0")
        self.group_index.grid(column=1, row=8, sticky="w", padx=(8, 0))
        ttk.Button(frame, text="Read live seeds", command=self.read_live_seeds).grid(
            column=0, row=9, columnspan=2, pady=(6, 0)
        )

        ttk.Separator(frame).grid(column=0, row=10, columnspan=3, sticky="ew", pady=8)
        ttk.Label(frame, text="Eden GDB host / port").grid(column=0, row=11, sticky="w")
        self.gdb_host = ttk.Entry(frame, width=18)
        self.gdb_host.insert(0, "127.0.0.1")
        self.gdb_host.grid(column=1, row=11, sticky="w", padx=(8, 0))
        self.gdb_port = ttk.Entry(frame, width=8)
        self.gdb_port.insert(0, "1234")
        self.gdb_port.grid(column=1, row=11, sticky="w", padx=(160, 0))
        ttk.Button(frame, text="Auto-read through GDB", command=self.read_gdb_seeds).grid(
            column=0, row=12, columnspan=2, pady=(6, 0)
        )

        ttk.Label(frame, text="Preview rolls / guaranteed IVs").grid(
            column=0, row=13, sticky="w"
        )
        self.preview_rolls = ttk.Spinbox(frame, from_=1, to=100, width=5)
        self.preview_rolls.set("1")
        self.preview_rolls.grid(column=1, row=13, sticky="w", padx=(8, 0))
        self.preview_ivs = ttk.Spinbox(frame, from_=0, to=6, width=5)
        self.preview_ivs.set("0")
        self.preview_ivs.grid(column=1, row=13, sticky="w", padx=(80, 0))

        self.emulator_label = ttk.Label(
            frame, text="GDB auto-read needs the GDB client disconnected from Eden."
        )
        self.emulator_label.grid(column=0, row=14, columnspan=3, sticky="w", pady=(8, 0))
        self.refresh_emulators()

    def refresh_emulators(self) -> None:
        processes = find_emulator_processes()
        self.processes = processes
        self.process.configure(
            values=[f"{item.name} (PID {item.pid})" for item in processes]
        )
        if processes:
            self.process.current(0)
            self.emulator_label.config(text=f"Detected {len(processes)} emulator process(es)")
        else:
            self.process.set("")
            self.emulator_label.config(text="No supported emulator process detected")

    def read_live_seeds(self) -> None:
        if not self.process.get():
            messagebox.showerror("No emulator", "Start a supported emulator and refresh.")
            return

        try:
            selected = self.processes[self.process.current()]
            base = int(self.main_base.get().strip(), 16)
            group_index = int(self.group_index.get())
            with WindowsProcessMemory(selected.pid) as reader:
                seeds = read_spawn_group_seeds(reader, base, group_index)
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Could not read PLA seeds", str(error))
            return

        lines = [
            f"Spawn group {seeds.group_index} memory seed: {seeds.group_seed:016X}",
            "Live generator seeds and generated Pokemon:",
        ]
        for pair_index, pair in enumerate(seeds.spawn_pair_seeds):
            for member_index, generator_seed in enumerate(pair):
                if generator_seed == 0:
                    continue
                try:
                    preview = preview_spawn_from_generator_seed(
                        generator_seed,
                        rolls=int(self.preview_rolls.get()),
                        guaranteed_ivs=int(self.preview_ivs.get()),
                    )
                except ValueError as error:
                    messagebox.showerror("Could not preview spawn", str(error))
                    return
                pokemon = preview.pokemon
                lines.extend(
                    [
                        f"Pair {pair_index}, spawn {member_index + 1}",
                        f"  Generator seed: {preview.generator_seed:016X}",
                        f"  Group seed:     {preview.group_seed:016X}",
                        f"  Pokemon seed:   {preview.pokemon_seed:016X}",
                        f"  EC / PID:       {pokemon.ec:08X} / {pokemon.pid:08X}",
                        f"  IVs:            {'/'.join(map(str, pokemon.ivs))}",
                        f"  Nature index:   {pokemon.nature}; shiny: {pokemon.shiny}",
                    ]
                )
        if len(lines) == 2:
            lines.append("No active spawn seeds were found for this group.")
        self._show_output(lines)

    def read_gdb_seeds(self) -> None:
        try:
            host = self.gdb_host.get().strip()
            port = int(self.gdb_port.get())
            group_index = int(self.group_index.get())
            with GdbRemoteMemory(host, port) as reader:
                main_base = reader.read_main_nso_base()
                seeds = read_spawn_group_seeds(reader, main_base, group_index)
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Could not read Eden through GDB", str(error))
            return

        lines = [
            f"main.nss base: 0x{main_base:X}",
            f"Spawn group {seeds.group_index} memory seed: {seeds.group_seed:016X}",
            "Live generator seeds and generated Pokemon:",
        ]
        for pair_index, pair in enumerate(seeds.spawn_pair_seeds):
            for member_index, generator_seed in enumerate(pair):
                if generator_seed == 0:
                    continue
                try:
                    preview = preview_spawn_from_generator_seed(
                        generator_seed,
                        rolls=int(self.preview_rolls.get()),
                        guaranteed_ivs=int(self.preview_ivs.get()),
                    )
                except ValueError as error:
                    messagebox.showerror("Could not preview spawn", str(error))
                    return
                pokemon = preview.pokemon
                lines.extend(
                    [
                        f"Pair {pair_index}, spawn {member_index + 1}",
                        f"  Generator seed: {preview.generator_seed:016X}",
                        f"  Group seed:     {preview.group_seed:016X}",
                        f"  Pokemon seed:   {preview.pokemon_seed:016X}",
                        f"  EC / PID:       {pokemon.ec:08X} / {pokemon.pid:08X}",
                        f"  IVs:            {'/'.join(map(str, pokemon.ivs))}",
                        f"  Nature index:   {pokemon.nature}; shiny: {pokemon.shiny}",
                    ]
                )
        if len(lines) == 3:
            lines.append("No active spawn seeds were found for this group.")
        self._show_output(lines)

    def _show_output(self, lines: list[str]) -> None:
        self.output.config(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", "\n".join(lines))
        self.output.config(state="disabled")

    def generate(self) -> None:
        try:
            text = self.seed.get().strip().lower()
            if text.startswith("0x"):
                seed = int(text, 16)
            elif any(char in "abcdef" for char in text):
                seed = int(text, 16)
            else:
                seed = int(text, 10)
            pokemon = generate_from_seed(
                seed,
                rolls=int(self.rolls.get()),
                guaranteed_ivs=int(self.ivs.get()),
            )
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error))
            return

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
