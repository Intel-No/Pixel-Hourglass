"""Single authorized C1 screen recovery in fa27056f, no CLI."""
from datetime import datetime
from struct import pack
from time import sleep, monotonic
import json
from . import c1_time as rtc, c1_five_flash as five
from .c1_commission import RAM, DHCSR, ROOT, require, _Port, active_port
from .cw32_memap import _AP_TAR_W


def recover(p):
    for a, data in ((rtc.PRODUCT, rtc.MODEL.encode().ljust(16, bytes(1))),
                    (rtc.FLASH_SIZE, (65536).to_bytes(4, 'little')),
                    (rtc.RAM_SIZE, (4096).to_bytes(2, 'little')), (rtc.PINS, bytes([20])),
                    (0xe000ed08, bytes(4))):
        require(p.read_region(a, len(data)) == data, 'Target mismatch')
    code = b''.join(p.read_region(a, 1024) for a in range(0, 11264, 1024))
    require(code == five.sources()[1][:11264], 'Prior image or tail mismatch')
    p._configure_size(4, increment=False)
    rtc.config(p)
    now, s = rtc.sample(p, display_fix='fa27056f')
    require(s['state'] == 4 and s['diag'] == 5 and s['stage'] == 6 and
            s['failures'] == 2 and s['attempts'] == 1 and not s['spi'] and
            s['pending'] == (2026, 12, 18, 21, 6) and s['fault'] == 2 and
            not s['reset_phase'] and not s['minute_event'] and s['tick'] == 4000,
            'Not the observed stop')
    require(not rtc.word(p, DHCSR) & 0x20a000f and
            not any(rtc.word(p, RAM+i) for i in (20, 44, 48, 52, 64, 68, 72, 188)) and
            rtc.word(p, 0x48000150) & 12 == 12 and rtc.word(p, 0x48000050) & 12 == 8,
            'Key, calendar or display changed')
    # One BACK_LONG queue entry then wake the sleep_event loop. No GPIO writes.
    rtc.select(p, RAM+52)
    p.trace('recovery_submit', rtc=now.isoformat(), queued=4, edge=1)
    p._request(pack('<BBBBIBIBI', 5, 0, 3, 0x0d, 4, _AP_TAR_W, RAM+48, 0x0d, 1), 3)
    p._status()
    end = monotonic()+50
    while monotonic() < end:
        sleep(1.5)
        require(not rtc.word(p, DHCSR) & 0x20a000f, 'Reset during observation')
        now, s = rtc.sample(p, display_fix='fa27056f')
        if s['state'] in (0, 4) and not s['spi']:
            p.trace('recovery_end', rtc=now.isoformat(), **s)
            return
    p.trace('observation_end')


def session(exchange, info, operation):
    require(operation == 'fa27056f-panel-once' and info['product']=='CMSIS-DAP_LU'
            and datetime.now(rtc.BJ).date().isoformat() == five.DAY, 'Session mismatch')
    path = ROOT/'docs'/('SWD-C1-'+operation+'-'+five.DAY+'.jsonl')
    with path.open('x', encoding='utf8') as out:
        def trace(event, **kw):
            row = dict(beijing=datetime.now(rtc.BJ).isoformat(), event=event, **kw)
            out.write(json.dumps(row)+'\n')
            out.flush()
            print(event, kw, flush=True)
        trace('probe',info=info)
        try:
            with active_port(exchange) as ident:
                trace('dp_id',value=hex(ident))
                p = _Port(exchange, trace)
                try:
                    p.begin()
                    recover(p)
                finally:
                    p.release()
        except Exception as error:
            trace('stopped', error=str(error))
            raise
        trace('disconnected')
