from dataclasses import dataclass

from .memory import MemoryReader
from .rng import Xoroshiro128Plus

MAIN_RNG_POINTER_OFFSETS_1_1_1 = (0x42A7000, 0xD8, 0x0)
DEFAULT_ADVANCE_LIMIT = 100_000
MIN_GUEST_ADDRESS = 0x10000
MAX_GUEST_ADDRESS = (1 << 39) - 1


@dataclass(frozen=True)
class MainRngState:
    address: int
    state0: int
    state1: int


def read_main_rng_state(reader: MemoryReader, main_nso_base: int) -> MainRngState:
    if main_nso_base <= 0:
        raise ValueError("main NSO base must be a positive address")

    offsets = MAIN_RNG_POINTER_OFFSETS_1_1_1
    pointer = main_nso_base + offsets[0]
    for step, offset in enumerate(offsets[1:], start=1):
        if not MIN_GUEST_ADDRESS <= pointer <= MAX_GUEST_ADDRESS - 7:
            raise RuntimeError(
                f"Main RNG pointer chain read address at step {step} is outside "
                f"Eden guest memory: 0x{pointer:X}"
            )
        if pointer % 8:
            raise RuntimeError(
                f"Main RNG pointer chain read address at step {step} is not "
                f"8-byte aligned: 0x{pointer:X}"
            )

        pointer_value = reader.read_u64(pointer)
        if pointer_value == 0:
            raise RuntimeError(
                "PLA Main RNG pointer is null; verify that the game is running "
                "version 1.1.1"
            )
        pointer = pointer_value + offset
        if not MIN_GUEST_ADDRESS <= pointer <= MAX_GUEST_ADDRESS - 15:
            raise RuntimeError(
                f"Main RNG pointer chain produced an invalid address at step "
                f"{step} (offset 0x{offset:X}): 0x{pointer:X}. Verify the "
                "PLA version is 1.1.1 and the main.nss base is correct."
            )
        if pointer % 8:
            raise RuntimeError(
                f"Main RNG address at step {step} is not 8-byte aligned: "
                f"0x{pointer:X}. Verify the PLA version is 1.1.1 and the "
                "main.nss base is correct."
            )

    return MainRngState(
        address=pointer,
        state0=reader.read_u64(pointer),
        state1=reader.read_u64(pointer + 8),
    )


def count_advances(
    previous: tuple[int, int],
    current: tuple[int, int],
    limit: int = DEFAULT_ADVANCE_LIMIT,
) -> int | None:
    if limit < 0:
        raise ValueError("advance limit must not be negative")
    if previous == current:
        return 0

    rng = Xoroshiro128Plus(*previous)
    for advances in range(1, limit + 1):
        rng.next()
        if tuple(rng.state) == current:
            return advances
    return None
