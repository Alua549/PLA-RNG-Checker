import socket

from pla_rng.gdb_remote import GdbRemoteMemory
from pla_rng.pla_memory import SPAWN_SINGLETON_OFFSET


def _packet(payload):
    return b"$" + payload + b"#" + f"{sum(payload) & 0xFF:02x}".encode()


class FakeGdbSocket:
    def __init__(self):
        self.pending = bytearray()
        self.closed = False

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
            output = b"Modules:\n  0x0080f3a000 - 0x008528afff main.nss\n"
            self.pending.extend(b"+" + _packet(b"O" + output.hex().encode()))
            self.pending.extend(_packet(b"OK"))
        elif command == b"m851e0ee0,8":
            self.pending.extend(b"+" + _packet(bytes.fromhex("e0e0848411000000").hex().encode()))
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
