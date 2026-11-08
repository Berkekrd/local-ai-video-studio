import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from app import pipeline as p

class ComfyTrackingTests(unittest.TestCase):
    def run_image(self, history):
        self.messages = []
        self.graphs = []
        self.tick = 0
        def clock():
            self.tick += 1000
            return self.tick
        def call(url, payload=None, **kwargs):
            if url.endswith('/prompt'):
                self.graphs.append(json.loads(json.dumps(payload['prompt'])))
                return {'prompt_id':'job'}
            if '/history/' in url:
                return next(history)
            if url.endswith('/queue'):
                return {'queue_running':[[0,'job']], 'queue_pending':[]}
            if url.endswith('/system_stats'):
                return {'devices':[{'name':'test GPU','vram_total':6*1024**3,'vram_free':2*1024**3}]}
            raise AssertionError(url)
        ws = SimpleNamespace(create_connection=Mock(side_effect=OSError('no socket')))
        with tempfile.TemporaryDirectory() as tmp, patch.dict('sys.modules', {'websocket':ws}), patch.object(p, 'call', side_effect=call), patch.object(p.time, 'sleep'), patch.object(p.time, 'monotonic', side_effect=clock), patch.object(p.SESSION, 'get') as get:
            get.return_value.content = b'image'
            target = Path(tmp)/'scene-00.png'
            p.image('garden',42,target,progress=self.messages.append)
            self.assertEqual(target.read_bytes(), b'image')

    def test_waits_beyond_fifteen_minutes_and_reports_gpu(self):
        self.run_image(iter([{}, {'job':{'outputs':{'7':{'images':[{'filename':'a.png'}]}}}}]))
        self.assertTrue(any('süre sınırı yok' in m for m in self.messages))
        self.assertTrue(any('VRAM 4.00/6.00' in m for m in self.messages))

    def test_completed_empty_cache_is_resaved_once(self):
        self.run_image(iter([{'job':{'status':{'completed':True},'outputs':{}}}, {'job':{'outputs':{'7':{'images':[{'filename':'a.png'}]}}}}]))
        self.assertEqual(len(self.graphs),2)
        self.assertNotEqual(self.graphs[0]['7']['inputs']['filename_prefix'],self.graphs[1]['7']['inputs']['filename_prefix'])

    def test_real_error_is_not_ignored(self):
        with self.assertRaisesRegex(RuntimeError, 'out of memory'):
            self.run_image(iter([{'job':{'status':{'status_str':'error','messages':['out of memory']}}}]))

    def test_repeated_empty_completed_output_fails_immediately(self):
        with self.assertRaisesRegex(RuntimeError, 'görsel çıktısı döndürmedi'):
            self.run_image(iter([{'job':{'status':{'completed':True}}}]*2))

if __name__ == '__main__':
    unittest.main()
