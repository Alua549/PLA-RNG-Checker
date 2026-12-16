import ctypes
import os
import struct
import sys
from dataclasses import dataclass

from .memory import MemoryReader

if sys.platform == "win32":
    from ctypes import wintypes

PROCESS_NAMES = (
    "ryujinx.exe",
    "ryujinx.ava.exe",
    "ryujinx.headless.exe",
    "eden.exe",
    "sudachi.exe",
    "suyu.exe",
    "ruzux.exe",
    "ruzu.exe",
    "ryuzux.exe",
)


@dataclass(frozen=True)
class EmulatorProcess:
    pid: int
    name: str


def find_emulator_processes() -> list[EmulatorProcess]:
    if sys.platform != "win32":
        return []

    TH32CS_SNAPPROCESS = 0x00000002

    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", ctypes.c_char * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.argtypes = (
        wintypes.DWORD,
        wintypes.DWORD,
    )
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32First.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32),
    )
    kernel32.Process32First.restype = wintypes.BOOL
    kernel32.Process32Next.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(PROCESSENTRY32),
    )
    kernel32.Process32Next.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        return []

    try:
        entry = PROCESSENTRY32()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
        found = []
        if kernel32.Process32First(snapshot, ctypes.byref(entry)):
            while True:
                name = os.fsdecode(entry.szExeFile).lower()
                if name in PROCESS_NAMES:
                    found.append(EmulatorProcess(entry.th32ProcessID, name))
                if not kernel32.Process32Next(snapshot, ctypes.byref(entry)):
                    break
        return found
    finally:
        kernel32.CloseHandle(snapshot)


class WindowsProcessMemory(MemoryReader):
    PROCESS_VM_READ = 0x0010

    def __init__(self, pid: int):
        if sys.platform != "win32":
            raise RuntimeError("WindowsProcessMemory is only available on Windows")

        self.pid = pid
        self.kernel32 = ctypes.windll.kernel32
        self.kernel32.OpenProcess.argtypes = (
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        )
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.ReadProcessMemory.argtypes = (
            wintypes.HANDLE,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t),
        )
        self.kernel32.ReadProcessMemory.restype = wintypes.BOOL
        self.kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self.kernel32.CloseHandle.restype = wintypes.BOOL
        ctypes.set_last_error(0)
        self.handle = self.kernel32.OpenProcess(self.PROCESS_VM_READ, False, pid)
        if not self.handle:
            error = ctypes.get_last_error()
            raise ctypes.WinError(error)

    def close(self) -> None:
        if getattr(self, "handle", None):
            self.kernel32.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def read_bytes(self, address: int, size: int) -> bytes:
        buffer = ctypes.create_string_buffer(size)
        read = ctypes.c_size_t()
        ok = self.kernel32.ReadProcessMemory(
            self.handle,
            ctypes.c_void_p(address),
            buffer,
            size,
            ctypes.byref(read),
        )
        if not ok:
            error = ctypes.get_last_error()
            raise ctypes.WinError(error)
        if read.value != size:
            raise OSError(
                f"Partial memory read at 0x{address:X}: "
                f"requested {size} bytes, received {read.value}"
            )
        return buffer.raw[: read.value]

    def read_u32(self, address: int) -> int:
        return struct.unpack("<I", self.read_bytes(address, 4))[0]

    def read_u64(self, address: int) -> int:
        return struct.unpack("<Q", self.read_bytes(address, 8))[0]
