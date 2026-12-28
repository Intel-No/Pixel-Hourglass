"""Check first C1 session records offline. No debugger connection or firmware execution."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import unittest

from tools.c1_status import decode_scheduler

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
ARTIFACT = ROOT / 'build/cw32/commission/041a3e35/c1-retained-rtc.elf'
ORIGINAL = ROOT / 'backup/C1-0266-A14-20261215-000220-741015/target/main'


def log(session):
    p = DOCS / f'SWD-C1-{session}-2026-12-15.jsonl'
    return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]


def selected(rows, event):
    return [r for r in rows if r['event'] == event]


class CommissionEvidence(unittest.TestCase):
    def test_session_closed(self):
        for session in ('preflight','c1-041a3e35-pages-15-to-0-once','rtc-check','recheck-041a3e35'):
            rows = log(session)
            self.assertEqual([r['event'] for r in rows[-2:]],
                             ['power_request_released','disconnected'])
            self.assertFalse(selected(rows, 'error') or selected(rows, 'stopped'))

    def test_single_pass(self):
        rows = log('c1-041a3e35-pages-15-to-0-once')
        expected = list(range(15,-1,-1))
        for action in ('page_submit','page_verified'):
            self.assertEqual([r['page'] for r in selected(rows,action)], expected)
        self.assertTrue(all(r['locked'] for r in selected(rows,'page_verified')))
        self.assertEqual([r['size'] for r in selected(rows,'readback')], [16384,32768,49152,65536])
        check, = selected(rows,'image_verified')
        self.assertEqual(check['sha256'],'652a86846f155a8eade61ed874befd387029442b5469b8b49070d6e31e5edb79')
        self.assertEqual(check['tail116'],selected(rows,'factory_match')[0]['tail116'])
        self.assertEqual(check['unchanged_bytes'],65536-8076)
        self.assertEqual(selected(rows,'ahben_restore_verified')[0]['value'],'0x30')
        self.assertEqual(len(selected(rows,'sysresetreq_submit')),1)
        self.assertEqual(selected(rows,'running_sample')[0]['diagnostic'],2)

    @unittest.skipUnless(ARTIFACT.is_file() and ORIGINAL.is_dir(), 'Local private files required')
    def test_against_private_files(self):
        rows = log('c1-041a3e35-pages-15-to-0-once')
        inputs, = selected(rows,'files')
        elf = ARTIFACT.read_bytes()
        self.assertEqual(sha256(elf).hexdigest(),inputs['elf'])
        original = (ORIGINAL/'flash-1.bin').read_bytes()
        self.assertEqual(original,(ORIGINAL/'flash-2.bin').read_bytes())
        self.assertEqual(sha256(original).hexdigest(),inputs['factory'])
        image = elf[4096:0x2f84] + elf[0x3000:0x3008] + original[8076:]
        self.assertEqual(sha256(image).hexdigest(),selected(rows,'image_verified')[0]['sha256'])
        for entry in selected(rows,'page_submit'):
            pos = entry['page']*512
            self.assertEqual(sha256(image[pos:pos+512]).hexdigest(),entry['sha256'])
        match, = selected(log('recheck-041a3e35'),'match')
        self.assertEqual(sha256(image[:8192]).hexdigest(),match['sha256_8192'])

    def test_actual_first_frame_abi(self):
        # Raw historic log labeled the last two little-endian 32-bit words
        # state and fault. Repack those words before applying the ELF offsets.
        row, = selected(log('recheck-041a3e35'),'sample')
        raw = pack('<12i', *row['last_success'], *row['pending'], row['state'], row['fault'])
        frame = decode_scheduler(raw)
        self.assertEqual(row['diagnostic'],3)
        self.assertEqual(frame['last_success'],(2027,1,1,20,43))
        self.assertEqual((frame['state'],frame['fault'],frame['since_ms']), (0,0,1))

class DisplayEvidence(unittest.TestCase):
    def test_verified_update(self):
        rows = log('d327f95e-pages-14-to-0-once')
        self.assertEqual([r['event'] for r in rows[-2:]], ['power_request_released','disconnected'])
        self.assertEqual([r['page'] for r in selected(rows,'writer_stop')],list(range(15,-1,-1)))
        for event in ('page_submit','page_verified'):
            self.assertEqual([r['page'] for r in selected(rows,event)],list(range(14,-1,-1)))
        self.assertTrue(all(r['locked'] for r in selected(rows,'page_verified')))
        result, = selected(rows,'image_verified')
        self.assertEqual(result['sha256'],'ef3f880a2eede5c63359726d958bfb2837f8f1743818e918c540b0992785567f')
        self.assertEqual(result['tail108'],selected(rows,'prior_match')[0]['tail108'])
        self.assertEqual(result['unchanged_bytes'],65536-7572)
        self.assertEqual(selected(rows,'ahben_restore_verified')[0]['value'],'0x30')
        self.assertEqual(len(selected(rows,'sysresetreq_submit')),1)
        boot, = selected(rows,'startup')
        self.assertEqual((boot['diagnostic'],boot['first'],boot['last']),(3,3,0))
        self.assertEqual([(r['frame'],r['mode']) for r in selected(rows,'frame_agrees')],
                         [([2026,12,15,20,m],1) for m in (13,14)])

    def test_local_time(self):
        from tools.c1_time import packed,unpacked
        for tag in ('Beijing-sync','d327f95e-pages-14-to-0-once'):
            rows = log(tag)
            event, = selected(rows,'set_once')
            fields = tuple(int(event[k],16) for k in ('date','time'))
            at = unpacked(*fields)
            self.assertEqual(packed(at),fields)
            self.assertEqual(at.isoformat(),event['target'])
            self.assertEqual(at.strftime('%Y%m%d%w%z'),'202612152+0800')
            self.assertLess(selected(rows,'access_closed_key_sent')[0]['duration_ms'],1000)
            self.assertLess(abs(selected(rows,'verify_time')[0]['host_minus_rtc']),1.6)

    def test_key_edges(self):
        rows=log('keys-d327f95e')
        self.assertEqual([r['masked'] for r in selected(rows,'low')],[4,8])
        self.assertEqual([r['masked'] for r in selected(rows,'release')],[12,12])
        back, = selected(rows,'restored')
        self.assertEqual([back[k] for k in ('pur','analog','direction','afrl')],[128,127,255,0])
        self.assertEqual([r['event'] for r in rows[-2:]],['power_request_released','disconnected'])

    @unittest.skipUnless(ARTIFACT.is_file() and ORIGINAL.is_dir(), 'Local private files required')
    def test_update_files(self):
        from tools.c1_display_flash import sources,digest
        old,new,_ = sources()
        rows=log('d327f95e-pages-14-to-0-once')
        self.assertEqual(new[7572:],old[7572:])
        self.assertEqual(digest(new),selected(rows,'image_verified')[0]['sha256'])
        for item in selected(rows,'page_submit'):
            off=item['page']*512
            self.assertEqual(digest(new[off:off+512]),item['sha256'])

class KeysEvidence(unittest.TestCase):
    def test_keys_update(self):
        rows = log('4fa40001-pages-19-to-0-once')
        self.assertEqual([r['event'] for r in rows[-2:]], ['power_request_released','disconnected'])
        self.assertEqual([r['page'] for r in selected(rows,'writer_stop')],list(range(20,-1,-1)))
        for event in ('page_submit','page_verified'):
            self.assertEqual([r['page'] for r in selected(rows,event)],list(range(19,-1,-1)))
        self.assertTrue(all(r['locked'] for r in selected(rows,'page_verified')))
        result, = selected(rows,'image_verified')
        self.assertEqual(result['sha256'],'13c342948ab76bb85779f0af6018db4c4c8a24e0e42523d2fcd171db109bb08c')
        self.assertEqual(result['tail'],selected(rows,'prior_match')[0]['tail'])
        self.assertEqual(result['unchanged_bytes'],65536-9736)
        self.assertEqual(selected(rows,'ahben_restore_verified')[0]['value'],'0x30')
        self.assertEqual(len(selected(rows,'sysresetreq_submit')),1)
        boot, = selected(rows,'startup')
        self.assertEqual((boot['diagnostic'],boot['first'],boot['last']),(3,3,0))
        inputs, = selected(rows,'buttons')
        self.assertEqual([inputs[k] for k in ('dir','pull','analog','rise','fall','released')],
                         [12,12,0,12,12,12])
        self.assertEqual(len(selected(rows,'set_once')),1)
        self.assertLess(abs(selected(rows,'verify_time')[0]['host_minus_rtc']),1.6)
        self.assertEqual(len(selected(rows,'frame_agrees')),2)

    @unittest.skipUnless(ARTIFACT.is_file() and ORIGINAL.is_dir(), 'Local private files required')
    def test_keys_private_files(self):
        from tools.c1_keys_flash import sources,digest
        old,new,writer = sources()
        rows=log('4fa40001-pages-19-to-0-once')
        self.assertEqual(new[9736:],old[9736:])
        self.assertEqual(digest(new),selected(rows,'image_verified')[0]['sha256'])
        self.assertEqual(digest(writer),selected(rows,'files')[0]['writer'])
        for item in selected(rows,'page_submit'):
            off=item['page']*512
            self.assertEqual(digest(new[off:off+512]),item['sha256'])

    def test_cold_boot_observation(self):
        rows = [json.loads(s) for s in (DOCS/'SWD-C1-4fa40001-boot-values-2026-12-16.jsonl')
                .read_text(encoding='utf8').splitlines()]
        self.assertEqual(len(selected(rows,'rtc')),2)
        for r in selected(rows,'rtc'):
            self.assertEqual([int(r[k],16) for k in ('cr0','cr1','ier','psc','date','rtc_time')],
                             [0,0,0,0x3fff,0x1000,0x120000])
        for r in selected(rows,'startup'):
            self.assertEqual((r['diag'],r['elapsed'],r['last']),(2,2000,2))
        self.assertEqual(rows[-1]['event'],'disconnected')

    @unittest.skipUnless(ARTIFACT.is_file() and ORIGINAL.is_dir(), 'Local private files required')
    def test_cold_image(self):
        from tools.c1_cold_flash import LOG, sources, digest
        old,new,writer = sources()
        rows = [json.loads(s) for s in LOG.read_text(encoding='utf8').splitlines()]
        self.assertEqual(new[9916:],old[9916:])
        self.assertEqual(digest(new),selected(rows,'image_verified')[0]['sha256'])
        self.assertEqual(digest(writer),selected(rows,'files')[0]['writer'])
        for step in ('page_submit','page_verified'):
            self.assertEqual([r['page'] for r in selected(rows,step)], list(range(19,-1,-1)))
        for r in selected(rows,'page_submit'):
            off=r['page']*512
            self.assertEqual(r['sha256'],digest(new[off:off+512]))
        self.assertTrue(all(r['locked'] for r in selected(rows,'page_verified')))
        self.assertEqual(selected(rows,'readback')[-1]['size'],65536)
        self.assertEqual(selected(rows,'ahben_restore_verified')[0]['value'],'0x30')
        self.assertEqual(len(selected(rows,'sysresetreq_submit')),1)
        self.assertEqual(selected(rows,'cold_screen')[-1]['editor'],'0x101')
        self.assertEqual(len(selected(rows,'cold_editor_ready')),1)
        self.assertEqual(rows[-1]['event'],'disconnected')

    def test_cold_save_and_pre_recovery_timeouts(self):
        from tools.c1_cold_save import LOG
        rows = [json.loads(s) for s in LOG.read_text(encoding='utf8').splitlines()]
        self.assertEqual(len(selected(rows,'save_submit')),1)
        self.assertLess(abs(selected(rows,'verify_time')[0]['host_minus_rtc']),1.6)
        self.assertEqual(rows[-1]['event'],'disconnected')
        for name,mode,minute in [('powerwait',1,41),('full-wait',2,45)]:
            path=DOCS / f'SWD-C1-24a4db5e-{name}-2026-12-16.jsonl'
            rows=[json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
            panel=selected(rows,'panel')[0]['data']
            self.assertEqual(int(panel[1],16)-int(panel[2],16),10000)
            display=selected(rows,'display')[0]
            self.assertEqual((display['mode'],display['stage'],display['state'],display['fault']),
                             (mode,6,3,2))
            self.assertEqual(display['pending'][-1],minute)
            self.assertEqual(display['last_success'][-1],minute-1)

    @unittest.skipUnless(ARTIFACT.is_file() and ORIGINAL.is_dir(), 'Local private files required')
    def test_recover_image(self):
        from tools.c1_recover_flash import LOG, sources, digest
        old,new,writer = sources()
        rows = [json.loads(s) for s in LOG.read_text(encoding='utf8').splitlines()]
        self.assertEqual(new[10500:],old[10500:])
        self.assertEqual(digest(new),selected(rows,'image_verified')[0]['sha256'])
        self.assertEqual(digest(writer),selected(rows,'files')[0]['writer'])
        for step in ('page_submit','page_verified'):
            self.assertEqual([r['page'] for r in selected(rows,step)], list(range(20,-1,-1)))
        for r in selected(rows,'page_submit'):
            off=r['page']*512
            self.assertEqual(r['sha256'],digest(new[off:off+512]))
        self.assertTrue(all(r['locked'] for r in selected(rows,'page_verified')))
        self.assertEqual(selected(rows,'readback')[-1]['size'],65536)
        self.assertEqual(selected(rows,'ahben_restore_verified')[0]['value'],'0x30')
        self.assertEqual(len(selected(rows,'sysresetreq_submit')),1)
        self.assertEqual(len(selected(rows,'set_once')),1)
        self.assertLess(abs(selected(rows,'verify_time')[0]['host_minus_rtc']),1.6)
        self.assertEqual(rows[-1]['event'],'disconnected')
