"""C1-0266 Rev A1.4 sampling of factory settings. Requires a live user grant.
UM Rev 1.2 tables 4-9, 8-4 and register maps for RTC and SPI.
No data FIFO, interrupt flags, clock writes, reset, core halt or Flash image.
"""
from datetime import datetime
import json
from pathlib import Path
from .cw32_memap import _Port, _DP_SELECT, _AP_TAR_W, _AP_DRW_R, TransferError
from .cw32_session import PRODUCT, FLASH_SIZE, RAM_SIZE, PINS, MODEL, AHBEN
from .swd_id import active_port

_SYS = {'CR0': 0x40004000, 'CR1': 0x40004004, 'CR2': 0x40004008,
        'AHBEN': AHBEN, 'APBEN2': 0x40004034, 'APBEN1': 0x40004038}
_GPIO = {'DIR': 0, 'PUR': 0x10, 'AFRL': 0x18, 'ANALOG': 0x1c, 'IDR': 0x50}
_GROUPS = (
    ('GPIOA', 'AHBEN', 16, 0x48000000, _GPIO),
    ('GPIOB', 'AHBEN', 32, 0x48000100, _GPIO),
    ('RTC', 'APBEN2', 2, 0x40004400, {'CR0': 4, 'CR1': 8, 'PSC': 0x40}),
    ('SPI', 'APBEN1', 4, 0x40000800, {'CR1': 0, 'CR2': 4}),
)


def _read(port, *, clock_check=False):
    for addr, data in ((PRODUCT, MODEL.encode().ljust(16, bytes(1))),
                       (FLASH_SIZE, (65536).to_bytes(4, 'little')),
                       (RAM_SIZE, (4096).to_bytes(2, 'little')), (PINS, bytes([20]))):
        if port.read_region(addr, len(data)) != data:
            raise TransferError('Chip identity changed')
    port.trace('identity', model=MODEL)
    port._setup_reg(_DP_SELECT, 0)
    port._configure_size(4, increment=False)

    def word(address):
        port._setup_reg(_AP_TAR_W, address)
        value = port._read_reg(_AP_DRW_R)
        port._status()
        return value

    config = {key: word(address) for key, address in _SYS.items()}
    port.trace('SYSCTRL', **{k: hex(v) for k, v in config.items()})
    if clock_check:
        # Diagnostic address is specific to the 041a3e35 retained-RTC image.
        from time import sleep
        for n in range(3):
            if n:
                sleep(1.25)
            port.trace('startup', index=n, LSE=hex(word(0x40004024)),
                       CR1=hex(word(0x40004004)), CR2=hex(word(0x40004008)),
                       system_hz=word(0x20000000), diagnostic=word(0x20000008))
            if not config['APBEN2'] & 2:
                port.trace('RTC', skipped='clock off')
                break
            if not word(_SYS['APBEN2']) & 2:
                raise TransferError('RTC clock gate changed')
            def rtc(offset):
                return hex(word(0x40004400 + offset))
            # UM 10.3.6. Keep both samples, never latch or set ACCESS.
            port.trace('rtc_check', CR0=rtc(4), CR1=rtc(8), PSC=rtc(0x40),
                       IER=rtc(0x30), date=[rtc(0x14),rtc(0x14)],
                       time_pair=[rtc(0x18),rtc(0x18)], date_end=rtc(0x14))
            if not word(_SYS['APBEN2']) & 2:
                raise TransferError('RTC clock gate changed')
        return
    for group, gate, mask, base, fields in _GROUPS:
        if not config[gate] & mask:
            port.trace(group, skipped='clock off')
            continue
        if not word(_SYS[gate]) & mask:
            raise TransferError('Peripheral clock changed')
        values = {k: hex(word(base + offset)) for k, offset in fields.items()}
        if not word(_SYS[gate]) & mask:
            raise TransferError('Peripheral clock changed')
        port.trace(group, **values)


def observe(logfile, exchange, info, *, clock_check=False):
    with Path(logfile).open('x', encoding='utf8') as stream:
        def trace(event, **fields):
            row = dict(time=datetime.now().astimezone().isoformat(), event=event, **fields)
            stream.write(json.dumps(row) + '\n')
            stream.flush()

        trace('probe', info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as identity:
                trace('dp_id', value=hex(identity))
                port = _Port(exchange, trace)
                try:
                    port.begin()
                    _read(port, clock_check=clock_check)
                finally:
                    port.release()
        except Exception as error:
            trace('stopped', error=type(error).__name__)
            raise
        trace('disconnected')
