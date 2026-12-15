import unittest
import json
from unittest.mock import patch
from unittest.mock import Mock
from pathlib import Path
import tempfile
from app import pipeline
from app.pipeline import captions, ken_burns_filter, ltx_workflow, stamp, validate_plan, workflow

class CoreTests(unittest.TestCase):
    def test_cloud_requires_consent_and_validates_mp4(self):
        fake = Mock()
        client = fake.InferenceClient.return_value
        spec = {'topic':'A garden', 'cloud_consent':False}
        with tempfile.TemporaryDirectory() as tmp, patch.dict('sys.modules', {'huggingface_hub':fake}), patch.dict('os.environ', {'HF_TOKEN':'test-secret'}):
            with self.assertRaises(ValueError):
                pipeline.cloud_video(Path(tmp), spec)
            client.text_to_video.assert_not_called()
            spec['cloud_consent'] = True
            client.text_to_video.return_value = b'<html>Error</html>'
            with self.assertRaises(ValueError):
                pipeline.cloud_video(Path(tmp), spec)
            self.assertFalse((Path(tmp)/'final.mp4').exists())
            client.text_to_video.return_value = b'\x00\x00\x00\x20ftypisom' + b'video'
            pipeline.cloud_video(Path(tmp), spec)
            self.assertTrue((Path(tmp)/'final.mp4').exists())
            self.assertNotIn('test-secret', (Path(tmp)/'settings.json').read_text())
            client.text_to_video.side_effect = RuntimeError('test-secret')
            with self.assertRaises(RuntimeError) as exc:
                pipeline.cloud_video(Path(tmp), spec)
            self.assertNotIn('test-secret', str(exc.exception))

    def test_custom_draft_keeps_title_and_runs_local_review(self):
        generated = {
            'title': 'Model title',
            'scenes': [
                {'narration': 'Mumlar parladı.', 'image_prompt': 'birthday cake', 'motion_prompt': 'Candle flames flicker gently.'},
                {'narration': 'Herkes alkışladı.', 'image_prompt': 'friends clapping', 'motion_prompt': 'Friends smile and clap softly.'},
            ],
        }
        replies = [{'message': {'content': json.dumps(generated)}}, {'message': {'content': json.dumps({'safe': True, 'reason': 'Uygun.'})}}]
        spec = {'series': 'custom', 'topic': 'Doğum günü', 'title': 'Benim başlığım', 'style': 'watercolor', 'seconds': 15, 'age': '13+'}
        with patch.object(pipeline, 'call', side_effect=replies) as call:
            plan = pipeline.draft(spec)
        self.assertEqual(plan['title'], 'Benim başlığım')
        self.assertEqual(plan['character_guide'], 'watercolor')
        self.assertNotIn('learning_fact', plan)
        self.assertEqual(plan['local_review']['safe'], True)
        self.assertEqual(len(call.call_args_list), 2)
        self.assertIn('short film writer', call.call_args_list[0].args[1]['messages'][0]['content'])

    def test_captions_cover_actual_audio_without_gaps_and_handle_empty(self):
        entries, following = captions('Bir iki üç dört beş altı yedi sekiz dokuz', 1.25, 4.5, 5)
        self.assertEqual(following, 7)
        self.assertIn('00:00:01,250 --> 00:00:04,750', entries[0])
        self.assertIn('00:00:04,750 --> 00:00:05,750', entries[1])
        empty_entries, same_idx = captions('   \n\t ', 2.0, 3.0, 7)
        self.assertEqual(empty_entries, [])
        self.assertEqual(same_idx, 7)

    def test_invalid_model_output_rejected(self):
        for plan in (None, {}, {'scenes': []}):
            with self.assertRaises(ValueError):
                validate_plan(plan)

    def test_workflow_fits_low_vram_and_uses_one_image(self):
        graph = workflow('garden', 42)
        self.assertEqual(graph['4']['inputs'], {'width': 432, 'height': 768, 'batch_size': 1})
        self.assertEqual(graph['5']['inputs']['seed'], 42)
        self.assertEqual(stamp(3599.9996), '01:00:00,000')

    def test_ltx_workflow_enforces_grid_and_uses_native_comfy_nodes(self):
        graph = ltx_workflow('scene-00.png', 'Character waves gently.', 77, width=450, height=770, length=50, steps=8)
        self.assertEqual(graph['1']['class_type'], 'CheckpointLoaderSimple')
        self.assertEqual(graph['2']['inputs']['type'], 'ltxv')
        self.assertEqual(graph['5']['inputs']['image'], 'scene-00.png')
        # Width & height rounded down to multiples of 32; length snapped to 8n+1
        self.assertEqual(graph['7']['inputs']['width'], 448)
        self.assertEqual(graph['7']['inputs']['height'], 768)
        self.assertEqual(graph['7']['inputs']['length'], 49)
        self.assertEqual(graph['9']['inputs']['steps'], 8)
        self.assertEqual(graph['12']['inputs']['noise_seed'], 77)
        self.assertEqual(graph['15']['class_type'], 'SaveImage')

    def test_ken_burns_filter_varies_across_scenes(self):
        motions = {ken_burns_filter(i, 75) for i in range(4)}
        self.assertEqual(len(motions), 4)

    def test_local_voice_discovery_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            vdir = Path(tmp)
            (vdir / 'tr_TR-commercial.onnx').write_bytes(b'onnx')
            (vdir / 'tr_TR-commercial.onnx.json').write_text('{}', encoding='utf-8')
            (vdir / 'extra_tr.onnx').write_bytes(b'onnx2')
            (vdir / 'extra_tr.onnx.json').write_text('{}', encoding='utf-8')
            (vdir / 'LICENSE_APPROVED.txt').write_text('MIT', encoding='utf-8')
            with patch.object(pipeline, 'VOICE', vdir / 'tr_TR-commercial.onnx'):
                voices = pipeline.list_local_voices()
                self.assertEqual(len(voices), 2)
                self.assertTrue(all(v['ready'] for v in voices))
                self.assertEqual(pipeline.resolve_local_voice('piper:extra_tr.onnx'), vdir / 'extra_tr.onnx')
                with self.assertRaises(ValueError):
                    pipeline.resolve_local_voice('piper:../evil.onnx')

if __name__ == '__main__':
    unittest.main()
