MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1


def rotl(value: int, shift: int) -> int:
    value &= MASK64
    return ((value << shift) | (value >> (64 - shift))) & MASK64


class Xoroshiro128Plus:
    def __init__(self, seed0: int, seed1: int = 0x82A2B175229D6A5B):
        self.state = [seed0 & MASK64, seed1 & MASK64]

    def reseed(self, seed0: int, seed1: int = 0x82A2B175229D6A5B) -> None:
        self.state = [seed0 & MASK64, seed1 & MASK64]

    def next(self) -> int:
        s0, s1 = self.state
        result = (s0 + s1) & MASK64
        s1 ^= s0
        self.state = [
            rotl(s0, 24) ^ s1 ^ ((s1 << 16) & MASK64),
            rotl(s1, 37),
        ]
        return result

    def next_u32(self) -> int:
        return (self.next() >> 32) & MASK32

    def rand(self, bound: int) -> int:
        if bound <= 0:
            raise ValueError("bound must be positive")
        return ((self.next() >> 32) * bound) >> 32

    def rand_float(self) -> float:
        return self.next() / (1 << 64)
