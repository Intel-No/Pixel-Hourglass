"""End-to-end tests with a memory fixture and no HID or live target."""
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.cw32_session import run_session

# Independent fixture keyed by absolute UM addresses, not implementation constants.
REGISTER_BYTES = {
    0x001007e0: b'CW32L010F8U6' + bytes(4),
    0x001007d8: pack('<I', 65536),
    0x001007d6: pack('<H', 4096),
    0x001007d5: b'\x14',
    0x40004030: pack('<I', 0x32),
    0x40022000: bytes(4),
    0x40022070: pack('<I', 0x7f),
}
IMAGE = pack('<II', 0x20001000, 0x101) + bytes(range(256)) * 255 + bytes(248)


@dataclass
class Fixture:
    dp: int = 0x0bc11477
    mapped: bool = True
    registers: dict = field(default_factory=REGISTER_BYTES.copy)
    requests: list = field(default_factory=list)
    chunks: list = field(default_factory=list)
    fault: str = ''

    def dp_id(self):
        return self.dp

    def main_mapping_verified(self):
        return self.mapped

    def read(self, address, size):
        self.requests.append((address, size))
        if address in self.registers:
            if self.fault == 'gate' and address == 0x40004030 and len(self.chunks) == 64:
                return bytes(4)
            return self.registers[address]
        if not (0 <= address < 65536 and size == 1024 and address % size == 0):
            raise AssertionError('Unexpected address/size')
        self.chunks.append(address)
        if self.fault == 'timeout' and len(self.chunks) == 4:
            raise TimeoutError('do not publish backend exception text')
        block = IMAGE[address:address+size]
        if self.fault == 'truncate' and len(self.chunks) == 12:
            return block[:-1]
        if self.fault == 'mismatch' and len(self.chunks) == 67:
            return bytes([block[0] ^ 1]) + block[1:]
        return block


class SessionTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def call(self, name, fixture, **kwargs):
        return run_session(self.root/name, fixture, board='synthetic',
                           probe='simulation only', tool='unit test', **kwargs)

    def rows(self, name):
        path = self.root/name/'session.jsonl'
        return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]

    def test_inspection_is_default(self):
        f = Fixture()
        evidence = self.call('inspect', f)
        self.assertEqual(evidence.product, REGISTER_BYTES[0x1007e0])
        self.assertEqual(f.requests, [(k, len(v)) for k,v in REGISTER_BYTES.items()])
        self.assertEqual(self.rows('inspect')[-1]['event'], 'inspection_complete')
        self.assertFalse((self.root/'inspect'/'main').exists())
        self.assertRaises(FileExistsError, self.call, 'inspect', f, backup=True)
        self.assertFalse(f.chunks)
        self.assertRaises(ValueError, self.call, 'invalid', f, backup='yes')

    def test_never_probe_past_bad_evidence(self):
        for addr, data in REGISTER_BYTES.items():
            for bad in (data[:-1], b'\xff' * len(data)):
                with self.subTest(addr=hex(addr), length=len(bad)):
                    f = Fixture()
                    f.registers[addr] = bad
                    name = f'{addr}-{len(bad)}'
                    self.assertRaises(ValueError, self.call, name, f, backup=True)
                    self.assertEqual(f.requests[-1][0], addr)
                    self.assertEqual(self.rows(name)[-1]['event'], 'stopped')
                    self.assertFalse(f.chunks)

    def test_protection_and_clock(self):
        for mode in (0x20, 0x40, 0x60, 1, 2, 3):
            f = Fixture()
            f.registers[0x40022000] = pack('<I', mode)
            self.assertRaises(ValueError, self.call, str(mode), f, backup=True)
            self.assertEqual(f.requests[-1][0], 0x40022000)
        f = Fixture()
        f.registers[0x40004030] = pack('<I', 0x30)
        self.assertRaises(ValueError, self.call, 'off', f, backup=True)
        self.assertEqual(f.requests[-1][0], 0x40004030)
        f = Fixture(dp=0x12345678)
        self.assertRaises(ValueError, self.call, 'dp', f, backup=True)
        self.assertFalse(f.requests)
        f = Fixture(mapped=False)
        self.assertRaises(ValueError, self.call, 'map', f, backup=True)
        self.assertFalse(f.chunks)

    def test_double_read(self):
        f = Fixture()
        report = self.call('pair', f, backup=True)
        self.assertEqual(f.chunks, list(range(0,65536,1024))*2)
        self.assertTrue(report['verified'])
        for row in report['reads']:
            self.assertEqual(row['sha256'], sha256(IMAGE).hexdigest())
        self.assertEqual(self.rows('pair')[-1]['event'], 'pair_verified')

    def test_transport_or_evidence_failure_never_retries(self):
        for fault, expected, error in [('timeout',4,TimeoutError), ('truncate',12,ValueError),
                                       ('gate',64,ValueError), ('mismatch',128,ValueError)]:
            f = Fixture(fault=fault)
            self.assertRaises(error, self.call, fault, f, backup=True)
            self.assertEqual(len(f.chunks), expected)
            self.assertEqual(self.rows(fault)[-1]['event'], 'stopped')
            self.assertNotIn('backend exception', str(self.rows(fault)))
            manifest = self.root/fault/'main'/'manifest.json'
            self.assertFalse(json.loads(manifest.read_text(encoding='utf8'))['verified'])


if __name__ == '__main__':
    unittest.main()
