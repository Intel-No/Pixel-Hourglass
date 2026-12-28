"""C1 scheduler layout checked against Arm ELF DWARF and tests/check_cw32_headers.c."""
from struct import Struct

# Two PH_Time records, short enums, alignment padding, then since_ms.
_LAYOUT = Struct('<10iBB2xI')


def decode_scheduler(raw):
    v = _LAYOUT.unpack(raw)
    return dict(last_success=v[:5], pending=v[5:10], state=v[10],
                fault=v[11], since_ms=v[12])
