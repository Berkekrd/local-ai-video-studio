"""Independent offline FFmpeg test; synthetic patterns, no AI/TTS claim."""
import json
from pathlib import Path
import subprocess
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
folder = ROOT / 'outputs' / 'ffmpeg-smoke'
folder.mkdir(parents=True, exist_ok=True)
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
(folder / 'README.txt').write_text('Yalnızca sentetik FFmpeg testi. AI görsel veya Türkçe TTS değildir.\n', encoding='utf-8')
cmd = [ffmpeg, '-y', '-f', 'lavfi', '-i', 'testsrc2=size=432x768:rate=25', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=22050', '-t', '3', '-vf', 'scale=1080:1920', '-c:v', 'libx264', '-preset', 'fast', '-crf', '24', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', str(folder / 'test-pattern.mp4')]
result = subprocess.run(cmd, capture_output=True, timeout=180)
(folder / 'encode.log').write_bytes(result.stderr)
result.check_returncode()
check = subprocess.run([ffmpeg, '-v', 'error', '-i', str(folder / 'test-pattern.mp4'), '-f', 'null', '-'], capture_output=True, timeout=60)
check.check_returncode()
(folder / 'verification.json').write_text(json.dumps({'type': 'synthetic ffmpeg test, NOT AI/TTS', 'resolution': [1080, 1920], 'seconds': 3, 'full_decode_exit': check.returncode, 'bytes': (folder / 'test-pattern.mp4').stat().st_size}, indent=2), encoding='utf-8')
print(folder)
