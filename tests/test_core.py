import unittest
import json
from unittest.mock import patch
from unittest.mock import Mock
from pathlib import Path
import tempfile
from app import pipeline
from app.pipeline import captions, stamp, validate_plan, workflow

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

    def test_custom_draft_keeps_title_and_uses_series_context(self):
        generated = {'title':'Model title', 'hook':'Kutlama başladı.', 'final_question':'İyi ki doğdun.', 'scenes':[{'narration':'Mumlar parladı.', 'image_prompt':'birthday cake'}]}
        replies = [{'message':{'content':json.dumps(generated)}}, {'message':{'content':json.dumps({'safe':True,'reason':'Uygun.'})}}]
        spec = {'series':'custom', 'topic':'Doğum günü', 'title':'Benim başlığım', 'style':'watercolor', 'seconds':15, 'age':'13+'}
        with patch.object(pipeline, 'call', side_effect=replies) as call:
            plan = pipeline.draft(spec)
        self.assertEqual(plan['title'], 'Benim başlığım')
        self.assertEqual(plan['character_guide'], 'watercolor')
        self.assertNotIn('learning_fact', plan)
        self.assertIn('strictly following the user request', call.call_args_list[0].args[1]['messages'][0]['content'])

    def test_captions_cover_actual_audio_without_gaps(self):
        entries, following = captions('Bir iki üç dört beş altı yedi sekiz dokuz', 1.25, 4.5, 5)
        self.assertEqual(following, 7)
        self.assertIn('00:00:01,250 --> 00:00:04,750', entries[0])
        self.assertIn('00:00:04,750 --> 00:00:05,750', entries[1])

    def test_invalid_model_output_rejected(self):
        for plan in (None, {}, {'scenes': []}):
            with self.assertRaises(ValueError):
                validate_plan(plan)

    def test_workflow_fits_low_vram_and_uses_one_image(self):
        graph = workflow('garden', 42)
        self.assertEqual(graph['4']['inputs'], {'width': 432, 'height': 768, 'batch_size': 1})
        self.assertEqual(graph['5']['inputs']['seed'], 42)
        self.assertEqual(stamp(3599.9996), '01:00:00,000')

if __name__ == '__main__':
    unittest.main()
