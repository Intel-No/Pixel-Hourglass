"""Offline review of the archived 45d4b676 build. Never open HID."""
import json
from unittest import TestCase
from unittest.mock import Mock, patch
from tools import c1_sleep_flash as f
from tools.cw32_memap import TransferError
from tools import c1_periodic_watch as watch, dap_info_windows as hid


class SleepBuild(TestCase):
    def test_after_light_write_and_clock_evidence(self):
        from tools import c1_sleep_rewrite_1220 as r, c1_evening_clock_1220 as clock
        clock.light_inputs()
        def rows(path):
            data=[json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
            self.assertEqual(data[-1]['event'],'disconnected')
            return data
        write=rows(r.LIGHT_LOG)
        seq=['page_submit','page_verified','image_verified','ahben_restore_verified',
             'clock_submit','rtc_lock_sent','clock_set_once','sysresetreq_submit']
        self.assertEqual([v['event'] for v in write if v['event'] in seq],seq)
        by_name={v['event']:v for v in write}
        self.assertEqual(by_name['page_submit']['page'],1)
        self.assertTrue(by_name['page_verified']['locked'])
        self.assertEqual(by_name['image_verified']['sha256'],f.FINAL)
        self.assertEqual(by_name['image_verified']['unchanged_outside_pages'],65024)
        self.assertEqual([(v['count'],v['low']) for v in write if v['event']=='vdd_check'],
                         [(128,0),(32,0),(16,0)])
        cold=rows(f.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-214049.jsonl')
        self.assertEqual(cold[-3]['event'],'clock_stopped')
        self.assertFalse(cold[-4]['spi'])
        self.assertEqual(cold[-4]['stopped_calendar'],['0x261220','0x293858']*2)
        cal=rows(clock.LIGHT_LOG)
        self.assertEqual([v['event'] for v in cal if v['event'] in seq],['clock_submit','rtc_lock_sent'])
        self.assertEqual(cal[-3]['target'],'2026-12-20T21:42:16+08:00')
        final=rows(f.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-214331.jsonl')
        self.assertLess(cal[-1]['beijing'],'2026-12-20T21:43:00')
        self.assertGreater(final[0]['beijing'],'2026-12-20T21:43:00')
        samples=[v for v in final if v['event']=='sample']
        self.assertEqual([v['rtc'][11:19] for v in samples],['21:43:37','21:43:43'])
        for v in samples:
            self.assertEqual(v['rtc'][:19],v['after'][:19])
            self.assertEqual((v['nvic_enable'],v['nvic_pending'],v['spi']),('0x40','0x4',False))
            for k in ('pending','last_success','failures','recoveries','failed_at'):
                self.assertEqual(v[k],cold[-4][k])

    def test_after_light_page_one(self):
        from tools import c1_sleep_rewrite_1220 as r
        x=r.AfterLight(Mock())
        a,b,w=x.files()
        self.assertEqual((a,b,w),r.sources())
        self.assertNotEqual(r.LIGHT_LOG,r.LOG)
        self.assertEqual((x.plan,x.last,x.final_page),((1,),3,1))
        for page in (0,1,3):
            with self.assertRaises(TransferError):
                x.run_page(page,a[512:1024])
        self.assertFalse(x.p.mock_calls)
        with patch.object(r.Rewrite,'idle'),patch.object(x,'words',side_effect=[
                (watch.PANEL,0x200003a5),(0,)*16]):
            with self.assertRaises(TransferError):
                x.idle()

    def test_rewrite_and_post_reset_clock(self):
        from tools import c1_sleep_rewrite_1220 as rewrite, c1_evening_clock_1220 as evening
        evening.after_rewrite_inputs()
        def events(path):
            rows = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
            self.assertEqual(rows[-1]['event'], 'disconnected')
            return rows
        rows = events(rewrite.LOG)
        sequence = ['prior_complete','halted','sleep_context','handshake_verified',
                    'page_submit','page_verified','image_verified','ahben_restore_verified',
                    'clock_submit','rtc_lock_sent','clock_set_once','sysresetreq_submit']
        self.assertEqual([r['event'] for r in rows if r['event'] in sequence], sequence)
        by_name = {r['event']:r for r in rows}
        self.assertEqual(by_name['page_submit']['page'],1)
        self.assertTrue(by_name['page_verified']['locked'])
        self.assertEqual(by_name['image_verified']['sha256'], f.FINAL)
        self.assertEqual(by_name['image_verified']['unchanged_outside_pages'],65024)
        self.assertEqual([(r['count'],r['low']) for r in rows if r['event']=='vdd_check'],
                         [(128,0),(32,0),(16,0)])
        cold = events(f.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-211109.jsonl')
        self.assertEqual(cold[-3]['event'],'clock_stopped')
        self.assertEqual(cold[-4]['stopped_calendar'],['0x261220','0x291055']*2)
        log = events(evening.AFTER_LOG)
        self.assertEqual(log[-3]['target'],'2026-12-20T21:14:28+08:00')
        self.assertEqual([r['event'] for r in log if r['event'] in sequence],
                         ['clock_submit','rtc_lock_sent'])
        final = events(f.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-211537.jsonl')
        self.assertLess(log[-1]['beijing'],'2026-12-20T21:15:00')
        self.assertGreater(final[0]['beijing'],'2026-12-20T21:15:00')
        samples = [r for r in final if r['event']=='sample']
        self.assertEqual([r['rtc'][11:19] for r in samples],['21:15:43','21:15:49'])
        for r in samples:
            self.assertEqual(r['rtc'][:19],r['after'][:19])
            self.assertEqual((r['nvic_enable'],r['nvic_pending'],r['spi']),('0x40','0x4',False))
            for key in ('last_success','pending','failures','recoveries','failed_at'):
                self.assertEqual(r[key],cold[-4][key])

    def test_same_image_page_one_limits(self):
        from tools import c1_sleep_rewrite_1220 as rewrite
        x = rewrite.Rewrite(Mock())
        old, x.expected, writer = x.files()
        self.assertEqual(old, x.expected)
        self.assertEqual(f.digest(old), f.FINAL)
        self.assertEqual(f.digest(writer), f.WRITER)
        self.assertEqual(f.digest(old[512:1024]),
                         '0faae13ab2d08146a5a13e8ad53897052e311cdbd749ee0bda780028a0e7cc99')
        self.assertEqual((x.last,x.plan,x.final_page),(3,(1,),1))
        self.assertTrue(x.prior_context(0x28c,1))
        self.assertTrue(x.prior_context(0x292,0))
        for pc,mask in ((0x28c,0),(0x28c,2),(0x200,1),(0x292,1)):
            self.assertFalse(x.prior_context(pc,mask))
        for page, data in ((0,None),(1,old[512:1024]),(2,bytes(512)),(3,None)):
            with self.assertRaises(TransferError):
                x.run_page(page,data)
        x.last = 2
        with self.assertRaises(TransferError):
            x.run_page(1,old[:512])
        x.started = True
        with self.assertRaises(TransferError):
            x.run_page(1,old[512:1024])
        self.assertEqual(x.p.mock_calls,[])

    def test_evening_clock_after_detach(self):
        from tools import c1_evening_clock_1220 as evening
        evening.inputs()

        def evidence(path):
            rows = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
            self.assertEqual(rows[-1]['event'], 'disconnected')
            self.assertEqual([r['sha256'] for r in rows if r['event']=='image'], [watch.SLEEP_LOAD])
            return rows

        before = evidence(evening.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-205501.jsonl')
        self.assertEqual(before[-3]['event'], 'clock_stopped')
        cold = before[-4]
        self.assertEqual(cold['stopped_calendar'], ['0x261220','0x241220']*2)
        self.assertEqual(cold['failed_at']-cold['wait_ms'], 10000)
        log = evidence(evening.LOG)
        events = ('clock_submit','rtc_lock_sent','readback','clock_only')
        self.assertEqual([r['event'] for r in log if r['event'] in events], list(events))
        self.assertFalse(any(r['event'] in ('screen_request','page_submit','halted',
                                             'sysresetreq_submit','callback') for r in log))
        self.assertEqual(log[-3]['target'], '2026-12-20T20:57:22+08:00')
        after = evidence(evening.ROOT/'docs/SWD-C1-45d4b676-watch-20261220-205956.jsonl')
        self.assertLess(log[-1]['beijing'], '2026-12-20T20:58:00')
        self.assertGreater(after[0]['beijing'], '2026-12-20T20:59:00')
        a, b = [r for r in after if r['event']=='sample']
        self.assertEqual([r['rtc'][11:19] for r in (a,b)], ['21:00:02','21:00:08'])
        for r in (a,b):
            self.assertEqual(r['rtc'][:19], r['after'][:19])
            self.assertEqual((r['nvic_enable'],r['nvic_pending'],r['spi']), ('0x40','0x4',False))
            for k in ('editor','pending','last_success','failures','recoveries','failed_at'):
                self.assertEqual(r[k], cold[k])

    def test_stopped_then_clock_only_without_panel(self):
        def rows(suffix):
            path=f.ROOT/'docs'/('SWD-C1-45d4b676-'+suffix+'.jsonl')
            data=[json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
            self.assertEqual(data[-1]['event'],'disconnected')
            self.assertEqual([r['sha256'] for r in data if r['event']=='image'],[f.LOAD])
            return data
        cold=rows('watch-20261220-152726')
        self.assertEqual(cold[-3]['event'],'clock_stopped')
        self.assertEqual(cold[-4]['stopped_calendar'],['0x261220','0x232253']*2)
        self.assertEqual(cold[-4]['failed_at']-cold[-4]['wait_ms'],10000)
        cal=rows('calendar-only-once-20261220')
        self.assertFalse(hasattr(hid,'calendar_only_1220'))
        actions=['clock_submit','rtc_lock_sent','readback','clock_only']
        self.assertEqual([r['event'] for r in cal if r['event'] in actions],actions)
        self.assertFalse(any(r['event'] in ('sysresetreq_submit','screen_request',
                                            'page_submit','halted','callback') for r in cal))
        self.assertEqual(cal[-3]['target'],'2026-12-20T15:30:01+08:00')
        a,b=[r for r in rows('watch-20261220-153122') if r['event']=='sample']
        self.assertEqual([r['rtc'][11:19] for r in (a,b)],['15:31:28','15:31:34'])
        for r in (a,b):
            self.assertEqual(r['rtc'][:19],r['after'][:19])
            self.assertEqual((r['nvic_enable'],r['nvic_pending'],r['spi']),('0x40','0x4',False))
            for key in ('pending','since_ms','failures','recoveries','failed_at','reset'):
                self.assertEqual(r[key],cold[-4][key])

    def test_single_write_evidence(self):
        rows=[json.loads(line) for line in f.LOG.read_text(encoding='utf8').splitlines()]
        seq=['prior_complete','halted','prior_match','handshake_verified',
             'page_submit','page_verified','image_verified','ahben_restore_verified',
             'clock_submit','rtc_lock_sent','clock_set_once','sysresetreq_submit',
             'reset_sent_detach','power_request_released','disconnected']
        self.assertEqual([r['event'] for r in rows if r['event'] in seq],seq)
        d={r['event']:r for r in rows}
        self.assertEqual(d['prior_complete']['sha256'],f.minute.FINAL)
        self.assertEqual(d['prior_match']['old_pages'],f.ROLLBACK)
        self.assertEqual(d['page_submit']['page'],1)
        self.assertTrue(d['page_verified']['locked'])
        self.assertEqual(d['page_verified']['page'],1)
        self.assertEqual(d['image_verified']['sha256'],f.FINAL)
        self.assertEqual(d['image_verified']['unchanged_outside_pages'],65024)
        self.assertEqual(d['clock_set_once']['readback'],'2026-12-20T15:22:50+08:00')
        self.assertEqual([(r['count'],r['low']) for r in rows if r['event']=='vdd_check'],
                         [(128,0),(32,0),(16,0)])
        self.assertEqual([r['cr0'] for r in rows if r['event']=='lvd'],['0x121','0x0'])

    def test_readonly_gate(self):
        self.assertFalse(hasattr(hid,'sleep_page1_once'))
        self.assertEqual((watch.SLEEP_ELF,watch.SLEEP_LOAD),(f.ELF,f.LOAD))
        for minute,boundary in ((True,False),(False,True)):
            with self.assertRaises(TransferError):
                watch.observe(Mock(),dict(product='CMSIS-DAP_LU'),boundary=boundary,
                              minute=minute,ordinary_sleep=True)

    def test_page_and_wait(self):
        old,new,writer=f.sources()
        self.assertEqual([len(old),len(new),len(writer)],[65536,65536,276])
        self.assertEqual(new[:512],old[:512])
        self.assertEqual(new[1024:],old[1024:])
        self.assertEqual(sum(x!=y for x,y in zip(old,new)),60)
        # Thumb DSB, WFI, CPSIE i, ISB, CPSID i, back to the event test.
        self.assertEqual(new[0x286:0x296].hex(),'bff34f8f30bf62b6bff36f8f72b6dbe7')
        self.assertEqual(new[0x24e:0x256].hex(),'a36ae268134311d0')
        self.assertEqual(writer[14:16],bytes.fromhex('022d'))
        self.assertEqual(writer[60:68],bytes.fromhex('022d2dd0012d01d0'))
        self.assertEqual(writer[174:176],bytes.fromhex('0121'))

    def test_prohibit_other_pages_or_second_submission(self):
        u=f.SleepUpdate(Mock())
        old,u.expected,_=f.sources()
        with patch.object(f.previous.PeriodicUpdate,'run_page') as run, \
                patch.object(u,'power_check') as power:
            for n in range(128):
                with self.assertRaises(TransferError):
                    u.run_page(n,u.expected[512*n:512*(n+1)])
            run.assert_not_called()
            u.run_page(2,None)
            u.last=2
            for data in (None,old[512:1024],bytes(512),u.expected[:512]):
                with self.assertRaises(TransferError):
                    u.run_page(1,data)
            u.run_page(1,u.expected[512:1024])
            u.started=True
            with self.assertRaises(TransferError):
                u.run_page(1,u.expected[512:1024])
            u.last=1
            with self.assertRaises(TransferError):
                u.run_page(0,u.expected[:512])
            self.assertEqual([c.args[1] for c in run.call_args_list],[2,1])
            self.assertEqual([c.args for c in power.call_args_list],[('before_1',32),('after_1',16)])

    def test_no_erase_on_low_voltage(self):
        port=Mock()
        u=f.SleepUpdate(port)
        u.ready=Mock()
        u.idle=Mock()
        u.words=Mock(return_value=(0,0,0))
        u.comparator=Mock()
        u.select=Mock()
        u.debug=Mock()
        u.run_page=Mock()
        port._read_reg.side_effect=[0,0,2,0]
        with self.assertRaises(TransferError):
            u.execute()
        self.assertEqual(port._read_reg.call_count,3)
        self.assertEqual([c.args[0] for c in u.comparator.call_args_list],[True,False])
        self.assertFalse(u.started)
        u.debug.assert_not_called()
        u.run_page.assert_not_called()

    def test_interrupted_sequence_stays_closed(self):
        u=f.SleepUpdate(Mock())
        u.last=2
        u.expected=f.sources()[1]
        u.power_check=Mock(side_effect=TransferError('stop'))
        with patch.object(f.previous.PeriodicUpdate,'run_page') as actual:
            with self.assertRaises(TransferError):
                u.run_page(1,u.expected[512:1024])
            actual.assert_not_called()
            self.assertEqual(u.last,2)
            self.assertFalse(u.started)
