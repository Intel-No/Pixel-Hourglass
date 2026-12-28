"""Offline-only checks for the per-minute revision. Never open a probe."""
import json
from hashlib import sha256
from unittest import TestCase
from unittest.mock import Mock, patch
from tools import c1_minute_flash as trial
from tools.cw32_memap import TransferError
from tools import c1_guard_1220 as guard, c1_periodic_watch as watch
from tools import c1_guard_recover_1220 as recovery


def records(path):
    return [json.loads(row) for row in path.read_text(encoding='utf8').splitlines()]


class MinuteEvidence(TestCase):
    def test_clock_survives_first_failure(self):
        rows = records(guard.LOG)
        sequence = ['clock_submit','rtc_lock_sent','readback','sysresetreq_submit',
                    'after_reset','startup_failure_pause','paused',
                    'power_request_released','disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in sequence],sequence)
        self.assertFalse(any(r['event'] in ('callback','ram_verified','screen_request')
                             for r in rows))
        self.assertEqual(next(r['rtc'] for r in rows if r['event']=='readback'),
                         '2026-12-20T14:49:16+08:00')
        last = [r for r in rows if r['event']=='sample'][-1]
        self.assertEqual(last['failed_at']-last['wait_ms'],10000)
        rows = records(trial.ROOT/'docs/SWD-C1-268c2265-watch-20261220-145015.jsonl')
        for r in (r for r in rows if r['event']=='sample'):
            self.assertEqual(r['rtc'][:16],'2026-12-20T14:50')
            self.assertEqual(r['rtc'][:19],r['after'][:19])
            self.assertEqual((r['nvic_enable'],r['nvic_pending']),('0x40','0x4'))
            for k in ('since_ms','failed_at','pending','spi','recoveries','failures'):
                self.assertEqual(r[k],last[k])

    def test_only_one_ram_request(self):
        rows=records(recovery.LOG)
        self.assertFalse(any(r['event'] in ('clock_submit','sysresetreq_submit','page_submit',
                                            'stopped','halted') for r in rows))
        self.assertEqual([(r['address'],r['sha256']) for r in rows if r['event']=='ram_verified'],
                         [(hex(k),sha256(data).hexdigest()) for k,data in recovery.inputs().items()])
        self.assertEqual([r['entry'] for r in rows if r['event']=='callback'],
                         ['0x20000301','0x20000201'])
        self.assertEqual([(r['queued'],r['edge']) for r in rows if r['event']=='screen_request'],
                         [(4,1)])
        self.assertEqual([r['event'] for r in rows[-3:]],
                         ['request_sent','power_request_released','disconnected'])

    def test_guard_stopped_before_panel_power(self):
        rows=records(trial.ROOT/'docs/SWD-C1-268c2265-watch-20261220-145716.jsonl')
        a,b=[r for r in rows if r['event']=='sample']
        self.assertEqual(a['guard'],b['guard'])
        self.assertGreater(b['elapsed_ms'],a['elapsed_ms'])
        for r in (a,b):
            g=r['guard']
            self.assertEqual((g['stage'],g['command'],g['reason'],g['sr']),(5,0,3,0))
            self.assertEqual((g['active'],g['samples'],g['completed'],g['at']-g['start']),
                             (0,2,0,51))
            self.assertEqual(r['lvd'],['0x0']*3)
            self.assertEqual((r['nvic_enable'],r['spi'],r['state']),('0x40',False,4))
            self.assertEqual((r['recoveries'],r['failures'],r['failed_at']),(1,2,g['at']))
            self.assertEqual(r['rtc'][:19],r['after'][:19])
            self.assertFalse(any(r['last_success']))

    def test_flash_and_lock(self):
        rows = records(trial.LOG)
        events = ['prior_complete','halted','handshake_verified','page_submit','page_verified',
                  'page_submit','page_verified','image_verified','ahben_restore_verified',
                  'clock_submit','rtc_lock_sent','clock_set_once','sysresetreq_submit',
                  'after_reset','observation_end','power_request_released','disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in events],events)
        self.assertEqual([r['page'] for r in rows if r['event']=='page_submit'],[10,9])
        self.assertEqual([(r['page'],r['locked']) for r in rows if r['event']=='page_verified'],
                         [(10,True),(9,True)])
        self.assertEqual([(r['phase'],r['count'],r['low']) for r in rows if r['event']=='vdd_check'],
                         [('isolated',128,0),('before_10',16,0),('after_10',8,0),
                          ('before_9',16,0),('after_9',8,0)])
        by_event={r['event']:r for r in rows}
        self.assertEqual(by_event['image_verified']['sha256'],trial.FINAL)
        self.assertEqual(by_event['image_verified']['unchanged_outside_pages'],64512)
        self.assertEqual(by_event['clock_set_once']['readback'],'2026-12-19T22:09:13+08:00')
        self.assertEqual(sha256(trial.sources()[1][:10768]).hexdigest(),watch.MINUTE_LOAD)

    def test_natural_minute_frames(self):
        frames = [r for r in records(trial.LOG) if r['event']=='display' and r['stage']==17]
        self.assertEqual({(r['last_success'][-1],r['mode']) for r in frames},
                         {(9,2),(10,1),(11,1)})
        for r in frames:
            self.assertEqual(r['last_success'],r['pending'])
            self.assertEqual((r['state'],r['failures'],r['spi']),(0,0,False))

    def test_stopped_after_disconnect(self):
        for session in ('20261219-221357','20261220-144041'):
            rows = records(trial.ROOT/'docs'/f'SWD-C1-268c2265-watch-{session}.jsonl')
            self.assertEqual([r['event'] for r in rows[-3:]],
                             ['clock_stopped','power_request_released','disconnected'])
            self.assertEqual([r['sha256'] for r in rows if r['event']=='image'],[watch.MINUTE_LOAD])
            a,b = [r for r in rows if r['event']=='sample']
            self.assertEqual(a['stopped_calendar'],['0x6261219','0x301201']*2)
            self.assertEqual(a['stopped_calendar'],b['stopped_calendar'])
            self.assertEqual(b['failed_at']-b['wait_ms'],10000)
            self.assertEqual((a['command'],b['failed_stage'],b['spi']),('0x4',6,False))

    def test_guard_destinations(self):
        p = Mock()
        blocks = guard.inputs()
        self.assertEqual([len(data) for data in blocks.values()],[240,248,36])
        for addr,val in ((0,1),(guard.RTC,0xca),(guard.LVD,3),(guard.TRACE,1),
                         (guard.WAIT+240,0),(guard.WAIT+1,0),(guard.PANEL+8,guard.STATUS+1),
                         (guard.ICER,0x44),(guard.APP+92,guard.WAIT+1)):
            with self.assertRaises(TransferError):
                guard.write(p,addr,val,blocks)
        self.assertFalse(p.mock_calls)

    def test_early_low_voltage(self):
        p=Mock()
        with patch.object(guard,'words',side_effect=[(0,0,0),(0x121,0),(0,0)]), \
             patch.object(guard,'word',side_effect=[0,2]), patch.object(guard,'sleep'), \
             patch.object(guard,'write') as write:
            with self.assertRaises(TransferError):
                guard.rest(p)
            self.assertEqual([c.args[1:3] for c in write.call_args_list],
                             [(guard.LVD,0x121),(guard.LVD,0)])


class MinutePlan(TestCase):
    def test_only_two_pages(self):
        old,new,writer = trial.sources()
        self.assertEqual(len(writer),276)
        self.assertEqual(len(new),65536)
        self.assertEqual({i//512 for i in range(65536) if old[i]!=new[i]},{9,10})
        self.assertEqual(sum(a!=b for a,b in zip(old,new)),286)
        self.assertEqual(new[:192],old[:192])
        self.assertEqual(new[0x158c:],old[0x158c:])
        self.assertEqual(writer[14:16],bytes.fromhex('0b2d'))
        self.assertEqual(writer[60:68],bytes.fromhex('0b2d2dd0092d01d2'))
        self.assertEqual(writer[174:176],bytes.fromhex('0221'))

    def test_sequence(self):
        u = trial.MinuteUpdate(Mock())
        u.expected = trial.sources()[1]
        with patch.object(trial.prev.PeriodicUpdate,'run_page') as run, patch.object(u,'power_check'):
            self.assertEqual(u.last,12)
            for page in (8,9,10,12,21):
                with self.assertRaises(TransferError):
                    u.run_page(page,None)
            run.assert_not_called()
            u.run_page(11,None)
            u.last = 11
            with self.assertRaises(TransferError):
                u.run_page(10,bytes(512))
            u.run_page(10,u.expected[5120:5632])
            u.last = 10
            u.run_page(9,u.expected[4608:5120])
            u.last = 9
            for page in (8,9,10,11):
                with self.assertRaises(TransferError):
                    u.run_page(page,None)
            self.assertEqual([c.args[0] for c in run.call_args_list],[11,10,9])

    def test_low_voltage_stops_before_halt(self):
        p = Mock()
        u = trial.MinuteUpdate(p)
        u.ready = Mock()
        u.idle = Mock()
        u.words = Mock(return_value=(0,0,0))
        u.comparator = Mock()
        u.select = Mock()
        u.debug = Mock()
        u.run_page = Mock()
        p._read_reg.side_effect=[0,2,0]
        with self.assertRaises(TransferError):
            u.execute()
        self.assertFalse(u.started)
        self.assertEqual(p._read_reg.call_count,2)
        self.assertEqual([c.args[0] for c in u.comparator.call_args_list],[True,False])
        u.debug.assert_not_called()
        u.run_page.assert_not_called()
