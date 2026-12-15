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

PIPER_VOICES_REV = '58a8b9408e89ae616f72cdef2df05ebce43aa58d'
MULTILINGUAL_VOICES = {
    'en': {
        'local_name': 'en_US-ljspeech-medium.onnx',
        'remote_base': f'https://huggingface.co/rhasspy/piper-voices/resolve/{PIPER_VOICES_REV}/en/en_US/ljspeech/medium',
        'remote_onnx': 'en_US-ljspeech-medium.onnx',
        'remote_json': 'en_US-ljspeech-medium.onnx.json',
        'remote_card': 'MODEL_CARD',
        'sha256': '6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22',
        'license': 'Public Domain (LJ Speech dataset)',
        'espeak_prefix': 'en',
    },
    'de': {
        'local_name': 'de_DE-thorsten-medium.onnx',
        'remote_base': f'https://huggingface.co/rhasspy/piper-voices/resolve/{PIPER_VOICES_REV}/de/de_DE/thorsten/medium',
        'remote_onnx': 'de_DE-thorsten-medium.onnx',
        'remote_json': 'de_DE-thorsten-medium.onnx.json',
        'remote_card': 'MODEL_CARD',
        'sha256': 'fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f',
        'license': 'CC0 (Thorsten-Voice dataset)',
        'espeak_prefix': 'de',
    },
}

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


def _append_license_record(directory, entry_text):
    marker = directory / 'LICENSE_APPROVED.txt'
    existing = marker.read_text(encoding='utf-8') if marker.exists() else ''
    if entry_text.strip() not in existing:
        sep = '\n---\n' if existing.strip() else ''
        marker.write_text(existing.rstrip() + sep + entry_text.strip() + '\n', encoding='utf-8')


