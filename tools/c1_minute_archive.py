"""Offline preparation only. Private archive, no USB, no overwrite."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
from . import c1_periodic_flash as previous

BASE = Path(__file__).resolve().parents[1]/'build/cw32'
OBJ = BASE/'obj-minute'
DIRECTORY = BASE/'commission/268c2265'
ELF = '268c2265f5507fe64804ac1664e6f7b87a7d8d80a438faa0179c94faef6b34a5'
LOAD = '00c870c6c2c498e95891db76f00c453d9dba82a679a65e6096d21db3909d7f19'


def check(ok,message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def images(elf):
    _,old,_ = previous.sources()
    check(digest(elf)==ELF, 'Minute ELF changed')
    load = elf[0x1000:0x3a08]+elf[0x4000:0x4008]
    check(len(load)==10768 and digest(load)==LOAD, 'Unreviewed load')
    new = load + old[len(load):]
    diff = [i for i in range(len(new)) if new[i]!=old[i]]
    check(len(old)==len(new)==65536 and len(diff)==286 and
          sorted({i//512 for i in diff})==[9,10] and
          0x1362<=min(diff)<=max(diff)<0x158c, 'Changes outside ph_step')
    return old,new


def build():
    def tool(name,*args):
        return check_output([BASE/'gcc/bin'/f'arm-none-eabi-{name}.exe', *args],cwd=OBJ)
    elf = (OBJ/'c1-minute.elf').read_bytes()
    old,new = images(elf)
    tool('objcopy','-O','binary','c1-minute.elf','minute.load')
    check((OBJ/'minute.load').read_bytes()==new[:10768],'objcopy disagrees')
    tool('as','-mcpu=cortex-m0plus','-mthumb','--defsym','C1_MINUTE_9_10=1',
         BASE.parent.parent/'tools/c1_keys_page.S','-o','limited.o')
    tool('ld','-Ttext=0x20000000','-e','entry','limited.o','-o','limited.elf')
    tool('objcopy','-O','binary','limited.elf','limited.bin')
    writer=(OBJ/'limited.bin').read_bytes()
    print(tool('objdump','-d','limited.elf').decode())
    check(len(writer)==276 and writer[256:260]==bytes.fromhex('00befee7'),'Writer layout')
    for name,data in [('load',new[:10768]),('new',new),('page.bin',writer),
                      ('previous-9-10.bin',old[4608:5632]),('new-9-10.bin',new[4608:5632])]:
        print(name,len(data),digest(data))
    DIRECTORY.mkdir(exist_ok=False)
    for name,data in [('c1-minute.elf',elf),('c1-minute.map',(OBJ/'c1-minute.map').read_bytes()),
                      ('page.bin',writer),('previous-9-10.bin',old[4608:5632])]:
        with (DIRECTORY/name).open('xb') as f:
            f.write(data)
        check((DIRECTORY/name).read_bytes()==data,'Archive readback')


if __name__ == '__main__':
    build()
