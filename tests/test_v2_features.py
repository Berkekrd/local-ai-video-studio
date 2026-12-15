import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from fastapi.testclient import TestClient

from app import creative, main, pipeline as p, store


def _write_silence_wav(path: Path, seconds: float = 1.4, sample_rate: int = 22050):
    frames = int(seconds * sample_rate)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(b'\x00\x00' * frames)


class V2FeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_out = p.OUT
        p.OUT = Path(self.temp.name)
        self.client = TestClient(main.app)

    def tearDown(self):
        p.OUT = self.old_out
        self.temp.cleanup()

    def test_multilingual_writer_prompts_en_tr_de(self):
        for code, expected in (('en', 'English'), ('tr', 'Turkish'), ('de', 'German')):
            prompt = creative.writer_prompt(code)
            self.assertIn(f'natural {expected} narration', prompt)
            self.assertIn('Visual and motion prompts must always be in English', prompt)

        fake_reply = {
            'message': {
                'content': json.dumps({
                    'title': 'Ein kurzer Test',
                    'scenes': [
                        {'narration': 'Hallo Welt, das ist ein lokaler Test.', 'image_prompt': 'sunlit library desk', 'motion_prompt': 'slow push in'},
                        {'narration': 'Alles läuft direkt auf deinem Rechner.', 'image_prompt': 'glowing workstation', 'motion_prompt': 'steady camera'},
                    ],
                })
            }
        }
        with patch.object(p, 'call', return_value=fake_reply) as mock_call:
            plan = creative.draft({'topic': 'Local AI', 'language': 'de', 'seconds': 15, 'age': '13+', 'style': 'cinematic'})
        self.assertEqual(plan['title'], 'Ein kurzer Test')
        self.assertEqual(plan['scenes'][0]['camera_motion'], 'auto')
        system_msg = mock_call.call_args.args[1]['messages'][0]['content']
        self.assertIn('German narration', system_msg)

    def test_model_profiles_aspect_ratios_and_camera_motions(self):
        sdxl = p.workflow('test prompt', 7, width=1344, height=768, model_profile='sdxl_turbo')
        self.assertEqual(sdxl['1']['inputs']['ckpt_name'], p.SDXL_CHECKPOINT)
        self.assertEqual(sdxl['5']['inputs']['steps'], 4)
        self.assertEqual(sdxl['4']['inputs']['width'], 1344)

        flux = p.workflow('test prompt', 9, width=1024, height=1024, model_profile='flux_schnell')
        self.assertEqual(flux['1']['inputs']['ckpt_name'], p.FLUX_CHECKPOINT)
        self.assertEqual(flux['4']['class_type'], 'EmptySD3LatentImage')
        self.assertEqual(flux['5']['inputs']['scheduler'], 'simple')

        for ratio, expected_video in (('9:16', (1080, 1920)), ('16:9', (1920, 1080)), ('1:1', (1080, 1080))):
            self.assertEqual(p.get_aspect_profile(ratio)['video'], expected_video)

        for motion in p.CAMERA_MOTIONS:
            filt = p.ken_burns_filter(0, 50, width=1920, height=1080, motion=motion)
            self.assertIn('scale=1920:1080', filt)
            if motion == 'static':
                self.assertNotIn('zoompan', filt)
            else:
                self.assertIn('1920x1080', filt)

    def test_ass_karaoke_subtitle_generation(self):
        ass = p.build_ass_captions(
            [('Hello {world} local AI video studio!', 0.0, 2.5), ('Second scene ready.', 2.5, 1.5)],
            width=1920,
            height=1080,
        )
        self.assertIn('PlayResX: 1920', ass)
        self.assertIn('PlayResY: 1080', ass)
        self.assertIn('{\\kf', ass)
        self.assertIn(r'\{world\}', ass)
        self.assertIn('Dialogue: 0,', ass)

    def test_sqlite_store_and_sse_stream_endpoint(self):
        with patch.object(main.pool, 'submit'):
            created = self.client.post('/api/jobs', json={
                'topic': 'A calm sunrise over Alpine peaks',
                'language': 'en',
                'aspect_ratio': '16:9',
                'model_profile': 'sdxl_turbo',
                'subtitle_style': 'karaoke',
                'transition': 'fade',
            }).json()
        job_id = created['id']
        self.assertTrue((p.OUT / 'studio.db').is_file())
        db_jobs = store.list_jobs(p.OUT)
        self.assertEqual(len(db_jobs), 1)
        self.assertEqual(db_jobs[0]['id'], job_id)
        self.assertEqual(db_jobs[0]['spec']['aspect_ratio'], '16:9')
        self.assertEqual(db_jobs[0]['spec']['language'], 'en')

        # Mark done so SSE stream yields initial snapshot and terminates cleanly
        main.update(main.folder(job_id), status='done', message='Finished')
        with self.client.stream('GET', f'/api/jobs/{job_id}/stream') as resp:
            self.assertEqual(resp.status_code, 200)
            self.assertIn('text/event-stream', resp.headers['content-type'])
            body = ''.join(resp.iter_text())
        self.assertIn('event: job', body)
        self.assertIn(job_id, body)
        self.assertIn('"status": "done"', body)

        # Delete removes from SQLite too
        self.assertEqual(self.client.delete(f'/api/jobs/{job_id}').status_code, 200)
        self.assertEqual(store.list_jobs(p.OUT), [])

    def test_music_upload_list_delete_and_validation(self):
        bad = self.client.post('/api/music/upload?name=evil.exe', content=b'abc')
        self.assertEqual(bad.status_code, 422)
        empty = self.client.post('/api/music/upload?name=ambient.mp3', content=b'')
        self.assertEqual(empty.status_code, 422)

        ok = self.client.post('/api/music/upload?name=ambient_bed.wav', content=b'RIFF0000WAVEfmt ')
        self.assertEqual(ok.status_code, 201)
        tracks = self.client.get('/api/music').json()['tracks']
        self.assertEqual([t['name'] for t in tracks], ['ambient_bed.wav'])

        deleted = self.client.delete('/api/music/ambient_bed.wav')
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get('/api/music').json()['tracks'], [])

    def test_single_scene_reroll_endpoint_and_cached_reuse(self):
        job_id = 'e' * 32
        f = p.OUT / job_id
        f.mkdir()
        plan = {
            'title': 'Mountain Story',
            'hook': 'First scene.',
            'character_guide': 'cinematic oil painting',
            'final_question': 'Second scene.',
            'scenes': [
                {'narration': 'First scene.', 'image_prompt': 'snowy peak', 'motion_prompt': 'slow pan', 'camera_motion': 'zoom_in'},
                {'narration': 'Second scene.', 'image_prompt': 'warm cabin', 'motion_prompt': 'gentle glow', 'camera_motion': 'pan_left'},
            ],
        }
        spec = {'series': 'custom', 'engine': 'local', 'aspect_ratio': '9:16', 'seed': 42}
        main.p.save(f / 'job.json', {'id': job_id, 'status': 'done', 'spec': spec, 'plan': plan})

        self.assertEqual(self.client.post(f'/api/jobs/{job_id}/scenes/9/reroll', json={}).status_code, 404)
        with patch.object(main.pool, 'submit') as submit:
            res = self.client.post(f'/api/jobs/{job_id}/scenes/1/reroll', json={
                'image_prompt': 'cozy cabin at twilight',
                'camera_motion': 'static',
                'seed': 777,
            })
            self.assertEqual(res.status_code, 202)
            submit.assert_called_once_with(main.work_reroll, f, 1, 777)

        updated = self.client.get(f'/api/jobs/{job_id}').json()
        self.assertEqual(updated['plan']['scenes'][1]['image_prompt'], 'cozy cabin at twilight')
        self.assertEqual(updated['plan']['scenes'][1]['camera_motion'], 'static')

        # Verify pipeline.reroll_scene only renders the target scene and preserves scene 0 audio
        _write_silence_wav(f / 'scene-00.wav', 1.2)
        _write_silence_wav(f / 'scene-01.wav', 1.2)
        with patch.object(p, '_render_scene_visual') as render_mock, patch.object(p, 'assemble_final') as assemble_mock:
            p.reroll_scene(f, spec, updated['plan'], 1, lambda m: None, new_seed=888)
        render_mock.assert_called_once()
        self.assertEqual(render_mock.call_args.args[3], 1)
        assemble_mock.assert_called_once()

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg/ffprobe required')
    def test_real_ffmpeg_karaoke_xfade_ducking_multiformat(self):
        job_dir = p.OUT / 'fftest'
        job_dir.mkdir()
        music_file = p.music_dir() / 'pad.wav'
        # Generate a real 2-second 440Hz music bed and 2 real 16:9 clips + voice WAVs via ffmpeg
        p.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:sample_rate=22050', '-t', '3', str(music_file)])
        for idx, color in enumerate(('navy', 'teal')):
            wav = job_dir / f'scene-{idx:02}.wav'
            p.run(['ffmpeg', '-y', '-f', 'lavfi', '-i', f'sine=frequency={440 + idx*110}:sample_rate=22050', '-t', '1.4', str(wav)])
            p.run([
                'ffmpeg', '-y',
                '-f', 'lavfi', '-i', f'color=c={color}:s=1920x1080:r=25:d=1.4',
                '-i', str(wav),
                '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
                str(job_dir / f'clip-{idx:02}.mp4'),
            ])
        plan = {
            'title': 'Multi-format Test',
            'hook': 'Hello open source video!',
            'character_guide': 'test',
            'final_question': 'Ready for YouTube HD.',
            'scenes': [
                {'narration': 'Hello open source video!', 'image_prompt': 'blue sky'},
                {'narration': 'Ready for YouTube HD.', 'image_prompt': 'green forest'},
            ],
        }
        spec = {
            'aspect_ratio': '16:9',
            'transition': 'fade',
            'subtitle_style': 'karaoke',
            'music_track': 'pad.wav',
            'music_volume': 0.25,
        }
        settings = {}
        p.assemble_final(job_dir, plan, spec, [1.4, 1.4], settings, lambda m: None)
        final_mp4 = job_dir / 'final.mp4'
        self.assertTrue(final_mp4.is_file() and final_mp4.stat().st_size > 1000)
        self.assertTrue((job_dir / 'captions.ass').is_file())
        self.assertTrue((job_dir / 'captions.srt').is_file())
        verify = json.loads((job_dir / 'verification.json').read_text(encoding='utf-8'))
        v_stream = next(s for s in verify['streams'] if s['codec_type'] == 'video')
        a_stream = next(s for s in verify['streams'] if s['codec_type'] == 'audio')
        self.assertEqual((v_stream['width'], v_stream['height']), (1920, 1080))
        self.assertEqual(v_stream['codec_name'], 'h264')
        self.assertEqual(a_stream['codec_name'], 'aac')
        self.assertEqual(settings['transition'], 'fade')
        self.assertEqual(settings['music_track'], 'pad.wav')
        # Full stream decode must exit 0
        p.run(['ffmpeg', '-v', 'error', '-i', str(final_mp4), '-f', 'null', '-'])


if __name__ == '__main__':
    unittest.main()
