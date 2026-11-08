"""Explicit one-time download. No generation endpoint downloads models."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent
REVISION = '228d79cb20811466f5c5710aa91f05dabd0b8a14'
CHECKPOINT_FILE = 'DreamShaper_8_pruned.safetensors'
URL = f'https://huggingface.co/Lykon/DreamShaper/resolve/{REVISION}/{CHECKPOINT_FILE}'
EXPECTED_SHA256 = '879db523c30d3b9017143d56705015e15a2cb5628762c11d086fed9538abd7fd'
VOICE_REVISION = 'ecf42bcc271974d000542f5868d81bbcf4e4ec0f'
VOICE_SOURCE = f'https://huggingface.co/ilkeraktuna/piper-tts-tr-ilkiz-medium/resolve/{VOICE_REVISION}'
VOICE_SHA256 = 'c8dbe6ea87210f2a4132efd53aaf6d548f187c756ca656dd7a20e8b251dd14c7'

def download_voice():
    directory = ROOT / 'models/voices'
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / 'tr_TR-commercial.onnx'
    if dest.exists():
        with dest.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != VOICE_SHA256:
                raise SystemExit('Mevcut ses dosyası seçilen Ilkiz modeliyle eşleşmiyor; üzerine yazılmadı.')
    else:
        if shutil.disk_usage(ROOT).free < 256 * 2**20:
            raise SystemExit('Türkçe ses indirmesi için disk alanı yetersiz.')
        part = dest.with_suffix('.part')
        with urllib.request.urlopen(VOICE_SOURCE + '/ilkiz.onnx', timeout=120) as response, part.open('wb') as f:
            shutil.copyfileobj(response, f, 1024 * 1024)
        with part.open('rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        if digest != VOICE_SHA256:
            raise SystemExit('Ses modeli yayıncı SHA256 değeriyle eşleşmiyor.')
        part.replace(dest)
    for remote, local in [('ilkiz.onnx.json', dest.name + '.json'), ('README.md', 'MODEL_CARD.md')]:
        target = directory / local
        if not target.exists():
            with urllib.request.urlopen(VOICE_SOURCE + '/' + remote, timeout=60) as response:
                target.write_bytes(response.read())
    config = json.loads(Path(str(dest) + '.json').read_text(encoding='utf-8'))
    card = (directory / 'MODEL_CARD.md').read_text(encoding='utf-8')
    if config.get('espeak', {}).get('voice') != 'tr' or 'license: mit' not in card.lower():
        raise SystemExit('Türkçe ses yapılandırması/lisansı doğrulanamadı.')
    (directory / 'LICENSE_APPROVED.txt').write_text(
        f'Publisher: ilkeraktuna\nModel: piper-tts-tr-ilkiz-medium\nRevision: {VOICE_REVISION}\n'
        f'Source: {VOICE_SOURCE}\nLicense: MIT, declared by publisher in MODEL_CARD.md\nSHA256: {VOICE_SHA256}\n'
        'Training dataset/base model not documented by publisher. This records the published model license, not an independent audit of training data.\n', encoding='utf-8')
    print('Türkçe Ilkiz Piper sesi: yayıncı MIT lisansı, SHA256 ve Türkçe config doğrulandı.', flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--images-only', action='store_true')
    args = parser.parse_args()
    free = shutil.disk_usage(ROOT).free
    print(f'Boş alan: {free / 2**30:.1f} GiB. Aktif modeller ~5 GB; eski test önbellekleriyle ~10 GB. Konteynerler dahil en az 50 GiB boş alan gerekir.', flush=True)
    if free < 50 * 2**30:
        raise SystemExit('Yetersiz disk; indirme yapılmadı.')
    dest = ROOT / 'models/comfyui/checkpoints' / CHECKPOINT_FILE
    dest.parent.mkdir(parents=True, exist_ok=True)
    receipt = dest.with_suffix('.download.json')
    if not dest.exists():
        part = dest.with_suffix('.part')
        offset = part.stat().st_size if part.exists() else 0
        request = urllib.request.Request(URL, headers={'Range': f'bytes={offset}-'} if offset else {})
        with urllib.request.urlopen(request, timeout=120) as response:
            if offset and response.status != 206:
                raise SystemExit('Sunucu kısmi indirmeyi desteklemedi; mevcut .part korundu.')
            expected = int(response.headers.get('Content-Length', 0))
            if expected and expected > free - 10 * 2**30:
                raise SystemExit('İndirme boyutu disk bütçesini aşıyor.')
            digest = hashlib.sha256()
            if offset:
                with part.open('rb') as existing:
                    while chunk := existing.read(4 * 1024 * 1024):
                        digest.update(chunk)
            total = 0
            with part.open('ab' if offset else 'wb') as f:
                while chunk := response.read(4 * 1024 * 1024):
                    f.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
            if expected and total != expected:
                raise SystemExit('Eksik indirme; .part dosyası korundu.')
            if total + offset < 10**9 or digest.hexdigest() != EXPECTED_SHA256:
                raise SystemExit('Beklenmeyen model boyutu; indirme kullanılmayacak.')
            part.replace(dest)
            receipt.write_text(json.dumps({'source': URL, 'bytes': total + offset, 'sha256': digest.hexdigest()}, indent=2), encoding='utf-8')
    else:
        if not receipt.exists():
            raise SystemExit('Mevcut modelin indirme kaydı yok; dosyayı elle doğrulayın.')
        record = json.loads(receipt.read_text())
        with dest.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        if actual != record['sha256'] or actual != EXPECTED_SHA256:
            raise SystemExit('Model sağlama toplamı değişmiş; işlem durduruldu.')
        print('Görsel modeli önceden indirilmiş ve SHA256 doğrulandı.')
    download_voice()
    if not args.images_only:
        subprocess.run(['docker', 'compose', 'exec', '-T', 'ollama', 'ollama', 'pull', 'qwen3:4b'], cwd=ROOT, check=True)
    print('Yerel model kurulumu tamamlandı.')

if __name__ == '__main__':
    main()
