import re
import socket
import struct
from collections import deque

from .memory import MemoryReader

MAIN_NSO_PATTERN = re.compile(
    r"0x([0-9a-fA-F]+)\s*-\s*0x[0-9a-fA-F]+\s+main\.nss\b"
)


class GdbRemoteError(RuntimeError):
    pass


class GdbRemoteMemory(MemoryReader):
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 1234,
        timeout: float = 5.0,
    ):
        self.socket = socket.create_connection((host, port), timeout=timeout)
        self.socket.settimeout(timeout)
        self._pending = deque()
        self._needs_resume = False

    def close(self) -> None:
        if self.socket is not None:
            try:
                if self._needs_resume:
                    self._resume_target()
            finally:
                self.socket.close()
                self.socket = None

    def _resume_target(self) -> None:
        frame = b"$c#63"
        for attempt in range(3):
            self.socket.sendall(frame)
            response = self._read_byte()
            if response == b"+":
                self._needs_resume = False
                return
            if response == b"-" and attempt < 2:
                continue
            raise GdbRemoteError(
                f"Eden did not acknowledge the GDB continue command: {response!r}"
            )
        raise GdbRemoteError("Eden rejected the GDB continue command")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def _read_byte(self) -> bytes:
        while not self._pending:
            chunk = self.socket.recv(4096)
            if not chunk:
                raise GdbRemoteError("GDB server closed the connection")
            self._pending.extend(chunk)
        return bytes((self._pending.popleft(),))

    def _read_packet(self) -> bytes:
        while True:
            while self._read_byte() != b"$":
                pass

            payload = bytearray()
            while True:
                current = self._read_byte()
                if current == b"#":
                    break
                payload.extend(current)

            checksum = self._read_byte() + self._read_byte()
            if (
                len(checksum) != 2
                or re.fullmatch(b"[0-9A-Fa-f]{2}", checksum) is None
            ):
                self.socket.sendall(b"-")
                continue

            expected = int(checksum, 16)
            if sum(payload) & 0xFF != expected:
                self.socket.sendall(b"-")
                continue

            self.socket.sendall(b"+")
            return bytes(payload)

    def _command(self, command: bytes) -> list[bytes]:
        checksum = sum(command) & 0xFF
        frame = b"$" + command + b"#" + f"{checksum:02x}".encode("ascii")

        for attempt in range(3):
            self.socket.sendall(frame)
            marker = self._read_byte()
            if marker == b"-":
                if attempt == 2:
                    raise GdbRemoteError("GDB server rejected the command packet")
                continue
            if marker == b"+":
                response = self._read_packet()
            elif marker == b"$":
                self._pending.appendleft(ord("$"))
                response = self._read_packet()
            else:
                raise GdbRemoteError(
                    f"Unexpected byte from GDB server: {marker!r}"
                )

            responses = [response]
            while response.startswith(b"O") and response != b"OK":
                response = self._read_packet()
                responses.append(response)
            return responses

        raise GdbRemoteError("Could not send command to GDB server")

    def monitor(self, command: str) -> str:
        encoded_command = command.encode("utf-8").hex().encode("ascii")
        responses = self._command(b"qRcmd," + encoded_command)
        output = bytearray()

        for response in responses:
            if response == b"OK":
                continue
            if response.startswith(b"O"):
                try:
                    output.extend(bytes.fromhex(response[1:].decode("ascii")))
                except (UnicodeDecodeError, ValueError) as error:
                    raise GdbRemoteError("Malformed monitor output packet") from error
                continue
            if response.startswith(b"E"):
                raise GdbRemoteError(
                    f"GDB monitor command failed: "
                    f"{response.decode('ascii', 'replace')}"
                )
            if (
                len(response) > 0
                and len(response) % 2 == 0
                and re.fullmatch(b"[0-9A-Fa-f]+", response)
            ):
                try:
                    output.extend(bytes.fromhex(response.decode("ascii")))
                except (UnicodeDecodeError, ValueError) as error:
                    raise GdbRemoteError("Malformed hexadecimal monitor output") from error
                continue
            raise GdbRemoteError(
                f"Unexpected monitor response: {response.decode('ascii', 'replace')}"
            )

        return output.decode("utf-8", "replace")

    def read_main_nso_base(self) -> int:
        output = self.monitor("get info")
        match = MAIN_NSO_PATTERN.search(output)
        if match is None:
            raise GdbRemoteError("GDB 'get info' output did not include main.nss")
        return int(match.group(1), 16)

    def read_bytes(self, address: int, size: int) -> bytes:
        if address < 0 or size <= 0:
            raise ValueError("address must be non-negative and size must be positive")

        self._needs_resume = True
        responses = self._command(f"m{address:x},{size:x}".encode("ascii"))
        if len(responses) != 1:
            raise GdbRemoteError("Unexpected multi-packet memory-read response")
        response = responses[0]
        if re.fullmatch(b"E[0-9A-Fa-f]{2}", response):
            raise GdbRemoteError(
                f"GDB memory read failed at 0x{address:X}: "
                f"{response.decode('ascii', 'replace')}"
            )

        if len(response) != size * 2 or re.fullmatch(b"[0-9A-Fa-f]+", response) is None:
            raise GdbRemoteError(
                f"Invalid GDB memory-read response at 0x{address:X}"
            )

        try:
            data = bytes.fromhex(response.decode("ascii"))
        except (UnicodeDecodeError, ValueError) as error:
            raise GdbRemoteError("Malformed GDB memory-read response") from error
        return data

    def read_u32(self, address: int) -> int:
        return struct.unpack("<I", self.read_bytes(address, 4))[0]

    def read_u64(self, address: int) -> int:
        return struct.unpack("<Q", self.read_bytes(address, 8))[0]
