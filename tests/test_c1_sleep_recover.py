"""Offline guard tests for the single clock-view transition. No HID access."""
import json
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import Mock, patch
from tools import c1_sleep_recover_1220 as view
from tools import c1_sleep_fields_1220 as fields
from tools import dap_info_windows as hid
from tools.cw32_memap import TransferError


class ClockView(TestCase):
    def test_detached_frame_record(self):
        from tools import c1_light_once_1220 as light
        def rows(path):
            data=[json.loads(line) for line in path.read_text().splitlines()]
            events=[r['event'] for r in data]
            self.assertEqual(events[-2:],['power_request_released','disconnected'])
            self.assertFalse(set(events)&{'sysresetreq_submit','page_submit','clock_submit','halted'})
            return data
        request=rows(light.DETACH_LOG)
        self.assertEqual(sum(r['event']=='screen_request' for r in request),1)
        self.assertEqual([r['event'] for r in request[-5:-2]],
                         ['queued_for_tick','screen_request','request_sent'])
        tick=request[-5]
        self.assertEqual(tick['next_ms']-tick['elapsed_ms'],4000)
        check=rows(view.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-220152.jsonl')
        self.assertFalse(any(r['event']=='screen_request' for r in check))
        a,b=[r for r in check if r['event']=='sample']
        self.assertEqual(a['wait_ms'],tick['next_ms'])
        self.assertEqual(a['guard'],b['guard'])
        for s in (a,b):
            g=s['guard']
            self.assertEqual((g['stage'],g['reason'],g['sr'],g['completed'],g['power_checks']),
                             (5,1,2,0,0))
            self.assertEqual((s['spi'],s['nvic_enable'],s['lvd']),(False,'0x40',['0x0']*3))
            self.assertEqual(s['rtc'][:19],s['after'][:19])

    def test_detach_after_idle_tick(self):
        from tools import c1_light_once_1220 as light
        light.detached_inputs()
        sample=json.loads(light.prior.DISPLAY_LOG.read_text().splitlines()[-3])
        sample['pending']=tuple(sample['pending'])
        with patch.object(light,'checks'),patch.object(view,'verify_time'), \
             patch.object(light.watch,'sample',return_value=(None,sample)):
            self.assertEqual(light.idle(Mock(),detached=True)[1],874472)
            with self.assertRaises(TransferError):
                light.idle(Mock())
        for delta,dhcsr,margin in ((8000,0x40000,0.2),(4000,0,0.2),
                                    (4000,0x40000,1.3),(4000,0x1040000,0.2)):
            p=Mock(restore_power=0)
            with patch.object(light,'sleep'),patch.object(light,'monotonic',
                    side_effect=[0,.05,.1,.12,margin,margin]), \
                 patch.object(light,'word',side_effect=[874472,874472+delta,dhcsr,0,12]), \
                 patch.object(light.sync,'words',return_value=(4000,0,0,0)), \
                 patch.object(light.rtc,'select'),patch.object(light.watch,'sample') as observe:
                if delta!=4000 or not dhcsr or margin>0.8:
                    with self.assertRaises(TransferError):
                        light.queue_after_tick(p)
                    p._request.assert_not_called()
                else:
                    light.queue_after_tick(p)
                    p._request.assert_called_once_with(bytes.fromhex(
                        '0500030d0400000005300000200d01000000'),3)
                observe.assert_not_called()

    def test_display_after_2138_evidence(self):
        from tools import c1_single_frame_1220 as single
        rows=[json.loads(line) for line in single.DISPLAY_LOG.read_text().splitlines()]
        events=[r['event'] for r in rows]
        self.assertEqual(events[-2:],['power_request_released','disconnected'])
        self.assertEqual(events.count('screen_request'),1)
        self.assertEqual(events.count('request_sent'),1)
        self.assertFalse(set(events)&{'clock_submit','sysresetreq_submit','page_submit','halted'})
        s=rows[-3]
        g=s['guard']
        self.assertEqual(s['pending'],[2026,12,20,21,55])
        self.assertEqual((g['at']-s['wait_ms'],g['stage'],g['command']),(32,6,4))
        self.assertEqual((g['completed'],g['reason'],g['sr'],g['active']),(0,1,2,0))
        self.assertEqual((s['spi'],s['nvic_enable'],s['lvd']),(False,'0x40',['0x0']*3))
        self.assertEqual(s['rtc'][:19],s['after'][:19])

    def test_new_frame_after_2138(self):
        from tools import c1_single_frame_1220 as single
        self.assertEqual(single.display_inputs(),single.inputs())
        self.assertNotEqual(single.DISPLAY_LOG,single.LOG)
        sample=json.loads((view.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-214331.jsonl')
                          .read_text().splitlines()[-3])
        sample['pending']=tuple(sample['pending'])
        with patch.object(single.watch,'sample',return_value=(None,sample)), \
             patch.object(view,'verify_time'),patch.object(view,'checks'), \
             patch.object(single.clock,'word',side_effect=[0,8,64]), \
             patch.object(single.sync,'words',return_value=(0x183,0x181)):
            self.assertEqual(single.idle(Mock(),post=True)[1],170344)
            with self.assertRaises(TransferError):
                single.idle(Mock())

    def test_light_frame_evidence(self):
        from tools import c1_light_once_1220 as light
        rows=[json.loads(line) for line in light.LOG.read_text(encoding='utf8').splitlines()]
        events=[r['event'] for r in rows]
        self.assertEqual(events[-2:],['power_request_released','disconnected'])
        self.assertEqual(events.count('screen_request'),1)
        self.assertEqual(events.count('request_sent'),1)
        self.assertFalse(set(events) & {'clock_submit','sysresetreq_submit','page_submit','halted'})
        s=rows[-3]
        g=s['guard']
        self.assertEqual((s['panel_status'],s['power_wait']),('0x20000241','0x200003a5'))
        self.assertEqual((g['at']-s['wait_ms'],g['power_checks'],g['stage'],g['command']),(32,32,6,4))
        self.assertEqual((g['completed'],g['reason'],g['sr'],g['active']),(0,1,2,0))
        self.assertEqual((s['spi'],s['nvic_enable'],s['lvd']),(False,'0x40',['0x0']*3))
        self.assertEqual(s['rtc'][:19],s['after'][:19])

    def test_light_frame_limits(self):
        from tools import c1_light_once_1220 as light
        self.assertEqual([(a,len(b)) for a,b in light.inputs().items()],
                         [(0x20000240,504),(0x20000500,64)])
        sample=json.loads(light.prior.LOG.read_text().splitlines()[-3])
        sample['pending']=tuple(sample['pending'])
        now=datetime(2026,12,20,21,30,1,tzinfo=view.BJ)
        with patch.object(light,'checks'), patch.object(view,'verify_time'), \
             patch.object(light.watch,'sample',return_value=(now,sample)):
            self.assertEqual(light.idle(Mock()),(now,794472))
            sample['guard']['sr']=0
            with self.assertRaises(TransferError):
                light.idle(Mock())
        for fail in ('rest','callback',None):
            p=Mock()
            with patch.object(light.watch,'identify'),patch.object(light,'sleep'), \
                 patch.object(light,'word',return_value=0),patch.object(view,'verify_time'), \
                 patch.object(light,'idle',side_effect=[(now,800000),
                    (now+timedelta(seconds=6),804000),(now+timedelta(seconds=10),808000)]), \
                 patch.object(light.rtc,'calendar',return_value=now+timedelta(seconds=12)), \
                 patch.object(light.rtc,'config'),patch.object(light.rtc,'select') as select, \
                 patch.object(view.guard,'rest') as rest,patch.object(light,'install'), \
                 patch.object(light,'checks') as checks,patch.object(view,'request_and_observe') as request:
                if fail:
                    (rest if fail=='rest' else checks).side_effect=TransferError(fail)
                    with self.assertRaises(TransferError):
                        light.trial(p)
                    request.assert_not_called()
                    continue
                light.trial(p)
                self.assertEqual([c.args[1] for c in select.call_args_list],[0x200000a8,0x2000009c])
                self.assertEqual([c.args[0].hex() for c in p._request.call_args_list],
                                 ['0500010d41020020','0500010da5030020'])
                request.assert_called_once_with(p)

    def test_single_frame_device_log(self):
        from tools import c1_single_frame_1220 as single
        rows=[json.loads(line) for line in single.LOG.read_text(encoding='utf8').splitlines()]
        events=[r['event'] for r in rows]
        self.assertEqual(events[-2:],['power_request_released','disconnected'])
        self.assertFalse(set(events) & {'clock_submit','sysresetreq_submit','page_submit','halted'})
        for key in ('screen_request','request_sent','clock_view'):
            self.assertEqual(events.count(key),1)
        s=rows[-3]
        g=s['guard']
        self.assertEqual((g['at']-s['wait_ms'],g['stage'],g['command']),(32,6,4))
        self.assertEqual((g['completed'],g['reason'],g['sr'],g['active']),(0,1,2,0))
        self.assertEqual((s['spi'],s['nvic_enable'],s['lvd']),(False,'0x40',['0x0']*3))
        self.assertEqual(s['rtc'][:19],s['after'][:19])
        self.assertEqual(s['pending'],[2026,12,20,21,24])

    def test_evening_single_frame(self):
        from tools import c1_single_frame_1220 as single
        self.assertEqual([(a,len(b)) for a,b in single.inputs().items()],
                         [(0x20000540,356),(0x20000200,60)])
        now=datetime(2026,12,20,21,20,1,tzinfo=view.BJ)
        for fail in ('rest','copy',None):
            p=Mock()
            with patch.object(single.watch,'identify'), patch.object(single,'sleep'), \
                 patch.object(single,'word',return_value=0), patch.object(view,'verify_time'), \
                 patch.object(single,'idle',side_effect=[(now,400000),
                    (now+timedelta(seconds=6),408000),(now+timedelta(seconds=10),412000)]), \
                 patch.object(single.rtc,'calendar',return_value=now+timedelta(seconds=12)), \
                 patch.object(single.rtc,'config'), patch.object(single.rtc,'select'), \
                 patch.object(view.guard,'rest') as rest, patch.object(single,'install') as install, \
                 patch.object(view,'checks'), patch.object(view,'store_word') as store, \
                 patch.object(view,'request_and_observe') as request:
                if fail:
                    (rest if fail=='rest' else install).side_effect=TransferError(fail)
                    with self.assertRaises(TransferError):
                        single.trial(p)
                    request.assert_not_called()
                    p._request.assert_not_called()
                    continue
                single.trial(p)
                store.assert_called_once_with(p,view.VIEW,0,{})
                p._request.assert_called_once_with(bytes.fromhex('0500010d41050020'))
                request.assert_called_once_with(p)

    def test_separate_trace_and_callback(self):
        old,new=view.inputs(),fields.inputs()
        def region(blocks):
            return {base+i for base,blob in blocks.items() for i in range(len(blob))}
        self.assertTrue(region(old).isdisjoint(region(new)))
        self.assertEqual([(a,len(b)) for a,b in new.items()],
                         [(0x20000540,376),(0x20000200,60)])
        self.assertGreaterEqual(min(region(new)),0x200001e8)
        self.assertLess(max(region(new)),0x20000800)
        self.assertNotEqual(fields.LOG,view.LOG)

    def test_real_comparator_and_detached_clock(self):
        self.assertFalse(hasattr(hid,'live_view_1220') or hasattr(hid,'lvd_fields_1220'))
        def records(path):
            rows=[json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
            events=[r['event'] for r in rows]
            self.assertEqual(events[-2:],['power_request_released','disconnected'])
            self.assertEqual([r['sha256'] for r in rows if r['event']=='image'],
                             [view.watch.SLEEP_LOAD])
            self.assertFalse(set(events) & {'clock_submit','sysresetreq_submit','page_submit',
                                            'stopped','halted','error'})
            if path in (view.LOG,fields.LOG):
                self.assertEqual(events.count('screen_request'),1)
                self.assertEqual(events.count('request_sent'),1)
                rest,=[r for r in rows if r['event']=='rest']
                self.assertEqual((rest['samples'],rest['low']),(32,0))
            else:
                self.assertNotIn('screen_request',events)
            return [r for r in rows if r['event']=='sample']
        old,new=[records(p)[-1] for p in (view.LOG,fields.LOG)]
        for r in (old,new):
            g=r['guard']
            self.assertEqual((g['stage'],g['command'],g['at']-r['wait_ms']),(6,4,32))
            self.assertEqual((g['cr0'],g['cr1'],g['completed']),(0x121,0x100,0))
            self.assertEqual(r['editor'],'0x0')
        self.assertEqual([old['guard'][k] for k in ('site','reason','sr')],[2,3,0])
        self.assertEqual([new['guard'][k] for k in ('site','reason','sr','first_sr')],[3,1,2,2])
        a,b=records(view.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-160009.jsonl')
        self.assertLess(new['elapsed_ms'],a['elapsed_ms'])
        self.assertLess(a['elapsed_ms'],b['elapsed_ms'])
        for r in (a,b):
            self.assertEqual(r['rtc'][:19],r['after'][:19])
            self.assertEqual(r['rtc'][11:16],'16:00')
            self.assertEqual((r['state'],r['spi'],r['nvic_enable']),(4,False,'0x40'))
            self.assertEqual(r['lvd'],['0x0']*3)
            for key in ('guard','since_ms','pending','recoveries','failures','last_success'):
                self.assertEqual(r[key],new[key])

    def test_stop_if_prior_trace_changed(self):
        p=Mock()
        with patch.object(fields.watch,'sample',return_value=(None,{'state':3})), \
                patch.object(view,'checks'), patch.object(view,'verify_time'):
            with self.assertRaises(TransferError):
                fields.idle(p)
        self.assertFalse(p.mock_calls)

    def test_whitelist(self):
        blocks=view.inputs()
        self.assertEqual([(a,len(b)) for a,b in blocks.items()],
                         [(0x20000300,320),(0x20000500,48)])
        p=Mock()
        for addr,val in ((view.rtc.RTC,0),(view.guard.ISER,4),(view.sync.AIRCR,0),
                        (0x20000018,0),(view.VIEW,1),(view.CALLBACK,0xb81),
                        (0x20000530,0),(0x20000500,1),(0x20000300,0),(0x20000301,0)):
            with self.assertRaises(TransferError):
                view.store_word(p,addr,val,blocks)
        self.assertFalse(p.mock_calls)

    def test_unstable_or_unverified_clock(self):
        with self.assertRaises(TransferError):
            view.verify_time(None)
        with self.assertRaises(TransferError):
            view.verify_time(datetime.now(view.BJ)-timedelta(seconds=3))

    def test_single_trigger_and_abort(self):
        for fail in ('clock','rest','copy','mode',None):
            now=datetime(2026,12,20,15,48,1,tzinfo=view.BJ)
            p=Mock()
            with self.subTest(fail=fail), patch.object(view.watch,'identify'), \
                    patch.object(view,'idle',side_effect=[(now,400000),
                        (now+timedelta(seconds=5),400000 if fail=='clock' else 404000)]), \
                    patch.object(view,'sleep'), patch.object(view,'word',return_value=0), \
                    patch.object(view.rtc,'config'), patch.object(view.rtc,'select'), \
                    patch.object(view.rtc,'calendar',return_value=now+timedelta(seconds=9)), \
                    patch.object(view.guard,'rest') as rest, patch.object(view,'install') as copy, \
                    patch.object(view,'checks') as checks, patch.object(view,'store_word') as put, \
                    patch.object(view,'verify_time'), patch.object(view.watch,'sample') as observe:
                if fail=='rest': rest.side_effect=TransferError('low')
                if fail=='copy': copy.side_effect=TransferError('copy')
                if fail=='mode': checks.side_effect=[None,None,TransferError('mode')]
                if fail:
                    with self.assertRaises(TransferError):
                        view.trial(p)
                    p._request.assert_not_called()
                    observe.assert_not_called()
                    if fail!='mode': put.assert_not_called()
                    continue
                view.trial(p)
                self.assertEqual([c.args[1:3] for c in put.call_args_list],
                                 [(0x200000a8,0x20000301),(0x2000002c,0)])
                p._request.assert_called_once_with(bytes.fromhex(
                    '0500030d0400000005300000200d01000000'),3)
                observe.assert_called_once_with(p,sleep_profile=True)
