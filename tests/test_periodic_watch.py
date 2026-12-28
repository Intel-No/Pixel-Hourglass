"""Historical device evidence and offline boundary tests. Never open HID."""
from datetime import datetime, timedelta
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from tools import c1_periodic_watch as watch
from tools import dap_info_windows as hid
from tools.c1_time import BJ, unpacked
from tools.cw32_memap import TransferError

DOCS = Path(__file__).resolve().parents[1]/'docs'


def records(name):
    path = DOCS/f'SWD-C1-24ec12e3-{name}.jsonl'
    return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]


class PeriodicEvidence(unittest.TestCase):
    def setUp(self):
        self.cold = records('watch-20261219-203225')
        self.sync = records('start-stopped-rtc-once-20261219')

    def test_early_timeout(self):
        for rows in (self.cold, self.sync):
            image, = [r for r in rows if r['event'] == 'image']
            self.assertEqual(image['sha256'], watch.LOAD)
            self.assertEqual([r['event'] for r in rows[-2:]],
                             ['power_request_released', 'disconnected'])
            self.assertFalse(any(r['event'] in ('stopped', 'error') for r in rows))
        a, b = [r for r in self.cold if r['event'] == 'sample']
        self.assertEqual(a['stopped_calendar'], b['stopped_calendar'])
        self.assertEqual(b['clock'], ['0x0', '0x0', '0x0', '0x3fff'])
        self.assertEqual((a['command'], b['failed_stage'], b['failures']), ('0x4', 6, 1))
        self.assertEqual(b['failed_at']-b['wait_ms'], 10000)
        self.assertFalse(any(b['last_success']))

    def test_two_stopped_clocks_after_disconnect(self):
        for suffix, uptime, hour, minute, residual in (
                ('204616', 253, 20, 45, '0x284502'),
                ('211232', 252, 21, 10, '0x291003')):
            with self.subTest(session=suffix):
                rows = records('watch-20261219-'+suffix)
                early, = [r for r in rows if r['event'] == 'early']
                image, = [r for r in rows if r['event'] == 'image']
                self.assertEqual(early['raw'], [0, 1, uptime, 0])
                self.assertEqual(image['sha256'], watch.LOAD)
                a, b = [r for r in rows if r['event'] == 'sample']
                for r in (a, b):
                    self.assertEqual(r['reset'], '0x1')
                    self.assertEqual(r['clock'], ['0x0','0x0','0x0','0x3fff'])
                    self.assertEqual(r['stopped_calendar'], ['0x6261219', residual]*2)
                    self.assertEqual(r['pending'], [2026, 12, 19, hour, minute])
                    self.assertFalse(any(r['last_success']))
                    self.assertEqual((r['stage'], r['command']), (6, '0x4'))
                self.assertTrue(a['spi'])
                self.assertFalse(b['spi'])
                self.assertEqual((b['failed_stage'], b['failures']), (6, 1))
                self.assertEqual(b['failed_at'] - b['wait_ms'], 10000)
                self.assertEqual([r['event'] for r in rows[-3:]],
                                 ['clock_stopped', 'power_request_released', 'disconnected'])

    def test_one_calibration(self):
        expected = ['target', 'clock_submit', 'rtc_lock_sent', 'readback',
                    'sysresetreq_submit', 'after_reset']
        self.assertEqual([r['event'] for r in self.sync if r['event'] in expected], expected)
        target, = [r for r in self.sync if r['event'] == 'target']
        stamp = unpacked(int(target['date'], 16), int(target['clock'], 16))
        self.assertEqual(stamp.isoformat(), '2026-12-19T20:37:36+08:00')
        actual, = [r for r in self.sync if r['event'] == 'readback']
        self.assertEqual(stamp.isoformat(), actual['rtc'])

    def test_natural_full_update(self):
        rows = [r for r in self.sync if r['event'] == 'sample' and 'rtc' in r]
        times = [datetime.fromisoformat(r['rtc']) for r in rows]
        self.assertEqual(times, sorted(set(times)))
        self.assertEqual({t.minute for t in times}, {37, 38, 39, 40})
        for t, r in zip(times, rows):
            self.assertLessEqual(t, datetime.fromisoformat(r['after']))
            self.assertLess(datetime.fromisoformat(r['before']), t+timedelta(seconds=1))
            self.assertEqual((r['failures'], r['recoveries'], r['mode']), (0, 0, 2))
            if t.minute < 40:
                self.assertEqual(r['since_ms'], rows[0]['since_ms'])
                self.assertEqual(r['last_success'], [2026, 12, 19, 20, 37])
        self.assertIn('0x12', [r['command'] for r in rows if r['spi']])
        self.assertEqual(rows[-1]['last_success'], [2026, 12, 19, 20, 40])
        self.assertEqual((rows[-1]['stage'], rows[-1]['state'], rows[-1]['spi']), (17, 0, False))

    def test_volatile_wait_trial(self):
        rows = records('ram-sleep-once-20261219')
        sequence = ['clock_submit','rtc_lock_sent','readback','sysresetreq_submit',
                    'after_reset','trial_copy','trial_verified','trial_enable','trial_ready',
                    'power_request_released','disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in sequence], sequence)
        by_event = {r['event']:r for r in rows}
        self.assertEqual(by_event['image']['sha256'], watch.LOAD)
        self.assertEqual(by_event['readback']['rtc'], '2026-12-19T21:23:10+08:00')
        last = by_event['sample']
        self.assertEqual(last['last_success'], [2026,12,19,21,23])
        self.assertEqual((last['stage'], last['state'], last['failures']), (17,0,0))
        self.assertEqual(by_event['trial_copy']['address'], '0x20000200')
        self.assertEqual(by_event['trial_copy']['size'], 240)
        self.assertEqual(by_event['trial_verified']['sha256'],
                         'cc759c4700d52b4a7b183809dee66f12eafc438a07d90d308eb3e595611784b9')
        self.assertEqual(by_event['trial_enable']['callback'], '0x200000d4')
        self.assertEqual(by_event['trial_ready']['entry'], '0x20000201')
        self.assertEqual(by_event['trial_ready']['first_boundary'], '2026-12-19T21:25:00+08:00')
        self.assertLess(datetime.fromisoformat(rows[-1]['beijing']),
                        datetime(2026,12,19,21,24,tzinfo=BJ))

    def test_clock_survives_two_failed_boundaries(self):
        rows = records('watch-20261219-213101')
        samples = [r for r in rows if r['event']=='sample']
        self.assertEqual([r['rtc'][11:19] for r in samples], ['21:31:07','21:31:12'])
        for s in samples:
            self.assertEqual(s['wait_entry'],'0x20000201')
            self.assertEqual(s['clock'],['0x8b','0x0','0x40','0x3fff'])
            self.assertEqual(s['last_success'],[2026,12,19,21,23])
            self.assertEqual(s['pending'],[2026,12,19,21,30])
            self.assertEqual((s['failures'],s['recoveries'],s['failed_stage']),(2,1,6))
            self.assertEqual(s['failed_at']-s['wait_ms'],10000)

    def test_config_trial_preserves_calendar(self):
        rows = records('ram-config-once-20261219')
        sequence = ['config_copy','config_verified','config_enable','config_ready',
                    'power_request_released','disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in sequence],sequence)
        self.assertFalse(any(r['event'] in ('clock_submit','sysresetreq_submit','halt_submit',
                                            'screen_request','error','stopped') for r in rows))
        by_event = {r['event']:r for r in rows}
        self.assertEqual(by_event['config_verified']['sha256'],
                         '377646387a8c7d72afabf05e02b1e629d1ec0ce1aa8c0429838dc0705c04af14')
        self.assertEqual(by_event['config_ready']['entry'],'0x20000301')
        self.assertEqual(by_event['config_enable']['callback'],'0x200000a8')
        for r in (r for r in rows if r['event']=='sample'):
            self.assertEqual((r['wait_entry'],r['panel_status']),('0x20000201','0xb81'))
            self.assertEqual(r['pending'],[2026,12,19,21,35])
            self.assertEqual((r['failures'],r['recoveries'],r['failed_stage']),(3,2,6))
            self.assertEqual(r['failed_at']-r['wait_ms'],10000)
            self.assertEqual(r['rtc'][:19],r['after'][:19])

    def test_config_trial_after_scheduled_full_refresh(self):
        rows = records('watch-20261219-214100')
        a,b = [r for r in rows if r['event']=='sample']
        self.assertEqual([r['event'] for r in rows[-2:]],['power_request_released','disconnected'])
        self.assertGreater(b['elapsed_ms'],a['elapsed_ms'])
        self.assertEqual([r['rtc'][11:19] for r in (a,b)],['21:41:06','21:41:12'])
        for s in (a,b):
            self.assertEqual(s['rtc'][:19],s['after'][:19])
            self.assertEqual(s['last_success'],[2026,12,19,21,23])
            self.assertEqual(s['pending'],[2026,12,19,21,40])
            self.assertEqual((s['config_bytes'],s['panel_status'],s['wait_entry']),
                             (27,'0xb81','0x20000201'))
            self.assertEqual((s['failures'],s['recoveries'],s['failed_stage']),(4,3,6))
            self.assertEqual((s['command'],s['spi']),('0x4',False))
            self.assertEqual(s['failed_at']-s['wait_ms'],10000)

    def test_clock_only_disable(self):
        rows = records('clock-only-once-20261219')
        self.assertEqual([r['event'] for r in rows if r['event'] not in (
            'probe','dp_id','dp_status','power_requested','ap_idr','ap_cfg',
            'early','image','debug_status','sample','configuration')],
            ['irq_before','disable_minute_irq','irq_after','clock_only',
             'power_request_released','disconnected'])
        events = {r['event']:r for r in rows}
        self.assertEqual(events['irq_before']['enabled'],'0x44')
        write = events['disable_minute_irq']
        self.assertEqual((write['address'],write['mask']),('0xe000e180','0x4'))
        self.assertEqual(events['irq_after']['enabled'],'0x40')
        self.assertEqual(events['clock_only']['enabled'],'0x40')
        samples = [r for r in rows if r['event']=='sample']
        self.assertEqual([s['rtc'][11:19] for s in samples],['21:47:34','21:47:35','21:47:41'])
        for s in samples:
            self.assertEqual(s['clock'],['0x8b','0x0','0x40','0x3fff'])
            self.assertEqual(s['rtc'][:19],s['after'][:19])
            self.assertEqual((s['since_ms'],s['failures'],s['recoveries'],s['spi']),
                             (1315324,5,4,False))

    def test_clock_only_across_boundary(self):
        base = [r for r in records('clock-only-once-20261219') if r['event']=='sample'][-1]
        rows = records('watch-20261219-215236')
        a,b = [r for r in rows if r['event']=='sample']
        self.assertEqual([r['event'] for r in rows[-2:]],['power_request_released','disconnected'])
        self.assertLess(base['elapsed_ms'],a['elapsed_ms'])
        self.assertLess(a['elapsed_ms'],b['elapsed_ms'])
        for s in (a,b):
            self.assertEqual((s['nvic_enable'],s['nvic_pending'],s['minute']),('0x40','0x4',0))
            self.assertEqual(s['rtc'][:19],s['after'][:19])
            self.assertEqual(s['rtc'][:16],'2026-12-19T21:52')
            for k in ('pending','last_success','since_ms','recoveries','failures',
                      'failed_at','wait_ms','spi','reset','clock'):
                self.assertEqual(s[k],base[k])

    def test_load_observation(self):
        rows = records('load-2600-once-20261219')
        rest, = [r for r in rows if r['event'] == 'rest']
        self.assertEqual((rest['low'], rest['samples']), (0, 32))
        self.assertEqual(sum(r['event'] == 'screen_request' for r in rows), 1)
        batches = [r for r in rows if r['event'] == 'load']
        self.assertEqual(sum(r['samples'] for r in batches), 1440)
        self.assertEqual(sum(r['low'] for r in batches), 1394)
        self.assertTrue(all(r['stage'] == 6 for r in batches))
        self.assertEqual((batches[-1]['low'], batches[-1]['state']), (0, 4))
        self.assertEqual([(r['cr0'], r['cr1']) for r in rows if r['event'] == 'lvd'],
                         [('0x121', '0x0'), ('0x0', '0x0')])
        self.assertEqual([r['event'] for r in rows[-4:]],
                         ['lvd_restored', 'sample', 'power_request_released', 'disconnected'])
        self.assertEqual(rows[-3]['failed_at'] - rows[-3]['wait_ms'], 10000)

    def test_rest_and_recovery(self):
        rows = records('rest-clock-once-20261219')
        expected = ['halt_submit', 'halted', 'rest_complete', 'released', 'clock_submit',
                    'rtc_lock_sent', 'readback', 'sysresetreq_submit', 'after_reset',
                    'observation_end', 'power_request_released', 'disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in expected], expected)
        start, end = [r for r in rows if r['event'] in ('halted', 'rest_complete')]
        self.assertEqual(start['elapsed_ms'], end['elapsed_ms'])
        readback, = [r for r in rows if r['event'] == 'readback']
        self.assertEqual(readback['rtc'], '2026-12-19T21:02:01+08:00')
        samples = [r for r in rows if r['event'] == 'sample' and 'rtc' in r]
        self.assertEqual({r['last_success'][-1] for r in samples}, {2, 5})
        self.assertTrue(all(r['failures'] == r['recoveries'] == 0 for r in samples))
        self.assertEqual(samples[-1]['last_success'], [2026, 12, 19, 21, 5])
        self.assertEqual(samples[-1]['state'], 0)


class WatchGuards(unittest.TestCase):
    def test_exclusive(self):
        with self.assertRaises(ValueError):
            hid.observe_periodic_once(boundary=1)
        with self.assertRaises(ValueError):
            hid._session(identify=False, periodic=False, capture=('unused', False, False))
        with self.assertRaises(ValueError):
            hid._session(identify=True, periodic=False)

    def test_rollover_with_less_than_five_seconds_left(self):
        t = datetime(2026,12,31,23,59,52,tzinfo=BJ)
        data = [(t+timedelta(seconds=delta), {'elapsed_ms': 1000*delta})
                for delta in (0, 5, 10, 15, 24)]
        with patch.object(watch, 'sample', side_effect=data) as read, \
                patch.object(watch, 'identify'), patch.object(watch, 'sleep'):
            watch.watch(Mock(), True)
        self.assertEqual(read.call_count, 5)

    def test_no_retry_on_counter_restart(self):
        with patch.object(watch, 'sample', side_effect=[
                (None, {'elapsed_ms': 65000}), (None, {'elapsed_ms': 200})]) as read, \
                patch.object(watch, 'identify'), patch.object(watch, 'sleep'):
            with self.assertRaises(TransferError):
                watch.watch(Mock(), True)
        self.assertEqual(read.call_count, 2)
