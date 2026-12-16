import pytest

from pla_rng.main_rng import count_advances, read_main_rng_state
from pla_rng.rng import Xoroshiro128Plus


class FakeMemory:
    def __init__(self):
        self.values = {}

    def read_u64(self, address):
        return self.values[address]

    def read_u32(self, address):
        raise NotImplementedError

    def read_bytes(self, address, size):
        raise NotImplementedError


def test_read_main_rng_state_resolves_111_pointer_chain():
    reader = FakeMemory()
    base = 0x80000000
    pointer1 = 0x100000000
    pointer2 = 0x200000000
    state_address = 0x300000000
    reader.values[base + 0x42A7000] = pointer1
    reader.values[pointer1 + 0xD8] = pointer2
    reader.values[pointer2] = state_address
    reader.values[state_address] = 0x1122334455667788
    reader.values[state_address + 8] = 0x8877665544332211

    state = read_main_rng_state(reader, base)

    assert state.address == state_address
    assert (state.state0, state.state1) == (
        0x1122334455667788,
        0x8877665544332211,
    )


def test_read_main_rng_state_rejects_null_pointer():
    reader = FakeMemory()
    reader.values[0x80000000 + 0x42A7000] = 0

    with pytest.raises(RuntimeError, match="version 1.1.1"):
        read_main_rng_state(reader, 0x80000000)


def test_read_main_rng_state_rejects_out_of_range_pointer_before_dereferencing():
    reader = FakeMemory()
    reader.values[0x80000000 + 0x42A7000] = 0xBF19ED451379843

    with pytest.raises(RuntimeError, match="invalid pointer at step 1"):
        read_main_rng_state(reader, 0x80000000)


def test_count_advances_returns_exact_distance_or_unresolved():
    initial = (0x123456789ABCDEF0, 0x0FEDCBA987654321)
    rng = Xoroshiro128Plus(*initial)
    rng.next()
    rng.next()
    current = tuple(rng.state)

    assert count_advances(initial, initial) == 0
    assert count_advances(initial, current) == 2
    assert count_advances(initial, current, limit=1) is None


def test_count_advances_rejects_negative_limit():
    with pytest.raises(ValueError, match="must not be negative"):
        count_advances((1, 2), (3, 4), limit=-1)
