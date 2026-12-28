"""One same-image rewrite of page 1 on the observed C1, 2026-12-20. No CLI."""
from datetime import datetime

from . import c1_sleep_flash as base, c1_time as rtc, c1_periodic_watch as watch
from .c1_commission import ROOT, RAM, DEBUG, DEMCR, require, digest

PERMIT = '45d4b676-rewrite-page1-once-20261220'
LOG = ROOT / 'docs' / ('SWD-C1-' + PERMIT + '.jsonl')


def sources():
    evidence = ROOT/'docs/SWD-C1-45d4b676-watch-20261220-210250.jsonl'
    require(digest(evidence.read_bytes()) ==
            '7c51cebfd0a7c8b9db1b4f4291f3752d2135d6d3948d5d8df137d1eec2daea69',
            'Preflight log changed')
    _, image, writer = base.sources()
    require(digest((base.OBJ/'c1-sleep.elf').read_bytes()) == base.ELF and
            digest(image) == base.FINAL and digest(image[:10768]) == watch.SLEEP_LOAD,
            'Different firmware')
    return image, image, writer


class Rewrite(base.SleepUpdate):
    previous = base.FINAL
    files = staticmethod(sources)
    editor, callback, min_uptime = 0x106, 0xb81, 478344
    pending, phase, since = (2026,12,20,16,12), 3, 281
    panel_state = (0x1fd,344,6,1,6,0,10344)

    def prior_sample(self):
        now, state = watch.sample(self.p, sleep_profile=True)
        require(now and state['elapsed_ms'] >= self.min_uptime and state['editor']==hex(self.editor)
                and state['diag']==5 and state['reset']=='0x1', 'Screen wait changed')
        return now, state

    def prior_context(self, pc, special):
        # 45d4b676 sleep_event: PRIMASK=1 through DSB/WFI, CPSIE at 0x28c.
        return (pc in (0x286, 0x28a, 0x28c) and special == 1) or (
            pc in (0x28e, 0x292) and special == 0)

    def idle(self):
        require(self.word(DEBUG)==0x7e7 and not self.word(DEMCR)
                and not self.word(0xe000ed08) and self.words(0xe000ed10,0)==(0,),
                'Debug or mapping changed')
        require(self.words(rtc.SYS,0,4,8,36,48,52,56,76)==
                (0,0x11,0xc00,0x1c0a24,0x30,0x102,0,1) and
                self.words(rtc.RTC,4,8,48,64)==(0x8b,0,64,0x3fff) and
                self.words(0xe000e100,0,256)==(0x40,4), 'Clock, interrupt or reset changed')
        require(self.words(RAM,8,12,20,44,48,52,64,68,168,180,188)==
                (5,4000,0,self.editor,0,0,0,0,self.callback,0,0) and
                self.words(0x48000100,28,36,40)==(0x73,12,12) and
                rtc.word(self.p,0x48000150)&12==12, 'Pending work or button')
        s = rtc.decode_scheduler(rtc.block(self.p, watch.APP, 12))
        require(s == dict(last_success=(0,)*5,pending=self.pending,
                          state=self.phase,fault=2,since_ms=self.since)
                and all(self.profile[k]==v for k,v in s.items())
                and self.words(watch.PANEL,8,76,84,264,268,272,276)==self.panel_state
                and not rtc.word(self.p,watch.PANEL+280)&255
                and self.words(0x48000000,0,28)==(0x183,0x181)
                and rtc.word(self.p,0x48000050)&12==8, 'Display not isolated')
        if self.owned:
            pc, special = self.reg(15), self.reg(20)
            self.trace('sleep_context', pc=hex(pc), special=hex(special))
            require(self.prior_context(pc,special), 'Unexpected halt location')
        else:
            self.elapsed()


def once(exchange, info, permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(rtc.BJ).date().isoformat()==base.DAY, 'Scope mismatch')
    sources()
    base.minute.session._session(exchange,info,LOG,lambda p:Rewrite(p).execute(),
                                 ordinary_sleep=True)


LIGHT_PERMIT = '45d4b676-after-light-page1-once-20261220'
LIGHT_LOG = ROOT/'docs'/('SWD-C1-'+LIGHT_PERMIT+'.jsonl')


class AfterLight(Rewrite):
    """Separate authorization, following the stopped 21:31 panel attempt."""
    editor, callback, min_uptime = 0, 0x20000241, 1218601
    pending, phase, since = (2026,12,20,21,31), 4, 1206492
    panel_state = (0x1fd,1206569,6,3,6,2,1206601)

    @staticmethod
    def files():
        from . import c1_light_once_1220 as light
        light.inputs()
        require(digest(light.LOG.read_bytes()) ==
                'dff7946aa4e914168c360f92d31b645e7a7c1a0f74559604c73ef2d1e13b1079',
                'Prior display evidence mismatch')
        return sources()

    def idle(self):
        super().idle()
        require(self.words(watch.APP,72,80)==(watch.PANEL,0x200003a5) and
                self.words(RAM+0x500,*range(0,64,4))==
                (0,1206502,64,0,1,6,4,2,1206601,0x121,0x100,3,1,2,6,32),
                'Power callback or low-voltage record changed')


def after_light_once(exchange,info,permit):
    require(permit==LIGHT_PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(rtc.BJ).date().isoformat()==base.DAY, 'Scope mismatch')
    AfterLight.files()
    base.minute.session._session(exchange,info,LIGHT_LOG,lambda p:AfterLight(p).execute(),
                                 ordinary_sleep=True)
