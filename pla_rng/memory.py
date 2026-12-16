from abc import ABC, abstractmethod


class MemoryReader(ABC):
    @abstractmethod
    def read_u32(self, address: int) -> int:
        raise NotImplementedError

    @abstractmethod
    def read_u64(self, address: int) -> int:
        raise NotImplementedError

    @abstractmethod
    def read_bytes(self, address: int, size: int) -> bytes:
        raise NotImplementedError
