import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import main

class ApiTests(unittest.TestCase):
    def test_retry_keeps_approved_plan_and_log_is_downloadable(self):
        id = 'd' * 32
        f = main.p.OUT / id
        f.mkdir()
        main.p.save(f/'job.json', {'id':id,'status':'error','spec':{'engine':'local'},'plan':{'title':'Kept'},'review_confirmed':True})
        with patch.object(main.pool, 'submit') as submit:
            self.assertEqual(self.client.post(f'/api/jobs/{id}/retry').status_code,202)
            submit.assert_called_once_with(main.work, f, True)
            self.assertEqual(self.client.post(f'/api/jobs/{id}/retry').status_code,409)
        self.assertIn('yeniden', self.client.get(f'/api/jobs/{id}/files/production.log').text)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old = main.p.OUT
        main.p.OUT = Path(self.temp.name)
        self.client = TestClient(main.app)

    def tearDown(self):
        main.p.OUT = self.old
        self.temp.cleanup()

    def test_age_guard_and_path_guard(self):
        r = self.client.post('/api/jobs', json={'series':'suspense','topic':'Gizemli oda','age':'4-6','seconds':30})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.client.get('/api/jobs/invalid/files/voice.wav').status_code, 404)

    def test_review_required_and_duplicate_render_prevented(self):
        id = 'a' * 32
        f = main.p.OUT / id
        f.mkdir()
        fact = next(iter(main.p.FACTS))
        plan = {'title':'Mino', 'hook':'Merhaba', 'character_guide':main.p.CHARACTERS['children'], 'learning_fact':fact, 'final_question':main.p.FACTS[fact], 'scenes':[{'narration':fact+' '+main.p.FACTS[fact], 'image_prompt':'garden'}]}
        main.p.save(f / 'job.json', {'id':id,'status':'review','spec':{'series':'children'},'plan':plan})
        self.assertEqual(self.client.post(f'/api/jobs/{id}/approve', json={'plan':plan,'reviewed':False}).status_code, 422)
        unsafe = {**plan, 'scenes': [{'narration': 'Mino çiçeğin tadını denedi. '+fact, 'image_prompt':'garden'}]}
        self.assertEqual(self.client.post(f'/api/jobs/{id}/approve', json={'plan':unsafe,'reviewed':True}).status_code, 422)
        with patch.object(main.pool, 'submit') as submit:
            self.assertEqual(self.client.post(f'/api/jobs/{id}/approve', json={'plan':plan,'reviewed':True}).status_code, 202)
            self.assertEqual(self.client.post(f'/api/jobs/{id}/approve', json={'plan':plan,'reviewed':True}).status_code, 409)
            submit.assert_called_once()

    def test_restart_marks_interrupted_work(self):
        f = main.p.OUT / ('b' * 32)
        f.mkdir()
        main.p.save(f/'job.json', {'status':'rendering'})
        with TestClient(main.app):
            self.assertEqual(json.loads((f/'job.json').read_text(encoding='utf-8'))['status'], 'error')

    def test_custom_series_persist_and_jobs_snapshot_settings(self):
        self.assertEqual(self.client.get('/api/series').json(), [])
        body = {'name': 'Uzay', 'description': 'Bir keşif yolculuğu', 'style': 'watercolor space'}
        r = self.client.post('/api/series', json=body)
        self.assertEqual(r.status_code, 201)
        series = r.json()
        with patch.object(main.pool, 'submit'):
            job = self.client.post('/api/jobs', json={'series':series['id'], 'topic':'Uzayda keşif', 'title':'Benim Başlığım'}).json()
        self.assertEqual(job['spec']['series_config']['style'], body['style'])
        self.assertEqual(self.client.put('/api/series/'+series['id'], json={**body, 'style':'ink'}).status_code, 200)
        self.assertEqual(self.client.get('/api/jobs/'+job['id']).json()['spec']['series_config']['style'], body['style'])
        self.assertEqual(self.client.get('/api/series').json()[0]['style'], 'ink')

    def test_unknown_series_and_cloud_without_consent_rejected(self):
        with patch.object(main.pool, 'submit') as submit:
            for body in ({'series':'../../secret','topic':'test'}, {'topic':'test','engine':'huggingface'}):
                self.assertEqual(self.client.post('/api/jobs', json=body).status_code, 422)
            submit.assert_not_called()

    def test_custom_guide_edit_and_preview_access(self):
        id = 'c' * 32
        f = main.p.OUT / id
        f.mkdir()
        plan = {'title':'Uzay', 'hook':'Başlangıç.', 'final_question':'Son.', 'character_guide':'ink', 'scenes':[{'narration':'Bir yıldız parladı.', 'image_prompt':'star in space'}]}
        main.p.save(f/'job.json', {'id':id, 'status':'review', 'spec':{'series':'custom'}, 'plan':plan})
        (f/'scene-00.png').write_bytes(b'preview')
        self.assertEqual(self.client.get(f'/api/jobs/{id}/previews').json(), ['scene-00.png'])
        self.assertEqual(self.client.get(f'/api/jobs/{id}/files/scene-00.png').content, b'preview')
        self.assertEqual(self.client.get(f'/api/jobs/{id}/files/job.json').status_code, 404)
        with patch.object(main.pool, 'submit'):
            self.assertEqual(self.client.post(f'/api/jobs/{id}/approve', json={'plan':{**plan,'character_guide':'watercolor'}, 'reviewed':True}).status_code, 202)

    def test_local_video_engine_and_delete_endpoints(self):
        s = self.client.post('/api/series', json={'name': 'Açık Kaynak', 'description': 'Test', 'style': '3d'}).json()
        self.assertEqual(self.client.delete('/api/series/' + s['id']).status_code, 200)
        self.assertEqual(self.client.get('/api/series').json(), [])
        with patch.object(main.pool, 'submit'):
            job = self.client.post('/api/jobs', json={'topic': 'Kedi bahçede oynuyor', 'engine': 'local_video', 'seed': 99}).json()
        self.assertEqual(job['spec']['engine'], 'local_video')
        self.assertEqual(job['spec']['seed'], 99)
        # Running/queued job cannot be deleted
        self.assertEqual(self.client.delete('/api/jobs/' + job['id']).status_code, 409)
        # Done/error job can be deleted cleanly
        main.update(main.folder(job['id']), status='done', message='Bitti')
        self.assertEqual(self.client.delete('/api/jobs/' + job['id']).status_code, 200)
        self.assertEqual(self.client.get('/api/jobs/' + job['id']).status_code, 404)

    def test_health_and_voices_report_open_source_readiness(self):
        def fake_call(url, payload=None, **kwargs):
            if url.endswith('/api/tags'):
                return {'models': [{'name': 'qwen3:4b'}, {'name': 'qwen2.5vl:3b'}]}
            if url.endswith('/system_stats'):
                return {'devices': []}
            if url.endswith('/object_info/CheckpointLoaderSimple'):
                return {'CheckpointLoaderSimple': {'input': {'required': {'ckpt_name': [[main.p.CHECKPOINT, main.p.LTX_CHECKPOINT]]}}}}
            if url.endswith('/object_info/CLIPLoader'):
                return {'CLIPLoader': {'input': {'required': {'clip_name': [[main.p.LTX_TEXT_ENCODER]]}}}}
            raise AssertionError(url)
        with patch.object(main.p, 'call', side_effect=fake_call), patch.object(main.p, 'MODEL', 'qwen3:4b'):
            h = self.client.get('/api/health').json()
        self.assertTrue(h['llm_ready'])
        self.assertTrue(h['vision_ready'])
        self.assertTrue(h['checkpoint_ready'])
        self.assertTrue(h['ltx_ready'])
        self.assertFalse(h['cloud_enabled'])
        v = self.client.get('/api/voices')
        self.assertEqual(v.status_code, 200)
        self.assertIn('local', v.json())

    def test_modular_frontend_and_static_assets_served(self):
        root = self.client.get('/')
        self.assertEqual(root.status_code, 200)
        self.assertIn('/static/styles.css', root.text)
        self.assertIn('/static/i18n.js', root.text)
        self.assertIn('/static/app.js', root.text)
        for asset in ('/static/styles.css', '/static/i18n.js', '/static/app.js'):
            res = self.client.get(asset)
            self.assertEqual(res.status_code, 200, asset)
            self.assertTrue(len(res.text) > 100, asset)

if __name__ == '__main__':
    unittest.main()
