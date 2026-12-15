"""Explicit one-time download for 100% free open-source local models. No generation endpoint downloads models."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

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
WHISPER_REPO = 'Systran/faster-whisper-small'


def load_dotenv():
    """Read key=value settings from .env if present so downloaded models always match runtime config."""
    env = dict(os.environ)
    env_file = ROOT / '.env'
    if env_file.is_file():
        for raw_line in env_file.read_text(encoding='utf-8').splitlines():
            line = raw_line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return env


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
        'Training dataset/base model not documented by publisher. This records the published model license, not an independent audit of training data.\n',
        encoding='utf-8',
    )
    print('Türkçe Ilkiz Piper sesi: yayıncı MIT lisansı, SHA256 ve Türkçe config doğrulandı.', flush=True)


def download_checkpoint(free_bytes):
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
            if expected and expected > free_bytes - 5 * 2**30:
                raise SystemExit('İndirme boyutu disk bütçesini aşıyor.')
            digest = hashlib.sha256()
            if offset:
                with part.open('rb') as existing:
                    while chunk := existing.read(4 * 1024 * 1024):
                        digest.update(chunk)
            total = 0
            last_pct = -1
            full_size = expected + offset if expected else 0
            with part.open('ab' if offset else 'wb') as f:
                while chunk := response.read(4 * 1024 * 1024):
                    f.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
                    if full_size:
                        pct = int((total + offset) * 100 / full_size)
                        if pct >= last_pct + 10:
                            last_pct = pct
                            print(f'{CHECKPOINT_FILE}: %{pct}', flush=True)
            if expected and total != expected:
                raise SystemExit('Eksik indirme; .part dosyası korundu.')
            if total + offset < 10**9 or digest.hexdigest() != EXPECTED_SHA256:
                raise SystemExit('Beklenmeyen model boyutu; indirme kullanılmayacak.')
            part.replace(dest)
            receipt.write_text(
                json.dumps({'source': URL, 'bytes': total + offset, 'sha256': digest.hexdigest()}, indent=2),
                encoding='utf-8',
            )
            print(f'{CHECKPOINT_FILE}: indirildi ve SHA256 doğrulandı.', flush=True)
    else:
        if not receipt.exists():
            raise SystemExit('Mevcut modelin indirme kaydı yok; dosyayı elle doğrulayın.')
        record = json.loads(receipt.read_text(encoding='utf-8'))
        with dest.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        if actual != record['sha256'] or actual != EXPECTED_SHA256:
            raise SystemExit('Model sağlama toplamı değişmiş; işlem durduruldu.')
        print('Görsel modeli önceden indirilmiş ve SHA256 doğrulandı.', flush=True)


def pull_ollama_model(model_name):
    print(f'Ollama modeli çekiliyor: {model_name}', flush=True)
    subprocess.run(['docker', 'compose', 'exec', '-T', 'ollama', 'ollama', 'pull', model_name], cwd=ROOT, check=True)


def download_whisper():
    target_root = ROOT / 'outputs' / 'assistant-models'
    target_root.mkdir(parents=True, exist_ok=True)
    if any(target_root.rglob('model.bin')):
        print('Yerel faster-whisper (small) modeli zaten mevcut.', flush=True)
        return
    print(f'Açık kaynaklı çevrimdışı Whisper ({WHISPER_REPO}) indiriliyor...', flush=True)
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=WHISPER_REPO, cache_dir=str(target_root))
    except ImportError:
        subprocess.run(
            [
                'docker', 'compose', 'exec', '-T', 'studio', 'python', '-c',
                f"from huggingface_hub import snapshot_download; snapshot_download('{WHISPER_REPO}', cache_dir='/app/outputs/assistant-models')",
            ],
            cwd=ROOT,
            check=True,
        )
    print('Yerel faster-whisper modeli hazır.', flush=True)


def main():
    env = load_dotenv()
    parser = argparse.ArgumentParser(description='Download 100% free open-source models for Local AI Video Studio.')
    parser.add_argument('--images-only', action='store_true', help='Only download DreamShaper checkpoint and Piper voice.')
    parser.add_argument('--vision', action='store_true', help='Also pull the configured Ollama vision model for reference video analysis.')
    parser.add_argument('--whisper', action='store_true', help='Also download offline faster-whisper small model for reference audio transcription.')
    parser.add_argument('--video', action='store_true', help='Also download open-source LTX-Video 2B distilled + T5-XXL FP8 for local AI motion video.')
    parser.add_argument('--all', action='store_true', help='Download all free open-source local models (LLM + Vision + Image + LTX-Video + Piper + Whisper).')
    parser.add_argument('--min-free-gb', type=int, default=20, help='Minimum free disk space in GiB before downloading (default: 20).')
    args = parser.parse_args()

    want_vision = args.vision or args.all
    want_whisper = args.whisper or args.all
    want_video = args.video or args.all
    min_gb = max(args.min_free_gb, 35 if want_video else args.min_free_gb)

    free = shutil.disk_usage(ROOT).free
    print(f'Boş alan: {free / 2**30:.1f} GiB (gerekli en az {min_gb} GiB).', flush=True)
    if free < min_gb * 2**30:
        raise SystemExit(f'Yetersiz disk; en az {min_gb} GiB boş alan gerekli (--min-free-gb ile değiştirilebilir).')

    download_checkpoint(free)
    download_voice()

    if not args.images_only:
        llm_model = env.get('OLLAMA_MODEL', 'qwen3:4b')
        pull_ollama_model(llm_model)
        if want_vision:
            vision_model = env.get('VISION_MODEL', 'qwen2.5vl:3b')
            if vision_model and vision_model != llm_model:
                pull_ollama_model(vision_model)
        summary_model = env.get('SUMMARY_MODEL', '')
        if summary_model and summary_model not in (llm_model, env.get('VISION_MODEL', '')):
            pull_ollama_model(summary_model)

    if want_whisper:
        download_whisper()

    if want_video:
        print('Açık kaynaklı LTX-Video 2B + T5-XXL FP8 indiriliyor...', flush=True)
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'install_video_models.py')], cwd=ROOT, check=True)

    print('Tamamen ücretsiz açık kaynaklı yerel model kurulumu tamamlandı.', flush=True)


if __name__ == '__main__':
    main()
