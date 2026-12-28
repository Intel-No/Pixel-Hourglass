"""Local build inputs for C1-0266 Rev A1.4 only. Never modify the captures."""
from pathlib import Path
from hashlib import sha256

BASE = Path(__file__).resolve().parents[1]
PAIR = BASE / 'backup' / 'C1-0266-A14-20261215-000220-741015' / 'target' / 'main'
IMAGE = '0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71'
# Native command order 20..24, 56 bytes each. See docs/C1-DISPLAY.md.
TABLES = ((0xb04c, 0xb12c, 0xafdc, 0xb0bc, 0xaf6c),
          (0xb084, 0xb164, 0xb014, 0xb0f4, 0xafa4))


def extract(folder):
    image = (PAIR / 'flash-1.bin').read_bytes()
    if (len(image) != 65536 or sha256(image).hexdigest() != IMAGE or
            image != (PAIR / 'flash-2.bin').read_bytes()):
        raise ValueError('Wrong board image or mismatched backups')
    profiles = []
    for addresses in TABLES:
        blocks = [image[start:start+56] for start in addresses]
        if any(len(t) != 56 or len(set(t)) < 2 for t in blocks):
            raise ValueError('Invalid waveform')
        print('Local waveform SHA-256:', sha256(b''.join(blocks)).hexdigest())
        profiles.append('{\n' + ',\n'.join('{' + ','.join(map(str, t)) + '}' for t in blocks) + '\n}')
    header = 'static const uint8_t c1_wave[2][5][56] = {\n' + ',\n'.join(profiles) + '\n};\n'
    (folder / 'c1_wave_local.h').write_text(header, encoding='ascii')
