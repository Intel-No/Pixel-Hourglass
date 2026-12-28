"""CW32L010 read-only workflow. No USB backend, no port setup and no auto-connect.

A reviewed adapter must supply the DP identity, exact byte reads and independent
mapping confirmation for the same live session. Tests supply only synthetic input.
"""
from datetime import datetime
import json
from pathlib import Path
from typing import Protocol

from .flash_archive import Evidence, FLASH_BYTES, MODEL, RAM_BYTES, archive_pair
from .swd_id import EXPECTED_DP

# CW32L010 UM 1.2, table 2-1, sections 4.7.11, 7.10 and 24.
# Kept in sync with tests/check_cw32_headers.c. Do not read neighboring UID/OTP.
PRODUCT = 0x001007E0
FLASH_SIZE = 0x001007D8
RAM_SIZE = 0x001007D6
PINS = 0x001007D5
AHBEN = 0x40004030
CR1 = 0x40022000
SDKCFR = 0x40022070
CHUNK = 1024  # transport must further split as required by packet/port limits


class Reader(Protocol):
    def dp_id(self) -> int: ...
    def read(self, address: int, count: int) -> bytes: ...
    def main_mapping_verified(self) -> bool: ...


def _inspect(reader, record):
    def field(label, address, length):
        raw = reader.read(address, length)
        if not isinstance(raw, bytes) or len(raw) != length:
            raise ValueError(f'Invalid {label} response')
        record(label, address=hex(address), raw=raw.hex())
        return raw

    def number(label, address, length=4):
        return int.from_bytes(field(label, address, length), 'little')

    product = field('product', PRODUCT, 16)
    if product != MODEL.encode('ascii').ljust(16, b'\0'):
        raise ValueError('Unexpected model')
    flash = number('flash_bytes', FLASH_SIZE)
    if flash != FLASH_BYTES:
        raise ValueError('Unexpected Flash size')
    ram = number('ram_bytes', RAM_SIZE, 2)
    if ram != RAM_BYTES:
        raise ValueError('Unexpected RAM size')
    pins = number('pin_count', PINS, 1)
    if pins != 20:
        raise ValueError('Unexpected pin count')

    clock = number('ahben', AHBEN)
    Evidence.check_clock(clock)
    cr1 = number('flash_cr1', CR1)
    Evidence.check_mode(cr1)
    sdk = number('flash_sdkcfr', SDKCFR)
    if sdk != 0x7F:
        raise ValueError('Security library not confirmed inactive')
    mapped = reader.main_mapping_verified()
    record('main_mapping', confirmed=mapped is True)
    result = Evidence(product, flash, ram, pins, clock, cr1, sdk, mapped)
    result.check()
    return result


def run_session(directory, reader: Reader, *, board, probe, tool, backup=False):
    """Default is inspection only. Never overwrite a directory or retry a failure."""
    if type(backup) is not bool or not all(isinstance(x, str) and x.strip()
                                            for x in (board, probe, tool)):
        raise ValueError('Missing metadata or invalid backup choice')
    path = Path(directory)
    path.mkdir(exist_ok=False)
    with (path / 'session.jsonl').open('x', encoding='utf8') as log:
        def record(event, **details):
            row = dict(time=datetime.now().astimezone().isoformat(), event=event, **details)
            log.write(json.dumps(row, ensure_ascii=False) + '\n')
            log.flush()

        record('start', board=board, probe=probe, tool=tool, backup=backup)
        try:
            dp = reader.dp_id()
            if type(dp) is not int or not 0 <= dp <= 0xffffffff:
                raise ValueError('Invalid DP ID response')
            record('dp_id', value=hex(dp))
            if dp != EXPECTED_DP:
                raise ValueError('Unexpected debug port')
            evidence = _inspect(reader, record)
            if not backup:
                record('inspection_complete', model=MODEL)
                return evidence

            def capture(address, size):
                if (address, size) != (0, FLASH_BYTES):
                    raise ValueError('Outside main Flash')
                # Check again immediately before each independent pass. Never
                # reuse bytes from a previous pass or proceed on a changed gate.
                if _inspect(reader, record) != evidence:
                    raise ValueError('Pre-read evidence changed')
                data = bytearray()
                for offset in range(0, size, CHUNK):
                    record('chunk', address=hex(offset), size=CHUNK)
                    block = reader.read(offset, CHUNK)
                    if not isinstance(block, bytes) or len(block) != CHUNK:
                        raise ValueError(f'Invalid main Flash response at {offset:#x}')
                    data.extend(block)
                if _inspect(reader, record) != evidence:
                    raise ValueError('Post-read evidence changed')
                return bytes(data)

            result = archive_pair(path / 'main', evidence, capture,
                                  board=board, probe=probe, tool=tool)
            record('pair_verified', sha256=result['reads'][0]['sha256'])
            return result
        except Exception as exc:
            # Never include arbitrary backend exception strings or Flash data.
            record('stopped', error=type(exc).__name__)
            raise
