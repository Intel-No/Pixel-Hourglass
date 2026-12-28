"""Compile and inspect RAM-only C1 callbacks offline. No HID access."""
from hashlib import sha256
import os
from pathlib import Path
from subprocess import check_output

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'build/cw32'
ARCHIVE = BASE/'commission/24ec12e3/c1-periodic.elf'
OUT = BASE/'wait-trial'
ADDRESS = 0x20000200


def build(config=False, *, guard=False, recovery=False, detail=False, fields=False, light=False, once=False):
    if once and not fields:
        raise ValueError('One frame requires the fields guard')
    if light and not fields:
        raise ValueError('Keep the active low-voltage checks')
    if fields and not detail:
        raise ValueError('The field check needs a full trace')
    if detail and not recovery:
        raise ValueError('Extended trace is for the offline recovery model')
    if recovery and not guard:
        raise ValueError('Recovery needs the guard')
    if guard and config:
        raise ValueError('Separate trial builds')
    stem = 'guard' if guard else ('config' if config else 'wait')
    output = 'guard-detail' if detail else ('guard-recovery' if recovery else stem)
    addr_code = 0x20000300 if config or guard else ADDRESS
    if fields:
        addr_code, output = 0x20000540, 'guard-fields'
    if once:
        output = 'guard-once'
    if light:
        addr_code, output = 0x20000240, 'guard-light-once' if once else 'guard-light'
    OUT.mkdir(exist_ok=True)
    env = dict(os.environ, TMP=str(OUT), TEMP=str(OUT), LC_ALL='C')
    for key in ('CPATH','C_INCLUDE_PATH','COMPILER_PATH','GCC_EXEC_PREFIX','LIBRARY_PATH'):
        env.pop(key, None)

    def tool(name, *args):
        return check_output([BASE/'gcc/bin'/f'arm-none-eabi-{name}.exe', *args],
                            cwd=OUT, env=env).decode().strip()

    archive = BASE/'commission/268c2265/c1-minute.elf' if guard else ARCHIVE
    digest = ('268c2265f5507fe64804ac1664e6f7b87a7d8d80a438faa0179c94faef6b34a5' if guard else
              '24ec12e3d8a51812b1bed82e612f609eb92fc277ac4133b7aade50d93ec71f5b')
    if detail:
        archive = BASE/'commission/45d4b676/c1-sleep.elf'
        digest = '45d4b676f8114d3eab14a52c69e66212e668427c5ad724efee65b885c313fba8'
    if tool('gcc','-dumpfullversion') != '14.3.1' or sha256(archive.read_bytes()).hexdigest()!=digest:
        raise ValueError('Compiler or reference ELF changed')
    expected = {'tick_period':0x17c, 'sleep_event.lto_priv.0':0x1fc, 'tick_ms':12,
                'elapsed_ms':16,'minute':20,'editor':24,'edge':48,'queued':52,'keys':56,
                'app':76,'panel':204,'__bss_end':488,'__stack_top':4096}
    symbols = {s[2]:int(s[0],16) for row in tool('nm','-n',archive).splitlines()
               if len(s:=row.split()) == 3}
    expected['status'] = 0xb80
    if light:
        expected['sleep_event.lto_priv.1'] = 0x34c
    for name, offset in expected.items():
        addr = offset if name in ('tick_period','sleep_event.lto_priv.0','sleep_event.lto_priv.1','status') else offset+0x20000000
        if symbols.get(name) != addr:
            raise ValueError(name)
    tool('gcc','-mcpu=cortex-m0plus','-mthumb','-mfloat-abi=soft','-std=c11','-Os',
         *(['-DC1_GUARD_RECOVERY'] if recovery else []),
         *(['-DC1_GUARD_DETAIL'] if detail else []),
         *(['-DC1_GUARD_FIELDS'] if fields else []),
         *(['-DC1_GUARD_ONCE'] if once else []),
         *(['-DC1_GUARD_LIGHT'] if light else []),
         '-ffreestanding','-fno-unwind-tables','-nostdlib','-Wall','-Wextra','-Werror',
         '-isystem',BASE/'sdk/Libraries/inc','-isystem',BASE/'cmsis-5.9.0',
         ROOT/f'firmware/c1_{stem}_trial.c', f'-Wl,-e,c1_trial_{stem},-Ttext={addr_code:#x}',
         '-Wl,--fatal-warnings','-o',output+'.elf')
    if tool('nm','-u',output+'.elf') or tool('nm','--defined-only',output+'.elf').splitlines().count(
            f'{addr_code:08x} T c1_trial_{stem}') != 1:
        raise ValueError('Entry or dependencies')
    tool('objcopy','-O','binary',output+'.elf',output+'.bin')
    blob = (OUT/(output+'.bin')).read_bytes()
    asm = tool('objdump','-d',output+'.elf')
    print(asm)
    if light:
        power, = [int(row.split()[0],16) for row in tool('nm','--defined-only',output+'.elf').splitlines()
                  if row.endswith(' T c1_power_wait')]
        if not addr_code < power < addr_code+len(blob) or power%2:
            raise ValueError('Power entry')
    limit = 0x20000500-addr_code if light else (512 if config or guard else 256)
    if (not 0 < len(blob) <= limit or len(blob)%4
            or asm.count('wfi') != int(stem=='wait')
            or 'bkpt' in asm or 'svc' in asm or addr_code+len(blob)>symbols['__stack_top']-2048):
        raise ValueError('Trial image bounds or instruction check')
    print(len(blob),sha256(blob).hexdigest())


if __name__ == '__main__':
    build()
    build(config=True)
    build(guard=True)
    build(guard=True,recovery=True)
    build(guard=True,recovery=True,detail=True)
    build(guard=True,recovery=True,detail=True,fields=True)
    build(guard=True,recovery=True,detail=True,fields=True,light=True)
