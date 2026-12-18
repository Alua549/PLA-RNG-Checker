import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .encounter_data import AREA_DUMP_CODES, EncounterCatalog
from .gdb_remote import GdbRemoteMemory
from .generation import generate_from_seed, preview_spawn_from_generator_seed
from .main_rng import DEFAULT_ADVANCE_LIMIT, count_advances, read_main_rng_state
from .mmo_data import MMO_BLOCK_SIZE, parse_mmo_block, read_live_mmo_block
from .pla_memory import read_live_spawn_groups


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PLA-RNG-Checker")
        self.geometry("850x800")
        self.resizable(True, True)

        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        connection = ttk.LabelFrame(root, text="Eden GDB connection", padding=8)
        connection.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(connection, text="Host").grid(row=0, column=0, sticky="w")
        self.gdb_host = ttk.Entry(connection, width=18)
        self.gdb_host.insert(0, "127.0.0.1")
        self.gdb_host.grid(row=0, column=1, sticky="w", padx=(6, 16))
        ttk.Label(connection, text="Port").grid(row=0, column=2, sticky="w")
        self.gdb_port = ttk.Entry(connection, width=8)
        self.gdb_port.insert(0, "1234")
        self.gdb_port.grid(row=0, column=3, sticky="w", padx=(6, 16))
        self.gdb_status = ttk.Label(
            connection,
            text="GDB polling briefly pauses the game while each sample is read.",
        )
        self.gdb_status.grid(row=0, column=4, sticky="w")

        notebook = ttk.Notebook(root)
        notebook.grid(row=1, column=0, sticky="nsew")
        main_tab = ttk.Frame(notebook, padding=12)
        spawner_tab = ttk.Frame(notebook, padding=12)
        mo_tab = ttk.Frame(notebook, padding=12)
        mmo_tab = ttk.Frame(notebook, padding=12)
        notebook.add(main_tab, text="Main RNG")
        notebook.add(spawner_tab, text="Spawners")
        notebook.add(mo_tab, text="MO")
        notebook.add(mmo_tab, text="MMO")

        self._build_main_rng_tab(main_tab)
        self._build_spawner_tab(spawner_tab)
        self._build_unavailable_tab(mo_tab, "MO (Mass Outbreaks)")
        self._build_mmo_tab(mmo_tab)
        self.encounter_catalog = None
        self.main_rng_updates = queue.Queue()
        self.main_rng_stop = None
        self.main_rng_thread = None
        self.after(100, self._drain_main_rng_updates)

    def _build_main_rng_tab(self, frame: ttk.Frame) -> None:
        frame.columnconfigure(1, weight=1)
        ttk.Label(
            frame,
            text=(
                "Experimental live monitor. The pointer chain is referenced "
                "from PLA 1.1.1 research."
            ),
            wraplength=700,
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        ttk.Label(frame, text="Sample interval (seconds)").grid(
            row=1, column=0, sticky="w"
        )
        self.main_rng_interval = ttk.Spinbox(
            frame, from_=0.25, to=10.0, increment=0.25, width=8
        )
        self.main_rng_interval.set("0.50")
        self.main_rng_interval.grid(row=1, column=1, sticky="w", padx=8)
        self.main_rng_start = ttk.Button(
            frame, text="Start monitoring", command=self.start_main_rng_monitor
        )
        self.main_rng_start.grid(row=2, column=0, sticky="w", pady=12)
        self.main_rng_pause = ttk.Button(
            frame, text="Stop", command=self.stop_main_rng_monitor, state="disabled"
        )
        self.main_rng_pause.grid(row=2, column=1, sticky="w", pady=12)

        self.main_rng_values = {}
        for row, (key, label) in enumerate(
            (
                ("initial", "Initial state"),
                ("current", "Current state"),
                ("last", "Advances since previous sample"),
                ("total", "Advances since monitoring started"),
            ),
            start=3,
        ):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=6)
            value = ttk.Label(frame, text="—", font=("TkFixedFont", 10))
            value.grid(row=row, column=1, columnspan=2, sticky="w", padx=8)
            self.main_rng_values[key] = value

        ttk.Label(
            frame,
            text=(
                "This reads memory only. If more than 100,000 advances occur "
                "between samples, that interval is reported as unresolved."
            ),
            wraplength=700,
        ).grid(row=7, column=0, columnspan=3, sticky="w", pady=(16, 0))

    def _build_spawner_tab(self, frame: ttk.Frame) -> None:
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(4, weight=1)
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

        self.output = tk.Text(frame, height=16, width=80, state="disabled")
        self.output.grid(
            column=0, row=4, columnspan=2, sticky="nsew", pady=(8, 0)
        )
        output_scrollbar = ttk.Scrollbar(
            frame, orient="vertical", command=self.output.yview
        )
        output_scrollbar.grid(column=2, row=4, sticky="ns", pady=(8, 0))
        self.output.configure(yscrollcommand=output_scrollbar.set)

        ttk.Separator(frame).grid(column=0, row=5, columnspan=2, sticky="ew", pady=8)
        ttk.Label(frame, text="Encounter area (select manually)").grid(
            column=0, row=6, sticky="w"
        )
        self.spawner_area = ttk.Combobox(
            frame, values=tuple(AREA_DUMP_CODES), state="readonly", width=28
        )
        self.spawner_area.set("Obsidian Fieldlands")
        self.spawner_area.grid(column=1, row=6, sticky="w", padx=(8, 0))
        ttk.Button(
            frame,
            text="Load PLA-Dump-Wild folder",
            command=self.load_encounter_dump,
        ).grid(column=0, row=7, sticky="w", pady=(6, 0))

        ttk.Label(frame, text="Shiny rolls (Pokédex + charm)").grid(
            column=0, row=8, sticky="w"
        )
        self.preview_rolls = ttk.Spinbox(frame, from_=1, to=6, width=5)
        self.preview_rolls.set("1")
        self.preview_rolls.grid(column=1, row=8, sticky="w", padx=(8, 0))
        self.spawner_catalog_status = ttk.Label(
            frame, text="No PLA-Dump-Wild folder loaded."
        )
        self.spawner_catalog_status.grid(
            column=0, row=9, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Button(
            frame,
            text="Read live area spawns via GDB",
            command=self.read_gdb_seeds,
        ).grid(column=0, row=10, columnspan=2, sticky="w", pady=(6, 0))

        self.emulator_label = ttk.Label(
            frame,
            text="Uses the Eden GDB guest-memory address space and resumes after reading.",
        )
        self.emulator_label.grid(
            column=0, row=11, columnspan=3, sticky="w", pady=(8, 0)
        )

    @staticmethod
    def _build_unavailable_tab(frame: ttk.Frame, title: str) -> None:
        ttk.Label(
            frame,
            text=(
                f"{title} predictions are not available yet. "
                "Encounter tables and wave-specific RNG logic must be integrated "
                "and validated before this tab can show results."
            ),
            wraplength=700,
            justify="left",
        ).pack(anchor="nw")

    def _build_mmo_tab(self, frame: ttk.Frame) -> None:
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        ttk.Label(
            frame,
            text=(
                "Read live MMO data through Eden GDB or inspect an exported "
                "mmo.bin. Load PLA-Dump-Wild data to resolve species in the "
                "base and bonus encounter tables. Live offsets are experimental."
            ),
            wraplength=700,
            justify="left",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Button(
            frame,
            text="Open mmo.bin",
            command=self.open_mmo_block,
        ).grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Button(
            frame,
            text="Load PLA-Dump-Wild folder",
            command=self.load_encounter_dump,
        ).grid(row=1, column=1, sticky="w", padx=8, pady=(0, 8))
        ttk.Button(
            frame,
            text="Read live MMO via GDB",
            command=self.read_live_mmo,
        ).grid(row=1, column=2, sticky="w", padx=8, pady=(0, 8))
        self.encounter_status = ttk.Label(frame, text="No encounter dump loaded.")
        self.encounter_status.grid(row=2, column=0, columnspan=4, sticky="w")
        self.mmo_output = tk.Text(frame, height=20, width=80, state="disabled")
        self.mmo_output.grid(row=3, column=0, columnspan=3, sticky="nsew")
        scrollbar = ttk.Scrollbar(
            frame, orient="vertical", command=self.mmo_output.yview
        )
        scrollbar.grid(row=3, column=3, sticky="ns")
        self.mmo_output.configure(yscrollcommand=scrollbar.set)

    def load_encounter_dump(self) -> None:
        directory = filedialog.askdirectory(title="Select PLA-Dump-Wild/Dump folder")
        if not directory:
            return
        try:
            self.encounter_catalog = EncounterCatalog.load(directory)
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not load encounter dumps", str(error))
            return
        self.encounter_status.configure(text=f"Loaded MMO encounter dump: {directory}")
        self.spawner_catalog_status.configure(
            text=f"Loaded spawner encounter dump: {directory}"
        )

    def open_mmo_block(self) -> None:
        path = filedialog.askopenfilename(
            title="Open exported MMO block",
            filetypes=(("MMO block", "*.bin"), ("All files", "*.*")),
        )
        if not path:
            return

        try:
            with open(path, "rb") as block_file:
                data = block_file.read()
            areas = parse_mmo_block(data)
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not read MMO block", str(error))
            return

        self._show_mmo_areas(
            areas,
            [f"File: {path}", f"Block size: {len(data):#x} bytes"],
        )

    def read_live_mmo(self) -> None:
        try:
            host = self.gdb_host.get().strip()
            port = int(self.gdb_port.get())
            if not host or not 1 <= port <= 65535:
                raise ValueError("Enter a valid GDB host and port.")
            with GdbRemoteMemory(host, port) as reader:
                main_base = reader.read_main_nso_base()
                data = read_live_mmo_block(reader, main_base)
            areas = parse_mmo_block(data)
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Could not read live MMO data", str(error))
            return

        self._show_mmo_areas(
            areas,
            [f"Live via Eden GDB; main.nss base: 0x{main_base:X}"],
        )

    def _show_mmo_areas(self, areas, header_lines: list[str]) -> None:
        lines = list(header_lines)
        for area_index, area in enumerate(areas):
            lines.extend(
                [
                    "",
                    f"Area {area_index}: {area.name}",
                    f"  Hash: 0x{area.area_hash:016X}; active: {'yes' if area.active else 'no'}",
                ]
            )
            present_spawners = [
                spawner for spawner in area.spawners if spawner.has_base_table
            ]
            lines.append(f"  Spawners with base tables: {len(present_spawners)}/20")
            for spawner in present_spawners:
                base_species = self._table_species_summary(spawner.base_table)
                bonus_species = self._table_species_summary(spawner.bonus_table)
                lines.extend(
                    [
                        f"  Spawner {spawner.index + 1}:",
                        (
                            "    Species/form: "
                            f"{spawner.display_species}/{spawner.display_form}; "
                            f"status: {spawner.status}"
                        ),
                        f"    Base-table candidates: {base_species}",
                        f"    Bonus-table candidates: {bonus_species}",
                        (
                            f"    Base/bonus tables: 0x{spawner.base_table:016X} / "
                            f"0x{spawner.bonus_table:016X}"
                        ),
                        (
                            f"    Group/count/Aguav seeds: {spawner.group_seed:016X} / "
                            f"{spawner.count_seed:016X} / {spawner.aguav_seed:016X}"
                        ),
                        (
                            f"    Base/bonus/spawned counts: {spawner.base_count} / "
                            f"{spawner.effective_bonus_count} / {spawner.spawned_count}"
                        ),
                    ]
                )

        self.mmo_output.configure(state="normal")
        self.mmo_output.delete("1.0", "end")
        self.mmo_output.insert("1.0", "\n".join(lines))
        self.mmo_output.configure(state="disabled")

    def _table_species_summary(self, table_id: int) -> str:
        if table_id in (0, 0xCBF29CE484222645):
            return "none"
        if self.encounter_catalog is None:
            return "load the PLA-Dump-Wild folder to resolve this table"
        species = self.encounter_catalog.table_species(table_id)
        if species is None:
            return f"table 0x{table_id:016X} not found in loaded dumps"
        return ", ".join(species)

    def start_main_rng_monitor(self) -> None:
        if self.main_rng_thread is not None and self.main_rng_thread.is_alive():
            return
        try:
            host = self.gdb_host.get().strip()
            port = int(self.gdb_port.get())
            interval = float(self.main_rng_interval.get())
            if not host or not 1 <= port <= 65535:
                raise ValueError("Enter a valid GDB host and port.")
            if not 0.25 <= interval <= 10:
                raise ValueError("Sample interval must be between 0.25 and 10 seconds.")
        except ValueError as error:
            messagebox.showerror("Invalid GDB settings", str(error))
            return

        self.main_rng_stop = threading.Event()
        self.main_rng_start.configure(state="disabled")
        self.main_rng_pause.configure(state="normal")
        self.gdb_status.configure(text="Connecting to Eden and reading Main RNG...")
        self.main_rng_thread = threading.Thread(
            target=self._main_rng_worker,
            args=(host, port, interval, self.main_rng_stop),
            daemon=True,
        )
        self.main_rng_thread.start()

    def stop_main_rng_monitor(self) -> None:
        if self.main_rng_stop is not None:
            self.main_rng_stop.set()
            self.main_rng_pause.configure(state="disabled")
            self.gdb_status.configure(text="Stopping after the current memory read...")

    def _main_rng_worker(
        self,
        host: str,
        port: int,
        interval: float,
        stop_event: threading.Event,
    ) -> None:
        try:
            with GdbRemoteMemory(host, port) as reader:
                main_base = reader.read_main_nso_base()
                initial = read_main_rng_state(reader, main_base)
            self.main_rng_updates.put(("initial", initial))
            previous = (initial.state0, initial.state1)
            total_advances = 0
            total_is_known = True

            while not stop_event.wait(interval):
                with GdbRemoteMemory(host, port) as reader:
                    current = read_main_rng_state(reader, main_base)
                state = (current.state0, current.state1)
                advances = count_advances(previous, state)
                if advances is None:
                    total_is_known = False
                elif total_is_known:
                    total_advances += advances
                self.main_rng_updates.put(
                    ("sample", (current, advances, total_advances, total_is_known))
                )
                previous = state
        except (OSError, RuntimeError, ValueError) as error:
            self.main_rng_updates.put(("error", str(error)))
        finally:
            self.main_rng_updates.put(("stopped", None))

    def _drain_main_rng_updates(self) -> None:
        try:
            while True:
                event, payload = self.main_rng_updates.get_nowait()
                if event == "initial":
                    state = payload
                    formatted = f"{state.state0:016X} / {state.state1:016X}"
                    self.main_rng_values["initial"].configure(text=formatted)
                    self.main_rng_values["current"].configure(text=formatted)
                    self.main_rng_values["last"].configure(text="—")
                    self.main_rng_values["total"].configure(text="0")
                    self.gdb_status.configure(
                        text=f"Monitoring Main RNG (state at 0x{state.address:X})."
                    )
                elif event == "sample":
                    state, advances, total, total_is_known = payload
                    self.main_rng_values["current"].configure(
                        text=f"{state.state0:016X} / {state.state1:016X}"
                    )
                    self.main_rng_values["last"].configure(
                        text=(
                            str(advances)
                            if advances is not None
                            else f">{DEFAULT_ADVANCE_LIMIT:,} (unresolved)"
                        )
                    )
                    self.main_rng_values["total"].configure(
                        text=str(total) if total_is_known else "unavailable"
                    )
                elif event == "error":
                    self.gdb_status.configure(text=f"Main RNG monitor error: {payload}")
                elif event == "stopped":
                    self.main_rng_start.configure(state="normal")
                    self.main_rng_pause.configure(state="disabled")
                    if self.gdb_status.cget("text").startswith("Stopping"):
                        self.gdb_status.configure(text="Main RNG monitor stopped.")
        except queue.Empty:
            pass
        self.after(100, self._drain_main_rng_updates)

    def read_gdb_seeds(self) -> None:
        if self.encounter_catalog is None:
            messagebox.showerror(
                "Encounter data required",
                "Load the PLA-Dump-Wild folder before reading area spawns.",
            )
            return
        try:
            host = self.gdb_host.get().strip()
            port = int(self.gdb_port.get())
            rolls = int(self.preview_rolls.get())
            if not host or not 1 <= port <= 65535:
                raise ValueError("Enter a valid GDB host and port.")
            if not 1 <= rolls <= 6:
                raise ValueError("Shiny rolls must be between 1 and 6.")
            with GdbRemoteMemory(host, port) as reader:
                main_base = reader.read_main_nso_base()
                groups = read_live_spawn_groups(reader, main_base)
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Could not read Eden through GDB", str(error))
            return

        lines = [
            f"main.nss base: 0x{main_base:X}",
            f"Encounter area selected: {self.spawner_area.get()}",
            f"Shiny rolls configured: {rolls}",
            "Slot roll is the 0-1 weighted encounter-table value used to select a species.",
        ]
        positioned_groups = [group for group in groups if group.spawns]
        active_spawn_count = sum(len(group.spawns) for group in positioned_groups)
        unpositioned_spawn_count = sum(
            group.unpositioned_spawn_count for group in groups
        )
        lines.append(
            f"Positioned spawn groups: {len(positioned_groups)}; "
            f"positioned spawns: {active_spawn_count}; "
            f"active slots without usable positions skipped: {unpositioned_spawn_count}"
        )
        for group in positioned_groups:
            lines.extend(
                ["", f"Group {group.group_index} seed: {group.group_seed:016X}"]
            )
            for spawn in group.spawns:
                try:
                    preview = preview_spawn_from_generator_seed(
                        spawn.generator_seed,
                        rolls=rolls,
                    )
                    encounter = self.encounter_catalog.resolve_area_spawn(
                        self.spawner_area.get(),
                        spawn.position,
                        preview.slot_roll,
                    )
                except (OSError, ValueError) as error:
                    messagebox.showerror("Could not resolve live spawn", str(error))
                    return
                lines.extend(
                    [
                        "",
                        f"Pair {spawn.pair_index}, spawn {spawn.member_index + 1}",
                        f"  Position:       {spawn.position[0]:.2f}, "
                        f"{spawn.position[1]:.2f}, {spawn.position[2]:.2f}",
                        f"  Generator seed: {preview.generator_seed:016X}",
                        f"  Slot roll:      {preview.slot_roll:.8f}",
                    ]
                )
                if encounter is None:
                    lines.append(
                        "  Encounter:      no unique nearby table match; "
                        "species/guaranteed IVs unresolved"
                    )
                    lines.append(
                        "  Preview:        IVs/nature below assume 0 guaranteed IVs"
                    )
                else:
                    table_name, outcomes = encounter
                    lines.append(f"  Encounter table: {table_name}")
                    if len(outcomes) != 1:
                        lines.append(
                            "  Result varies by in-game time/weather, which is not "
                            "currently read:"
                        )
                        for outcome in outcomes:
                            alpha = "Alpha " if outcome.is_alpha else ""
                            lines.append(
                                f"    {alpha}{outcome.species} "
                                f"({outcome.guaranteed_ivs} guaranteed IVs; "
                                f"{', '.join(outcome.contexts)})"
                            )
                        lines.append(
                            "  Preview:        IVs/nature below assume 0 guaranteed IVs"
                        )
                    else:
                        outcome = outcomes[0]
                        preview = preview_spawn_from_generator_seed(
                            spawn.generator_seed,
                            rolls=rolls,
                            guaranteed_ivs=outcome.guaranteed_ivs,
                        )
                        alpha = " (Alpha)" if outcome.is_alpha else ""
                        lines.extend(
                            [
                                f"  Species:        {outcome.species}{alpha}",
                                f"  Guaranteed IVs: {outcome.guaranteed_ivs}",
                            ]
                        )

                pokemon = preview.pokemon
                lines.extend(
                    [
                        f"  EC / PID:       {pokemon.ec:08X} / {pokemon.pid:08X}",
                        f"  IVs:            {'/'.join(map(str, pokemon.ivs))}",
                        f"  Nature index:   {pokemon.nature}",
                        f"  Shiny:          {'yes' if pokemon.shiny else 'no'}",
                    ]
                )
        if not active_spawn_count:
            lines.append("No positioned active spawn records were found.")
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