def download_voice():
    directory = ROOT / 'models/voices'
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / 'tr_TR-commercial.onnx'
    if dest.exists():
        with dest.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != VOICE_SHA256:
                raise SystemExit('Existing tr_TR-commercial.onnx does not match expected Ilkiz SHA256; aborted.')
    else:
        if shutil.disk_usage(ROOT).free < 256 * 2**20:
            raise SystemExit('Insufficient disk space for Turkish Piper voice.')
        part = dest.with_suffix('.part')
        with urllib.request.urlopen(VOICE_SOURCE + '/ilkiz.onnx', timeout=120) as response, part.open('wb') as f:
            shutil.copyfileobj(response, f, 1024 * 1024)
        with part.open('rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        if digest != VOICE_SHA256:
            raise SystemExit('Turkish voice SHA256 mismatch.')
        part.replace(dest)
    for remote, local in [('ilkiz.onnx.json', dest.name + '.json'), ('README.md', 'MODEL_CARD.md')]:
        target = directory / local
        if not target.exists():
            with urllib.request.urlopen(VOICE_SOURCE + '/' + remote, timeout=60) as response:
                target.write_bytes(response.read())
    config = json.loads(Path(str(dest) + '.json').read_text(encoding='utf-8'))
    card = (directory / 'MODEL_CARD.md').read_text(encoding='utf-8')
    if config.get('espeak', {}).get('voice') != 'tr' or 'license: mit' not in card.lower():
        raise SystemExit('Failed to verify Turkish Piper voice config/license.')
    _append_license_record(
        directory,
        f'Publisher: ilkeraktuna\nModel: piper-tts-tr-ilkiz-medium\nFile: {dest.name}\nRevision: {VOICE_REVISION}\n'
        f'Source: {VOICE_SOURCE}\nLicense: MIT, declared by publisher in MODEL_CARD.md\nSHA256: {VOICE_SHA256}\n'
        'Training dataset/base model not documented by publisher. Records published license check.',
    )
    print('Turkish Ilkiz Piper voice verified (MIT + SHA256).', flush=True)


def download_multilingual_voices(langs=('en', 'de')):
    directory = ROOT / 'models/voices'
    directory.mkdir(parents=True, exist_ok=True)
    for code in langs:
        spec = MULTILINGUAL_VOICES[code]
        dest = directory / spec['local_name']
        if dest.exists():
            with dest.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != spec['sha256']:
                    raise SystemExit(f"Existing {spec['local_name']} does not match expected SHA256; aborted.")
        else:
            if shutil.disk_usage(ROOT).free < 256 * 2**20:
                raise SystemExit(f"Insufficient disk space for {code.upper()} Piper voice.")
            part = dest.with_suffix('.part')
            with urllib.request.urlopen(spec['remote_base'] + '/' + spec['remote_onnx'], timeout=120) as response, part.open('wb') as f:
                shutil.copyfileobj(response, f, 1024 * 1024)
            with part.open('rb') as f:
                digest = hashlib.file_digest(f, 'sha256').hexdigest()
            if digest != spec['sha256']:
                raise SystemExit(f"{code.upper()} voice SHA256 mismatch.")
            part.replace(dest)
        json_target = Path(str(dest) + '.json')
        if not json_target.exists():
            with urllib.request.urlopen(spec['remote_base'] + '/' + spec['remote_json'], timeout=60) as response:
                json_target.write_bytes(response.read())
        card_target = directory / f"MODEL_CARD_{code}.md"
        if not card_target.exists():
            with urllib.request.urlopen(spec['remote_base'] + '/' + spec['remote_card'], timeout=60) as response:
                card_target.write_bytes(response.read())
        cfg = json.loads(json_target.read_text(encoding='utf-8'))
        espeak_voice = str(cfg.get('espeak', {}).get('voice', '')).lower()
        if not espeak_voice.startswith(spec['espeak_prefix']):
            raise SystemExit(f"Unexpected espeak voice '{espeak_voice}' for {spec['local_name']}.")
        _append_license_record(
            directory,
            f"Publisher: rhasspy/piper-voices\nFile: {spec['local_name']}\nRevision: {PIPER_VOICES_REV}\n"
            f"Source: {spec['remote_base']}\nLicense: {spec['license']}\nSHA256: {spec['sha256']}",
        )
        print(f"{code.upper()} Piper voice ({spec['local_name']}) verified ({spec['license']} + SHA256).", flush=True)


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
                raise SystemExit('Server did not support resume; kept .part file.')
            expected = int(response.headers.get('Content-Length', 0))
            if expected and expected > free_bytes - 5 * 2**30:
                raise SystemExit('Download exceeds available disk budget.')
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
                            print(f'{CHECKPOINT_FILE}: {pct}%', flush=True)
            if expected and total != expected:
                raise SystemExit('Incomplete download; kept .part file.')
            if total + offset < 10**9 or digest.hexdigest() != EXPECTED_SHA256:
                raise SystemExit('Unexpected checkpoint size or SHA256; aborted.')
            part.replace(dest)
            receipt.write_text(
                json.dumps({'source': URL, 'bytes': total + offset, 'sha256': digest.hexdigest()}, indent=2),
                encoding='utf-8',
            )
            print(f'{CHECKPOINT_FILE}: downloaded and SHA256 verified.', flush=True)
    else:
        if not receipt.exists():
            raise SystemExit('Existing checkpoint has no .download.json receipt; verify manually.')
        record = json.loads(receipt.read_text(encoding='utf-8'))
        with dest.open('rb') as f:
            actual = hashlib.file_digest(f, 'sha256').hexdigest()
        if actual != record['sha256'] or actual != EXPECTED_SHA256:
            raise SystemExit('Checkpoint SHA256 mismatch; aborted.')
        print('DreamShaper 8 checkpoint already installed and SHA256 verified.', flush=True)


def pull_ollama_model(model_name):
    print(f'Pulling Ollama model: {model_name}', flush=True)
    subprocess.run(['docker', 'compose', 'exec', '-T', 'ollama', 'ollama', 'pull', model_name], cwd=ROOT, check=True)


def download_whisper():
    target_root = ROOT / 'outputs' / 'assistant-models'
    target_root.mkdir(parents=True, exist_ok=True)
    if any(target_root.rglob('model.bin')):
        print('Local faster-whisper (small) model already installed.', flush=True)
        return
    print(f'Downloading offline Whisper ({WHISPER_REPO})...', flush=True)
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
    print('Local faster-whisper model ready.', flush=True)


def main():
    env = load_dotenv()
    parser = argparse.ArgumentParser(description='Download 100% free open-source models for Local AI Video Studio.')
    parser.add_argument('--images-only', action='store_true', help='Only download DreamShaper checkpoint and Piper voice(s).')
    parser.add_argument('--voices-all', action='store_true', help='Download commercially safe EN (LJ Speech, Public Domain) and DE (Thorsten, CC0) Piper voices alongside TR.')
    parser.add_argument('--vision', action='store_true', help='Also pull the configured Ollama vision model for reference video analysis.')
    parser.add_argument('--whisper', action='store_true', help='Also download offline faster-whisper small model for reference audio transcription.')
    parser.add_argument('--video', action='store_true', help='Also download open-source LTX-Video 2B distilled + T5-XXL FP8 for local AI motion video.')
    parser.add_argument('--all', action='store_true', help='Download all free open-source local models (LLM + Vision + Image + LTX-Video + EN/DE/TR Piper + Whisper).')
    parser.add_argument('--min-free-gb', type=int, default=20, help='Minimum free disk space in GiB before downloading (default: 20).')
    args = parser.parse_args()

    want_voices_all = args.voices_all or args.all
    want_vision = args.vision or args.all
    want_whisper = args.whisper or args.all
    want_video = args.video or args.all
    min_gb = max(args.min_free_gb, 35 if want_video else args.min_free_gb)

    free = shutil.disk_usage(ROOT).free
    print(f'Free space: {free / 2**30:.1f} GiB (minimum required: {min_gb} GiB).', flush=True)
    if free < min_gb * 2**30:
        raise SystemExit(f'Insufficient disk space; need at least {min_gb} GiB free (override with --min-free-gb).')

    download_checkpoint(free)
    download_voice()
    if want_voices_all:
        download_multilingual_voices(('en', 'de'))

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
        print('Downloading open-source LTX-Video 2B + T5-XXL FP8...', flush=True)
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'install_video_models.py')], cwd=ROOT, check=True)

    print('All selected 100% free open-source local models are ready.', flush=True)


if __name__ == '__main__':
    main()
