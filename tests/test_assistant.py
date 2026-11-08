import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import main, assist, pipeline

class AssistantTests(unittest.TestCase):
    def test_multilingual_voices_are_selectable(self):
        with patch.object(main.pool,'submit'):
            for name in ['Andrew','Ava','Brian','Emma']:
                r=self.client.post('/api/voice-preview',json={'voice_id':f'en-US-{name}MultilingualNeural','voice_consent':True})
                self.assertEqual(r.status_code,202)

    def test_reel_download_has_no_duration_or_size_filter(self):
        from types import SimpleNamespace
        f=Path(self.tmp.name)/'reference'
        f.mkdir()
        (f/'source.mp4').write_bytes(b'video')
        def run(args):
            if args[0]=='ffprobe':
                return SimpleNamespace(stdout=json.dumps({'format':{'duration':'300'},'streams':[{'codec_type':'video'}]}))
            Path(args[-1]).write_bytes(b'frame')
        with patch.object(assist.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=b'{}',stderr=b'')) as download, patch.object(pipeline,'run',side_effect=run), patch.object(pipeline,'call',return_value={'response':'visible frame','message':{'content':'{"brief":"Özet"}'}}):
            result=assist.analyze(f,'https://www.instagram.com/reel/Debaytloga1/',lambda msg:None)
        self.assertEqual(result['duration'],300)
        args=download.call_args.args[0]
        self.assertNotIn('--max-filesize',args)
        self.assertNotIn('--match-filter',args)
        self.assertIn('bestvideo+bestaudio/best',args)
        self.assertNotIn('timeout',download.call_args.kwargs)

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.patch=patch.object(main.p,'OUT',Path(self.tmp.name))
        self.patch.start()
        self.client=TestClient(main.app)
    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()
    def test_reference_url_rejects_internal_and_non_reel_urls(self):
        for url in ['http://127.0.0.1/private','https://instagram.com.evil.test/reel/abcdef/','https://instagram.com/profile/','https://evil@instagram.com/reel/abcdef/','https://instagram.com:8080/reel/abcdef/']:
            with self.assertRaises(ValueError):assist.reel_url(url)
        self.assertEqual(assist.reel_url('https://www.instagram.com/reels/abcdef/?igsh=secret'),'https://www.instagram.com/reel/abcdef/')
    def test_actions_only_schedule_requested_worker(self):
        with patch.object(main.pool,'submit') as submit:
            self.assertEqual(self.client.get('/').status_code,200)
            submit.assert_not_called()
            r=self.client.post('/api/suggestions',json={'topic':'Uzayda keşif'})
            self.assertEqual(r.status_code,202)
            self.assertEqual(r.json()['kind'],'suggestions')
            self.assertEqual(list(main.p.OUT.glob('*/job.json')),[])
            submit.assert_called_once()
    def test_voice_online_requires_explicit_consent(self):
        with patch.object(main.pool,'submit') as submit:
            self.assertEqual(self.client.post('/api/voice-preview',json={'voice_id':'tr-TR-EmelNeural'}).status_code,422)
            self.assertEqual(self.client.post('/api/jobs',json={'topic':'Uzay','voice_id':'tr-TR-AhmetNeural'}).status_code,422)
            submit.assert_not_called()
            self.assertEqual(self.client.post('/api/voice-preview',json={'voice_id':'tr-TR-EmelNeural','voice_consent':True}).status_code,202)
    def test_reference_snapshot_is_stored_and_missing_rejected(self):
        f=main.new_assistant('reference')
        main.p.save(f/'task.json',{'id':f.name,'kind':'reference','status':'done','result':{'brief':'Watercolor forest','duration':12,'limitation':'3 frames'}})
        with patch.object(main.pool,'submit'):
            r=self.client.post('/api/jobs',json={'topic':'Orman gezisi','reference_id':f.name})
            self.assertEqual(r.status_code,202)
            self.assertEqual(r.json()['spec']['reference']['brief'],'Watercolor forest')
            self.assertEqual(self.client.post('/api/suggestions',json={'reference_id':'a'*32}).status_code,404)
        self.assertEqual(self.client.get('/api/assistant/'+f.name+'/task.json').status_code,404)
    def test_upload_limit_removes_partial_and_does_not_schedule(self):
        with patch.object(assist,'MAX_BYTES',3),patch.object(main.pool,'submit') as submit:
            self.assertEqual(self.client.post('/api/references/upload',content=b'1234').status_code,413)
            submit.assert_not_called()
            self.assertEqual(list(main.p.OUT.glob('assistant/*/source.mp4')),[])
    def test_reference_upload_queues_analysis_only(self):
        with patch.object(main.pool,'submit') as submit:
            r=self.client.post('/api/references/upload',content=b'fake video')
            self.assertEqual(r.status_code,202)
            self.assertEqual(r.json()['kind'],'reference')
            submit.assert_called_once()
    def test_suggestion_validation(self):
        result={'suggestions':[{'title':'Başlık','topic':'Özgün konu','style':'watercolor'}]*3}
        with patch.object(pipeline,'call',return_value={'message':{'content':json.dumps(result)}}):
            self.assertEqual(len(assist.suggestions({'topic':'Orman'})['suggestions']),3)
        with patch.object(pipeline,'call',return_value={'message':{'content':'{}'}}):
            with self.assertRaises(ValueError):assist.suggestions({})
    def test_voice_validation_before_network(self):
        with self.assertRaises(ValueError):pipeline.tts('test',Path('unused.wav'),{'voice_id':'tr-TR-EmelNeural'})
        with self.assertRaises(ValueError):pipeline.tts('test',Path('unused.wav'),{'voice_id':'piper','voice_rate':1000})

if __name__=='__main__':unittest.main()
