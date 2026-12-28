"""Offline checks only. Loading the module does not open a USB interface."""
from pathlib import Path
import runpy
import unittest

tool = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/dap_info_windows.py"))
report, parse = tool["report"], tool["parse"]


def reply(data):
    return (bytes([0, 0, len(data)]) + data).ljust(65, b"\0")


class DapInfoTest(unittest.TestCase):
    def test_request_allowlist(self):
        self.assertEqual(set(tool["FIELDS"]), {4, 9, 240, 254, 255})
        for field in tool["FIELDS"]:
            self.assertEqual(report(field, 65), bytes([0, 0, field]) + bytes(62))
        self.assertRaises(ValueError, report, 3, 65)
        self.assertRaises(ValueError, report, 9, 64)

    def test_version_and_optional_firmware(self):
        self.assertEqual(parse(4, reply(b"1.0\0")), "1.0")
        self.assertIsNone(parse(9, reply(b"")))

    def test_capability_flags(self):
        for flags in range(4):
            for data in [bytes([flags]), bytes([flags, 0])]:
                got = parse(240, reply(data))
                self.assertEqual(got["swd"], bool(flags & 1))
                self.assertEqual(got["jtag"], bool(flags & 2))

    def test_limits(self):
        self.assertEqual(parse(255, reply(bytes([64, 0]))), 64)
        self.assertEqual(parse(254, reply(bytes([32]))), 32)

    def test_invalid_response(self):
        self.assertRaises(ValueError, parse, 4, b"hi")
        self.assertRaises(ValueError, parse, 4, bytes([0, 1, 0]) + bytes(62))
        self.assertRaises(ValueError, parse, 240, bytes([0, 0, 90]) + bytes(62))
        self.assertRaises(ValueError, parse, 255, reply(b"a"))


if __name__ == "__main__":
    unittest.main()
