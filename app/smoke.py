"""Actual AI smoke test; never substitutes placeholder images or voices."""
from pathlib import Path
import uuid
from . import pipeline as p

folder = p.OUT / ('smoke-' + uuid.uuid4().hex[:10])
folder.mkdir()
p.image('A friendly orange ladybug with four black dots and a green scarf, pastel educational picture book, bright garden, no text', 42000, folder / 'test.png', 256, 448, 8)
duration = p.tts('Merhaba! Bu ses bu bilgisayarda üretildi. Küçük uğur böceği çiçekleri uzaktan gözlemliyor.', folder / 'voice.wav')
p.run(['ffmpeg', '-y', '-loop', '1', '-i', 'test.png', '-i', 'voice.wav', '-vf', 'scale=1080:1920', '-t', str(duration), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', 'final.mp4'], cwd=folder)
result = p.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', 'final.mp4'], cwd=folder)
(folder / 'verification.json').write_bytes(result.stdout)
assert (folder / 'final.mp4').stat().st_size > 10000
print('Gerçek yerel AI görsel + Türkçe ses + MP4 testi:', folder)
