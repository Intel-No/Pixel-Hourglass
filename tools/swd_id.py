"""First SW-DP identification only. No USB access at import or on direct execution.

CW32L010 UM Rev 1.2 sections 23.3.2, 23.3.4. Native SWD, not a JTAG switch.
exchange takes and returns a 64-byte CMSIS-DAP payload (no HID report ID).
The function has no address, file, command, speed, reset or write parameters.
"""
from contextlib import contextmanager
from struct import pack

CLOCK_HZ = 100_000
EXPECTED_DP = 0x0BC11477
CLOCK = b'\x11' + pack('<I', CLOCK_HZ)
CONNECT_SWD = b'\x02\x01'
NO_RETRIES = b'\x04' + bytes(5)
CONFIGURE_SWD = b'\x13\x00'
# 56 high clocks, then 8 low clocks. This resets the SW-DP line, not the MCU.
LINE_IDLE = b'\x12\x40' + b'\xff' * 7 + b'\x00'
READ_DP_ID = b'\x05\x00\x01\x02'  # DAP index 0, count 1, DP read A[3:2] = 0
RELEASE = b'\x03'


def identify_once(exchange):
    with active_port(exchange) as identity:
        return identity


@contextmanager
def active_port(exchange):
    """Keep the same SWD transaction context until the caller releases it."""
    def command(request, status=0):
        response = exchange(request.ljust(64, b'\0'))
        if len(response) != 64 or response[:2] != bytes((request[0], status)):
            raise RuntimeError(f'Invalid response to CMSIS-DAP {request[0]:02x}: '
                               f'{response[:3].hex()}')
        return response

    command(CLOCK)
    try:
        command(CONNECT_SWD, 1)
        command(NO_RETRIES)
        command(CONFIGURE_SWD)
        command(LINE_IDLE)
        answer = command(READ_DP_ID, 1)
        if answer[2] != 1:
            raise RuntimeError(f'Bad SWD ACK or protocol error: 0x{answer[2]:02x}')
        value = int.from_bytes(answer[3:7], 'little')
        if value != EXPECTED_DP:
            raise RuntimeError(f'Unexpected SW-DP ID 0x{value:08x}')
        yield value
    finally:
        # De-initialize probe pins, including after a failed connect. Never retry.
        command(RELEASE)
