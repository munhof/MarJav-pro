"""B1 RFCOMM adapter for the pinned MIT niimprint SDK. Never prints on connect."""
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).with_name('vendor')))
from niimprint.printer import PrinterClient, InfoEnum
from niimprint.packet import NiimbotPacket


def paired_devices():
    result = subprocess.run(['bluetoothctl', 'devices'], capture_output=True, text=True, timeout=5)
    if result.returncode: raise RuntimeError('BlueZ no responde. Comprobá el servicio Bluetooth de Linux.')
    devices = []
    for line in result.stdout.splitlines():
        match = re.fullmatch(r'Device ([0-9A-Fa-f:]{17}) (B1[-_].+)', line.strip())
        if match: devices.append({'address': match[1], 'name': match[2]})
    return devices


class SocketTransport:
    def __init__(self, address):
        if not re.fullmatch(r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}', address):
            raise ValueError('Dirección Bluetooth inválida.')
        if not hasattr(socket, 'AF_BLUETOOTH'):
            raise RuntimeError('Este conector RFCOMM requiere Python en Linux.')
        self.sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            self.sock.settimeout(6)
            self.sock.connect((address, 1))
            self.sock.settimeout(0.5)
        except Exception:
            self.close()
            raise

    def read(self, length):
        try:
            data = self.sock.recv(length)
        except socket.timeout:
            return b''
        if not data: raise ConnectionError('La B1 cerró la conexión.')
        return data

    def write(self, data): self.sock.sendall(data)
    def close(self): self.sock.close()


class SafePrinter(PrinterClient):
    # The upstream parser spins on a partial packet; retain it until the next read.
    def _recv(self):
        self._packetbuf.extend(self._transport.read(1024))
        packets = []
        while len(self._packetbuf) >= 4:
            if self._packetbuf[:2] != b'\x55\x55':
                del self._packetbuf[0]
                continue
            length = self._packetbuf[3] + 7
            if len(self._packetbuf) < length: break
            raw = bytes(self._packetbuf[:length])
            del self._packetbuf[:length]
            # Validate even when Python is run with -O (upstream uses assertions).
            checksum = raw[2] ^ raw[3]
            for byte in raw[4:-3]: checksum ^= byte
            if raw[-2:] != b'\xaa\xaa' or checksum != raw[-3]:
                raise RuntimeError('Respuesta Bluetooth dañada; no se reenvía el trabajo.')
            packets.append(NiimbotPacket.from_bytes(raw))
        return packets

    def identify(self):
        model = self.get_info(InfoEnum.DEVICETYPE)
        if model != 4096:
            raise RuntimeError('No se confirmó una NIIMBOT B1 (4096). Revisá encendido, distancia y que otra app no la esté usando.')
        return model

    def _ack(self, code, payload, offset=1):
        response = self._transceive(code, payload, offset)
        if not response or not response.data or not response.data[0]:
            raise RuntimeError(f'La impresora no confirmó el comando {code:02X}. No se reintenta.')
        return response

    def print_row(self, image):
        if image.size != (384, 160): raise ValueError('La fila debe medir 384 × 160 puntos.')
        self._ack(0x21, b'\x03', 16)
        self._ack(0x23, b'\x01', 16)
        self._ack(0x01, struct.pack('>HBBBBB', 1, 0, 0, 0, 0, 0))
        try:
            self._ack(0x03, b'\x01')
            self._ack(0x13, struct.pack('>HHH', 160, 384, 1))
            mono = image.convert('L').point(lambda value: 0 if value < 128 else 255).convert('1')
            for y in range(160):
                packed = bytearray(48)
                for x in range(384):
                    if mono.getpixel((x,y)) == 0: packed[x // 8] |= 0x80 >> (x % 8)
                count = sum(byte.bit_count() for byte in packed)
                self._send(NiimbotPacket(0x85, struct.pack('>H', y) + b'\x00' + struct.pack('<H', count) + b'\x01' + packed))
                time.sleep(0.012)
            self._ack(0xE3, b'\x01')
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                response = self._transceive(0xA3, b'\x01', 16)
                if response and len(response.data) >= 4:
                    page, first, second = struct.unpack('>HBB', response.data[:4])
                    if page >= 1 and first >= 100 and second >= 100: break
                time.sleep(0.2)
            else:
                raise RuntimeError('La B1 no confirmó el final de la fila. Comprobá el papel antes de reimprimir.')
            self._ack(0xF3, b'\x01')
        except Exception:
            # Close the channel; never resend rows or issue another print job.
            self._transport.close()
            raise


class PrinterConnection:
    def __init__(self): self.transport = None; self.printer = None; self.address = None
    def connect(self, address):
        self.disconnect()
        transport = SocketTransport(address)
        try:
            printer = SafePrinter(transport)
            printer.identify()
        except Exception:
            transport.close()
            raise
        self.transport, self.printer, self.address = transport, printer, address
        return {'connected': True, 'model': 'B1', 'model_id':4096, 'address': address}
    def disconnect(self):
        if self.transport: self.transport.close()
        self.transport = self.printer = self.address = None
    def print_rows(self, rows, progress):
        from PIL import Image
        import io
        if not self.printer: raise RuntimeError('Conectá primero la B1.')
        try:
            for index, raw in enumerate(rows):
                with Image.open(io.BytesIO(raw)) as image: self.printer.print_row(image)
                progress(index + 1)
        except Exception:
            self.disconnect()
            raise
