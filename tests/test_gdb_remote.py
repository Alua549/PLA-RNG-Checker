import socket

import pytest

from pla_rng.gdb_remote import GdbRemoteError, GdbRemoteMemory
from pla_rng.pla_memory import SPAWN_SINGLETON_OFFSET


def _packet(payload):
    return b"$" + payload + b"#" + f"{sum(payload) & 0xFF:02x}".encode()


class FakeGdbSocket:
    def __init__(self):
        self.pending = bytearray()
        self.closed = False
        self.resumed = False
        self.direct_monitor_hex = None

    def settimeout(self, _timeout):
        pass

    def sendall(self, frame):
        if frame in (b"+", b"-"):
            return
        start = frame.index(b"$") + 1
        end = frame.rindex(b"#")
        command = frame[start:end]
        if command.startswith(b"qRcmd,"):
            monitor_command = bytes.fromhex(command[6:].decode())
            assert monitor_command == b"get info"
            if self.direct_monitor_hex is not None:
                self.pending.extend(b"+" + _packet(self.direct_monitor_hex))
            else:
                output = b"Modules:\n  0x0080f3a000 - 0x008528afff main.nss\n"
                self.pending.extend(b"+" + _packet(b"O" + output.hex().encode()))
                self.pending.extend(_packet(b"OK"))
        elif command == b"m851e0ee0,8":
            self.pending.extend(b"+" + _packet(b"E0E0848411000000"))
        elif command == b"m1000,8":
            self.pending.extend(b"+" + _packet(b"E01"))
        elif command == b"c":
            self.resumed = True
            self.pending.extend(b"+")
        else:
            raise AssertionError(f"Unexpected GDB command {command!r}")

    def recv(self, size):
        result = bytes(self.pending[:size])
        del self.pending[:size]
        return result

    def close(self):
        self.closed = True


def test_gdb_reader_detects_main_and_reads_emulated_memory(monkeypatch):
    fake_socket = FakeGdbSocket()
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: fake_socket)

    with GdbRemoteMemory() as reader:
        main_base = reader.read_main_nso_base()
        spawn_singleton = reader.read_u64(main_base + SPAWN_SINGLETON_OFFSET)

    assert main_base == 0x0080F3A000
    assert spawn_singleton == 0x118484E0E0
    assert fake_socket.closed


def test_gdb_reader_accepts_direct_hex_monitor_output(monkeypatch):
    fake_socket = FakeGdbSocket()
    fake_socket.direct_monitor_hex = (
        b"4d6f64756c65733a0a202030783038303f332e0000"
    )
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: fake_socket)

    reader = GdbRemoteMemory()
    output = reader.monitor("get info")
    reader.close()

    assert "Modules:" in output


def test_monitor_treats_hex_prefixed_error_as_error(monkeypatch):
    fake_socket = FakeGdbSocket()
    fake_socket.direct_monitor_hex = b"E01"
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: fake_socket)

    reader = GdbRemoteMemory()
    with pytest.raises(GdbRemoteError, match="GDB monitor command failed"):
        reader.monitor("get info")
    reader.close()


def test_memory_reader_accepts_valid_bytes_starting_with_error_letter(monkeypatch):
    fake_socket = FakeGdbSocket()
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: fake_socket)

    with GdbRemoteMemory() as reader:
        value = reader.read_u64(0x851E0EE0)

    assert value == 0x000000118484E0E0
    assert fake_socket.resumed


def test_memory_reader_still_recognizes_gdb_error_packets(monkeypatch):
    fake_socket = FakeGdbSocket()
    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: fake_socket)

    with GdbRemoteMemory() as reader:
        with pytest.raises(GdbRemoteError, match="GDB memory read failed"):
            reader.read_u64(0x1000)
    assert fake_socket.resumed
