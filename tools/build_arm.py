"""Build the application and optional C1 bench ELF locally. Never accesses USB."""
import argparse
from hashlib import sha256
import struct
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'build' / 'cw32'
LIB = BASE / 'sdk' / 'Libraries'
CMSIS = BASE / 'cmsis-5.9.0'
APP = ('core', 'font', 'hourglass', 'refresh', 'ui', 'app', 'editor')
BOARD = ('c1_0266', 'c1_pixels')
VENDOR = ('digitalsign', 'gpio', 'spi', 'rtc', 'pwr', 'sysctrl')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bringup', action='store_true', help='link the C1 button and timekeeping bench ELF')
    parser.add_argument('--batch', action='store_true', help='separate 48-line transfer candidate (requires --bringup)')
    parser.add_argument('--minute', action='store_true', help='C1 partial minute updates, full on hour change')
    parser.add_argument('--sleep', action='store_true', help='ordinary Sleep during C1 minute waits')
    parser.add_argument('--nodisp', action='store_true', help='verification build: RTC only, never drive the panel')
    args = parser.parse_args()
    if args.batch and not args.bringup:
        parser.error('--batch requires --bringup')
    if args.minute and (args.batch or not args.bringup):
        parser.error('--minute requires --bringup and cannot be combined with --batch')
    if args.sleep and not args.minute:
        parser.error('--sleep requires --bringup --minute')
    if args.nodisp and (args.batch or args.sleep or not args.minute or not args.bringup):
        parser.error('--nodisp requires --bringup --minute, without --batch or --sleep')
    OBJ = BASE / ('obj-nodisp' if args.nodisp else 'obj-sleep' if args.sleep else 'obj-minute' if args.minute else 'obj-batch' if args.batch else 'obj')
    matches = list((BASE / 'gcc').glob('bin/arm-none-eabi-gcc.exe'))
    if len(matches) != 1:
        raise SystemExit("Expected exactly one verified Arm GNU toolchain under build/cw32/gcc")
    bindir = matches[0].parent
    OBJ.mkdir(exist_ok=True)
    env = dict(os.environ, TMP=str(OBJ), TEMP=str(OBJ), LC_ALL='C')
    for name in ('CPATH', 'C_INCLUDE_PATH', 'COMPILER_PATH', 'GCC_EXEC_PREFIX', 'LIBRARY_PATH'):
        env.pop(name, None)

    def run(name, *args):
        result = subprocess.run([bindir / f'arm-none-eabi-{name}.exe', *args],
                                cwd=OBJ, env=env, stdout=subprocess.PIPE, check=True)
        return result.stdout.decode('utf-8', errors='replace').replace('\r', '').strip()

    if run('gcc', '-dumpmachine') != 'arm-none-eabi' or run('gcc', '-dumpfullversion') != '14.3.1':
        raise SystemExit("Unexpected compiler target or version")
    print(run('gcc', '--version').splitlines()[0])
    flags = ['-mcpu=cortex-m0plus', '-mthumb', '-mfloat-abi=soft', '-std=c99', '-Os',
             '-ffreestanding', '-ffunction-sections', '-fdata-sections', '-fstack-usage',
             '-Wall', '-Wextra', '-Werror', '-c']
    if args.batch:
        flags.append('-DPH_C1_BATCH')
    if args.minute:
        flags.append('-DPH_C1_MINUTE')
    if args.sleep:
        flags.append('-DPH_C1_SLEEP')
    if args.nodisp:
        flags.append('-DPH_NO_DISPLAY')
    for name in APP:
        run('gcc', *flags, '-pedantic', '-Wconversion', '-Wshadow',
            ROOT / 'firmware' / (name + '.c'), '-o', name + '.o')
    print("Application objects only (bytes, before linking)")
    print(run('size', *(name + '.o' for name in APP)))
    includes = ['-I', LIB / 'inc', '-isystem', CMSIS]
    run('gcc', *flags, *includes, '-I', ROOT / 'firmware', ROOT / 'tests' / 'check_cw32_headers.c',
        '-o', 'check_cw32_headers.o')
    print('CW32 header layout and HAL include check passed')
    board = BOARD
    if args.bringup:
        # The default portable build never needs a private firmware backup.
        import importlib.util
        spec = importlib.util.spec_from_file_location('c1_waveforms', ROOT / 'tools/c1_waveforms.py')
        inputs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inputs)
        inputs.extract(OBJ)
        board = (*BOARD, 'c1_panel')
    for name in board:
        run('gcc', *flags, '-Wconversion', '-Wshadow', '-isystem', LIB / 'inc',
            '-isystem', CMSIS, '-I', OBJ, ROOT / 'firmware' / (name + '.c'), '-o', name + '.o')
    print('C1-0266 Rev A1.4 board objects')
    print(run('size', *(n + '.o' for n in board)))
    for name in VENDOR:
        stem = 'cw32l010_' + name
        # V1.1.0 RTC_AWT_PSC_set checks uint8_t <= 255. Leave that warning visible.
        vendor_flags = ['-Wno-error=type-limits'] if name == 'rtc' else []
        run('gcc', *flags, *includes, *vendor_flags, LIB / 'src' / (stem + '.c'), '-o', stem + '.o')
    print("CW32L010 library compile checks:", ', '.join(VENDOR))
    for name in (*APP, *board, *('cw32l010_' + n for n in VENDOR)):
        attrs = run('readelf', '-A', name + '.o')
        if 'Tag_CPU_arch: v6S-M' not in attrs or 'Tag_THUMB_ISA_use: Thumb-1' not in attrs:
            raise SystemExit(f'Unexpected architecture for {name}: {attrs}')
    archive = 'libpixel_hourglass.a'
    temporary = archive + '.tmp'
    (OBJ / temporary).unlink(missing_ok=True)
    run('ar', 'rcsD', temporary, *(n + '.o' for n in APP))
    if run('ar', 't', temporary).splitlines() != [n + '.o' for n in APP]:
        raise SystemExit('Unexpected archive members')
    # Resolve the application modules together without selecting a memory map,
    # startup file, reset handler, runtime or board. Do not emit a firmware image.
    check = 'check_app.rel'
    run('ld', '-r', '--whole-archive', temporary, '--no-whole-archive', '-o', check)
    missing = {line.split()[-1] for line in run('nm', '-u', check).splitlines()}
    unexpected = missing - {'memset', 'memcpy', '__aeabi_idiv', '__aeabi_idivmod', '__gnu_thumb1_case_uqi'}
    if unexpected:
        raise SystemExit('Unresolved application dependencies: ' + str(sorted(unexpected)))
    print('Relocatable link passed. Runtime symbols:', ', '.join(sorted(missing)))
    print(run('size', check))
    (OBJ / temporary).replace(OBJ / archive)
    print('Verified Arm v6S-M / Thumb-1 archive:', archive)
    # Keep the portable archive unchanged. Check the board/App boundary too.
    board_check = 'check_c1_panel.rel' if args.bringup else 'check_c1_0266.rel'
    # Resolve Cortex-M0+ Thumb switch helpers, division and C memory primitives
    # from this compiler's matching multilib, with no default startup files.
    run('gcc', '-mcpu=cortex-m0plus', '-mthumb', '-mfloat-abi=soft', '-nostdlib', '-r',
        check, *(name + '.o' for name in board), '-lgcc', '-lc_nano', '-lgcc', '-o', board_check)
    unresolved = run('nm', '-u', board_check)
    if unresolved:
        raise SystemExit('Unresolved C1-0266 symbols: ' + unresolved)
    print('C1-0266 runtime link passed, no unresolved symbols')
    print(run('size', board_check))
    if not args.bringup:
        print('No boot image, no USB or device access.')
        return

    run('gcc', *flags, *includes, LIB / 'src/system_cw32l010.c', '-o', 'system.o')
    # The firmware link uses LTO on project sources only. Keep the archive,
    # relocatable checks and vendor binaries independent of the LTO plugin.
    linked = []
    for name in ('c1_bringup', *board, *APP):
        obj = name + '.bench.o'
        run('gcc', *flags, '-flto', '-g', '-Wconversion', '-Wshadow', '-isystem', LIB / 'inc',
            '-isystem', CMSIS, '-I', OBJ, ROOT / 'firmware' / (name + '.c'), '-o', obj)
        linked.append(obj)
    # Keep the first, actually programmed image separate from future builds.
    stem = 'c1-nodisp' if args.nodisp else 'c1-sleep' if args.sleep else 'c1-minute' if args.minute else 'c1-batch' if args.batch else 'c1-periodic'
    image = stem + '.elf'
    stage = stem + '.pending.elf'
    run('gcc', '-mcpu=cortex-m0plus', '-mthumb', '-mfloat-abi=soft', '-nostdlib',
        *(['-Wl,--defsym=c1_keep_reset=1'] if args.minute else []),
        '-T', ROOT / 'firmware/c1_0266.ld', '-Wl,--gc-sections,--fatal-warnings',
        '-Os', '-flto', '-Wl,-Map=' + stem + '.map', *linked, 'system.o', 'cw32l010_sysctrl.o',
        '-lgcc', '-lc_nano', '-lgcc', '-o', stage)
    if run('nm', '-u', stage):
        raise SystemExit('Unresolved symbols in bench ELF')
    syms = {p[2]: int(p[0], 16) for line in run('nm', '-n', stage).splitlines()
            if len(p := line.split()) == 3}
    run('objcopy', '-O', 'binary', '-j', '.vectors', stage, 'vectors.check')
    words = struct.unpack('<48I', (OBJ / 'vectors.check').read_bytes())
    for slot, name in [(1, 'Reset_Handler'), (15, 'SysTick_Handler'), (18, 'RTC_IRQHandler'), (22, 'GPIOB_IRQHandler')]:
        if words[slot] != syms[name] | 1:
            raise SystemExit('Invalid vector: ' + name)
    if (words[0] != 0x20001000 or any(v and (v % 2 == 0 or v < 193 or v >= 0xfe00)
                                     for v in words[1:]) or syms['c1_vectors'] != 0):
        raise SystemExit('Invalid stack, vector base or handler range')
    sleeps = [ins.split('@')[0].strip() for ins in run('objdump', '-d', stage).splitlines()
              if ins.split('@')[0].strip().endswith(('wfi','wfe'))]
    if (not args.sleep and sleeps) or (args.sleep and (len(sleeps)!=1 or
            not sleeps[0].endswith('wfi') or not 0x200<=int(sleeps[0].split(':')[0],16)<0x2a0)):
        raise SystemExit('Unexpected sleep opcode or location')
    # Report the real load span. Do not include zero-initialized RAM in Flash.
    # This describes a build. It does not authorize a write or choose erase pages.
    raw = (OBJ / stage).read_bytes()
    if raw[:6] != b'\x7fELF\x01\x01':
        raise SystemExit('Expected ELF32 little endian')
    offset = struct.unpack_from('<I', raw, 28)[0]
    stride, count = struct.unpack_from('<HH', raw, 42)
    load = bytearray()
    for i in range(count):
        kind, start, _, addr, size = struct.unpack_from('<5I', raw, offset + i*stride)
        if kind != 1 or size == 0:
            continue
        if addr != len(load) or start+size > len(raw) or addr+size > 0xfe00:
            raise SystemExit('Unexpected Flash load span')
        load.extend(raw[start:start+size])
    if load[:192] != (OBJ / 'vectors.check').read_bytes():
        raise SystemExit('Load image does not start with verified vectors')
    print('Load bytes:', len(load), 'last page:', (len(load)-1)//512,
          'tail outside image:', (-len(load)) % 512)
    print('Load SHA-256:', sha256(load).hexdigest())
    print('ELF SHA-256:', sha256(raw).hexdigest())
    print('Review symbol addresses for this ELF:', {
        key:hex(syms[key]) for key in ('c1_diagnostic', 'c1_rtc_first', 'c1_rtc_last', 'app', 'panel', 'editor', 'minute', 'elapsed_ms', 'tick_ms')})
    print(run('size', stage))
    print('48 vectors verified, stack headroom before runtime:', words[0]-syms['__bss_end'])
    (OBJ / stage).replace(OBJ / image)
    print('Bench ELF only:', image, '(C1 A1.4 periodic screen recovery). No USB access.')


if __name__ == '__main__':
    main()
