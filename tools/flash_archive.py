"""Offline guards for a possible CW32L010F8U6. No device I/O or flash algorithm."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
from struct import unpack_from

FLASH_BYTES = 65536
RAM_BYTES = 4096
MODEL = 'CW32L010F8U6'


@dataclass(frozen=True)
class Evidence:
    """Only populate from validated reads. See backup/README.md for addresses."""
    product: bytes
    flash_bytes: int
    ram_bytes: int
    pin_count: int
    ahben: int
    cr1: int
    sdkcfr: int
    main_mapping_verified: bool

    def check(self):
        if self.product != MODEL.encode('ascii').ljust(16, b'\0'):
            raise ValueError("Unknown model or signature padding")
        if (self.flash_bytes, self.ram_bytes, self.pin_count) != (FLASH_BYTES, RAM_BYTES, 20):
            raise ValueError("Unexpected capacity or package")
        self.check_clock(self.ahben)
        self.check_mode(self.cr1)
        if self.sdkcfr != 0x007F or self.main_mapping_verified is not True:
            raise ValueError("Security library or main mapping uncertain")

    @staticmethod
    def check_clock(value):
        if type(value) is not int or not value & 2 or value & ~0x36:
            raise ValueError("Flash configuration clock off or unreliable AHBEN")

    @staticmethod
    def check_mode(value):
        if type(value) is not int or value & ~0x63:
            raise ValueError("Unreliable FLASH_CR1")
        if value & 0x60:
            raise ValueError("Read protection indicated. Stop.")
        if value != 0:
            raise ValueError("Flash not in read mode")


def validate(data):
    if not isinstance(data, bytes) or len(data) != FLASH_BYTES:
        raise ValueError("Invalid read length or type")
    if data[:FLASH_BYTES//2] == data[FLASH_BYTES//2:]:
        raise ValueError("Constant or mirrored data")
    sp, reset = unpack_from('<II', data)
    if not 0x20000000 < sp <= 0x20000000 + RAM_BYTES or sp % 4:
        raise ValueError("Unexpected initial stack pointer")
    if not reset & 1 or not 8 <= (reset & ~1) < FLASH_BYTES:
        raise ValueError("Invalid Thumb reset vector")
    if len(set(data[8:])) <= 1:
        raise ValueError("Missing program data")
    return hashlib.sha256(data).hexdigest()


def archive_pair(folder, evidence, read_flash, *, board, probe, tool):
    """Call a reviewed reader twice, never copy the first result. No default reader.

    Supply a NEW directory, board revision, probe identity/firmware and tool/version/
    settings. A transport error, short read or inconsistency must end the session.
    Raw partial results remain in place and never count as verified backups.
    """
    evidence.check()
    if not all(isinstance(s, str) and s.strip() for s in (board, probe, tool)):
        raise ValueError("Missing session metadata")
    path = Path(folder)
    path.mkdir(exist_ok=False)
    records = []
    session = dict(model=MODEL, board=board, probe=probe, tool=tool, region='main_flash',
                   start=0, end_inclusive=FLASH_BYTES-1, expected_size=FLASH_BYTES,
                   sram_bytes=RAM_BYTES, excluded=['OTP', 'boot', 'UID', 'other configuration'],
                   reads=records, byte_equal=False, sha256_equal=False, verified=False)
    try:
        for n in (1, 2):
            raw = path / f'flash-{n}.bin'
            record = dict(file=raw.name, started=datetime.now().astimezone().isoformat())
            records.append(record)
            data = read_flash(0, FLASH_BYTES)
            if not isinstance(data, bytes):
                raise ValueError("Reader must return immutable bytes")
            with raw.open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            stored = raw.read_bytes()
            record.update(size=len(stored), sha256=hashlib.sha256(stored).hexdigest(),
                          ended=datetime.now().astimezone().isoformat())
            if stored != data:
                raise IOError("Saved data differs from read")
            validate(stored)
        first, second = ((path / r['file']).read_bytes() for r in records)
        session['byte_equal'] = first == second
        session['sha256_equal'] = (validate(first) == records[0]['sha256']
                                   == records[1]['sha256'] == validate(second))
        if not session['byte_equal'] or not session['sha256_equal']:
            raise ValueError("Independent reads disagree")
        session['verified'] = True
    except Exception as error:
        session['failure'] = type(error).__name__
        raise
    finally:
        with (path / 'manifest.json').open('x', encoding='utf-8') as file:
            json.dump(session, file, indent=2, ensure_ascii=False)
            file.write('\n')
    return session
