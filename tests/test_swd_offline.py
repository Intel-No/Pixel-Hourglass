"""Offline simulation only. All archives live in a temporary test directory."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import dap_info_windows as hid
from tools.swd_id import identify_once
from tools.flash_archive import Evidence, archive_pair, validate


class Link(unittest.TestCase):
    def setUp(self):
        self.requests = []

    def reply(self, payload):
        self.requests.append(payload)
        data = {2: b'\x02\x01', 5: bytes.fromhex('05 01 01 77 14 c1 0b')}
        return data.get(payload[0], payload[:1]).ljust(64, b'\0')

    def test_cli_info_does_not_enable_swd(self):
        with patch.object(hid, '_session') as session:
            hid.query()
            session.assert_called_once_with(identify=False)

    def test_parameters_cannot_start_swd(self):
        with patch.object(hid, '_session') as session:
            hid.configure_probe_only()
            session.assert_called_once_with(identify=False, configure=True)
        self.assertRaises(ValueError, hid._session, identify=True, configure=True)
        self.assertEqual(len(hid._set_parameters(self.reply)), 2)
        self.assertEqual(self.requests, [
            bytes.fromhex('11 a0 86 01 00') + bytes(59), b'\x04' + bytes(63)])
        for bad in (bytes(64), b'\x11\xff' + bytes(62), b'\x11\x00'):
            with self.subTest(response=bad[:2]):
                self.requests.clear()
                def refused(payload):
                    self.requests.append(payload)
                    return bad
                self.assertRaises(RuntimeError, hid._set_parameters, refused)
                self.assertEqual(len(self.requests), 1)

    def test_input_sample_never_selects_an_output(self):
        with patch.object(hid, '_session') as session:
            hid.sample_pins_only()
            session.assert_called_once_with(identify=False, sample=True)
        self.assertRaises(ValueError, hid._session, identify=True, sample=True)
        sample = hid._sample_inputs(self.reply)
        self.assertEqual(self.requests, [b'\x10' + bytes(63)])
        self.assertEqual((sample['swclk'], sample['swdio']), (0, 0))
        for raw in (0x81, 0x82, 0x83):
            got = hid._sample_inputs(lambda _: bytes([16, raw]) + bytes(62))
            self.assertEqual((got['swclk'], got['swdio']), (raw & 1, (raw >> 1) & 1))
        self.assertRaises(RuntimeError, hid._sample_inputs, lambda _: bytes(64))

    def test_only_one_dp_read(self):
        self.assertEqual(identify_once(self.reply), 0x0bc11477)
        expected = ['11 a0 86 01 00', '02 01', '04 00 00 00 00 00', '13 00',
                    '12 40 ff ff ff ff ff ff ff 00', '05 00 01 02', '03']
        self.assertEqual(self.requests, [bytes.fromhex(s).ljust(64, b'\0') for s in expected])

    def test_negative_acks_and_malformed_replies(self):
        for reply in ('05 00 01', '05 01 02', '05 01 04', '05 01 07', '05 01 09',
                      '05 01 01 ff ff ff ff', 'ff', '05 01 01 00 00 00 00'):
            with self.subTest(reply=reply):
                self.setUp()

                def invalid(payload):
                    response = self.reply(payload)
                    if payload[0] == 5:
                        return bytes.fromhex(reply).ljust(64, b'\0')
                    return response

                self.assertRaises(RuntimeError, identify_once, invalid)
                self.assertEqual([x[0] for x in self.requests], [17, 2, 4, 19, 18, 5, 3])

    def test_timeout_no_retry(self):
        commands = [17, 2, 4, 19, 18, 5, 3]
        for index, stop in enumerate(commands):
            self.setUp()

            def timeout(payload):
                response = self.reply(payload)
                if payload[0] == stop:
                    raise TimeoutError()
                return response

            self.assertRaises(TimeoutError, identify_once, timeout)
            self.assertEqual([p[0] for p in self.requests],
                             commands[:index + 1] + ([] if stop in (17, 3) else [3]))


class Backup(unittest.TestCase):
    def setUp(self):
        self.evidence = Evidence(b'CW32L010F8U6' + bytes(4), 65536, 4096, 20, 2, 0, 127, True)
        self.blob = struct.pack('<II', 0x20001000, 0x101) + bytes(range(256))*255 + bytes(248)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / 'mock'
        self.requests = []

    def capture(self, *responses):
        answers = iter(responses)

        def read(address, size):
            self.requests.append((address, size))
            return next(answers)

        return archive_pair(self.dest, self.evidence, read, board='simulated',
                            probe='simulated', tool='unit test')

    def test_guards_before_any_read(self):
        original = self.evidence
        for key, invalid in dict(product=[b'CW32'], flash_bytes=[32768], ram_bytes=[0],
                                 pin_count=[16], ahben=[0, 0x30, 0xffffffff],
                                 cr1=[0x20, 0x40, 0x60, 1, 2, 3, 0xffffffff],
                                 sdkcfr=[0, 0x7f40, 0xffffffff],
                                 main_mapping_verified=[False, None]).items():
            for v in invalid:
                self.evidence = replace(original, **{key: v})
                self.assertRaises(ValueError, self.capture)
        self.assertEqual(self.requests, [])
        self.assertFalse(self.dest.exists())

    def test_two_reads_and_no_overwrite(self):
        result = self.capture(self.blob, self.blob)
        self.assertTrue(result['verified'] and result['byte_equal'] and result['sha256_equal'])
        for record in result['reads']:
            self.assertEqual(record['sha256'], hashlib.sha256(self.blob).hexdigest())
        self.assertRaises(FileExistsError, self.capture)
        self.assertEqual(self.requests, [(0, 65536)] * 2)

    def test_invalid_image(self):
        for data in [bytes(65536), b'\xff'*65536, self.blob[:32768]*2, self.blob[:8]+bytes(65528),
                     bytes(4)+self.blob[4:], self.blob[:4]+struct.pack('<I', 0x100)+self.blob[8:]]:
            self.assertRaises(ValueError, validate, data)

    def test_first_read_short(self):
        self.assertRaises(ValueError, self.capture, self.blob[:-1])
        self.assertEqual(len(self.requests), 1)
        self.assertFalse((self.dest / 'flash-2.bin').exists())

    def test_mismatch_keeps_both(self):
        self.assertRaises(ValueError, self.capture, self.blob, self.blob[:-1]+b'\x01')
        for n in (1, 2):
            self.assertEqual((self.dest / f'flash-{n}.bin').stat().st_size, 65536)
        report = json.loads((self.dest / 'manifest.json').read_text(encoding='utf8'))
        self.assertFalse(report['verified'] or report['byte_equal'] or report['sha256_equal'])


if __name__ == '__main__':
    unittest.main()
