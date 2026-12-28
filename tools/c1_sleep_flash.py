"""C1 A1.4 ordinary Sleep candidate. Only command 2 (handshake) then page 1.
Offline archive creation is independent of the single user-approved device action.
"""
from datetime import datetime
from . import c1_minute_flash as minute, c1_periodic_flash as previous, c1_time as rtc
from .c1_commission import ROOT, RAM, require, digest

DAY='2026-12-20'
PERMIT='45d4b676-page1-once-20261220'
LOG=ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
DIRECTORY=ROOT/'build/cw32/commission/45d4b676'
OBJ=ROOT/'build/cw32/obj-sleep'
ELF='45d4b676f8114d3eab14a52c69e66212e668427c5ad724efee65b885c313fba8'
LOAD='d9383c76358743ecc702dcfaa4142917549b69c58d743dd9e57bab7345b9524b'
FINAL='77762892a881414ad72ae93d3dbc59f1cc8d73b549387cdc1764369d07595f08'
WRITER='534b9ea58d3db4858c612a099c7080246224922cef0d59d2d140153dc05e8f88'
ROLLBACK='f7ddd06c1b96e3df2effd86fa91d0a1c6c7c67e0985c78ced4ca3b71ae541766'


def images(elf,writer):
    _,old,prior=minute.sources()
    require(digest(elf)==ELF and len(writer)==276 and digest(writer)==WRITER and
            [(i,a,b) for i,(a,b) in enumerate(zip(prior,writer)) if a!=b]==
            [(14,11,2),(60,11,2),(64,9,1),(67,210,208),(174,2,1)],'Writer or ELF changed')
    load=elf[0x1000:0x3a08]+elf[0x4000:0x4008]
    new=load+old[len(load):]
    diff=[i for i,(a,b) in enumerate(zip(new,old)) if a!=b]
    require(len(load)==10768 and digest(load)==LOAD and len(new)==65536 and
            digest(old)==minute.FINAL and digest(new)==FINAL and
            digest(old[512:1024])==ROLLBACK and len(diff)==60 and
            (min(diff),max(diff))==(0x23a,0x294) and
            load[0x286:0x296]==bytes.fromhex('bff34f8f30bf62b6bff36f8f72b6dbe7'),
            'Unexpected change outside the verified wait loop')
    return old,new,writer


def sources():
    old,new,writer=images((DIRECTORY/'c1-sleep.elf').read_bytes(),
                          (DIRECTORY/'page.bin').read_bytes())
    require((DIRECTORY/'previous-page1.bin').read_bytes()==old[512:1024],
            'Rollback copy changed')
    return old,new,writer


def archive():
    elf=(OBJ/'c1-sleep.elf').read_bytes()
    old,new,writer=images(elf,(OBJ/'limited.bin').read_bytes())
    require((OBJ/'sleep.load').read_bytes()==new[:10768],'objcopy mismatch')
    DIRECTORY.mkdir(exist_ok=False)
    for name,data in [('c1-sleep.elf',elf),('c1-sleep.map',(OBJ/'c1-sleep.map').read_bytes()),
                      ('page.bin',writer),('previous-page1.bin',old[512:1024])]:
        with (DIRECTORY/name).open('xb') as f:
            f.write(data)
        require((DIRECTORY/name).read_bytes()==data,'Archive readback')
    sources()


class SleepUpdate(minute.MinuteUpdate):
    files = staticmethod(sources)
    previous,elf,writer,final=minute.FINAL,ELF,WRITER,FINAL
    isolated_stage=5
    pages,final_page,clock_day,plan=2,1,DAY,(1,)

    def idle(self):
        previous.PeriodicUpdate.idle(self)
        require(self.profile['state']==4 and self.profile['since_ms']==427804 and
                self.profile['last_success']==(0,0,0,0,0) and
                self.profile['pending']==(2026,12,20,14,56) and
                self.words(0xe000e100,0,256)==(0x40,4) and
                self.words(RAM+204,8,264,268,272,276)==(0x20000201,2,5,1,427865) and
                self.words(RAM,168)==(0x20000301,) and
                self.words(RAM+1280,0,4,8,12,16,20,24,28,32)==(0,427814,2,0,3,5,0,0,427865)
                and self.words(0xe000ed10,0)==(0,), 'Paused screen or wait state changed')

    def run_page(self,page,data):
        require(self.plan==(1,) and self.pages==2 and self.final_page==1 and
                page in (2,1) and page+1==self.last and not self.started,
                'Only one handshake and page 1')
        if page==2:
            require(data is None,'Handshake only')
        else:
            require(data==self.expected[512:1024],'Page mismatch')
            self.power_check('before_1',32)
        previous.PeriodicUpdate.run_page(self,page,data)
        if page==1:
            self.power_check('after_1',16)

    def post_reset(self):
        # UM 23.8: do not poll the target across the first WFI.
        self.trace('reset_sent_detach')


def once(exchange,info,permit):
    evidence=ROOT/'docs/SWD-C1-268c2265-watch-20261220-151446.jsonl'
    require(permit==PERMIT and datetime.now(rtc.BJ).date().isoformat()==DAY
            and info['product']=='CMSIS-DAP_LU' and digest(evidence.read_bytes())==
            '0231b13028fe09a7bdf06fda2d251df2f3cc887fb3a3ed3e737b02e257e2b5ab',
            'Invalid scope or previous state')
    sources()
    minute.session._session(exchange,info,LOG,lambda p:SleepUpdate(p).execute(),minute=True)
