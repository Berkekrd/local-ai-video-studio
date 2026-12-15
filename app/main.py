from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import json
from pathlib import Path
import shutil
import threading
import uuid
import time
import re
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from . import pipeline as p
from . import assist

pool = ThreadPoolExecutor(max_workers=1)
assistant_pool = ThreadPoolExecutor(max_workers=1)
lock = threading.RLock()
p.OUT.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app):
    for f in p.OUT.glob('assistant/*/task.json'):
        task = json.loads(f.read_text(encoding='utf-8'))
        if task.get('status') in ('queued', 'running', 'uploading'):
            task.update(status='error', message='Servis yeniden başladı. Düğmeye basarak işlemi yeniden başlatın.')
            p.save(f, task)
    for f in p.OUT.glob('*/job.json'):
        job = json.loads(f.read_text(encoding='utf-8'))
        if job['status'] in ('queued', 'drafting', 'rendering'):
            job.update(status='error', message='Servis yeniden başladı. Yeni iş oluşturun; mevcut dosyalar korundu.')
            p.save(f, job)
    yield

app = FastAPI(lifespan=lifespan)
STATIC_DIR = Path(__file__).with_name('static')
if STATIC_DIR.is_dir():
    app.mount('/static', StaticFiles(directory=STATIC_DIR), name='static')

def _check_voice(value: str) -> str:
    return p.validate_voice_id(value)

class Spec(BaseModel):
    series: str = Field(default='custom', max_length=64)
    topic: str = Field(min_length=3, max_length=500)
    age: Literal['4-6', '7-10', '13+', '18+'] = '13+'
    seconds: int = Field(default=30, ge=10, le=90)
    title: str = Field(default='', max_length=160)
    style: str = Field(default='cinematic illustration, detailed lighting', max_length=1000)
    engine: Literal['local', 'local_video', 'huggingface'] = 'local'
    cloud_consent: bool = False
    reference_id: str = Field(default='', max_length=32)
    voice_id: str = Field(default='piper', max_length=80)
    voice_rate: int = Field(default=0, ge=-25, le=25)
    voice_consent: bool = False
    seed: int = Field(default=42, ge=1, le=2147483647)
    suggested_plan: dict | None = None

    @field_validator('voice_id')
    @classmethod
    def check_voice(cls, value: str) -> str:
        return _check_voice(value)

class ReferenceRequest(BaseModel):
    url: str = Field(max_length=2000)

class SuggestRequest(BaseModel):
    topic: str = Field(default='', max_length=500)
    age: Literal['4-6', '7-10', '13+', '18+'] = '13+'
    seconds: int = Field(default=30, ge=10, le=90)
    reference_id: str = Field(default='', max_length=32)

class VoiceRequest(BaseModel):
    text: str = Field(default='Merhaba! Bu videoda kendi hikâyeni birlikte hayata geçiriyoruz.', min_length=1, max_length=350)
    voice_id: str = Field(default='piper', max_length=80)
    voice_rate: int = Field(default=0, ge=-25, le=25)
    voice_consent: bool = False

    @field_validator('voice_id')
    @classmethod
    def check_voice(cls, value: str) -> str:
        return _check_voice(value)

def assistant_folder(id):
    if not re.fullmatch('[a-f0-9]{32}', id):
        raise HTTPException(404, 'Kayıt bulunamadı')
    f = p.OUT / 'assistant' / id
    if not (f / 'task.json').is_file():
        raise HTTPException(404, 'Kayıt bulunamadı')
    return f

def assistant_read(f):
    with lock:
        return json.loads((f / 'task.json').read_text(encoding='utf-8'))

def reference_snapshot(id):
    if not id:
        return None
    value = assistant_read(assistant_folder(id))
    if value['kind'] != 'reference' or value['status'] != 'done':
        raise HTTPException(422, 'Önce referans incelemesinin tamamlanmasını bekleyin.')
    result = value['result']
    snapshot = {
        'brief': result['brief'][:2500],
        'duration': result['duration'],
        'limitation': result['limitation'],
    }
    if isinstance(result.get('profile'), dict):
        snapshot['profile'] = result['profile']
    if isinstance(result.get('transcript'), str) and result['transcript']:
        snapshot['transcript'] = result['transcript'][:3000]
    return snapshot

def new_assistant(kind):
    with lock:
        root = p.OUT / 'assistant'
        root.mkdir(exist_ok=True)
        if sum(assistant_read(f.parent)['status'] in ('queued', 'running', 'uploading') for f in root.glob('*/task.json')) >= 4:
            raise HTTPException(429, 'Yardımcı işlem kuyruğu dolu; önce mevcut işlemi bekleyin.')
        f = root / uuid.uuid4().hex
        f.mkdir()
        p.save(f / 'task.json', {'id': f.name, 'kind': kind, 'status': 'queued', 'message': 'Sırada'})
        return f

def assistant_work(f, payload):
    def update_task(**values):
        with lock:
            state = assistant_read(f)
            state.update(values)
            p.save(f / 'task.json', state)
    try:
        update_task(status='running', message='İşleniyor')
        kind = assistant_read(f)['kind']
        if kind == 'reference':
            result = assist.analyze(f, payload.get('url', ''), lambda msg: update_task(message=msg))
        elif kind == 'suggestions':
            result = assist.suggestions(payload)
        else:
            p.tts(payload['text'], f / 'preview.wav', payload)
            result = {'audio_url': '/api/assistant/' + f.name + '/preview.wav'}
        update_task(status='done', message='Hazır', result=result)
    except Exception as exc:
        update_task(status='error', message=str(exc))

@app.post('/api/references', status_code=202)
def reference_create(body: ReferenceRequest):
    try:
        url = assist.reel_url(body.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    f = new_assistant('reference')
    assistant_pool.submit(assistant_work, f, {'url': url})
    return assistant_read(f)

@app.post('/api/references/upload', status_code=202)
async def reference_upload(request: Request):
    f = new_assistant('reference')
    try:
        size = 0
        with (f / 'source.mp4').open('wb') as output:
            async for chunk in request.stream():
                size += len(chunk)
                if size > assist.MAX_BYTES:
                    raise HTTPException(413, 'En fazla 60 MB yükleyebilirsiniz.')
                output.write(chunk)
        if size == 0:
            raise HTTPException(422, 'Boş dosya')
    except BaseException:
        (f / 'source.mp4').unlink(missing_ok=True)
        with lock:
            p.save(f / 'task.json', {'id': f.name, 'kind': 'reference', 'status': 'error', 'message': 'Yükleme tamamlanamadı.'})
        raise
    assistant_pool.submit(assistant_work, f, {})
    return assistant_read(f)

@app.post('/api/suggestions', status_code=202)
def suggest_create(body: SuggestRequest):
    payload = body.model_dump()
    payload['reference'] = reference_snapshot(body.reference_id)
    f = new_assistant('suggestions')
    assistant_pool.submit(assistant_work, f, payload)
    return assistant_read(f)

@app.post('/api/voice-preview', status_code=202)
def voice_preview(body: VoiceRequest):
    if not p.is_local_voice_id(body.voice_id) and not body.voice_consent:
        raise HTTPException(422, 'Çevrimiçi ses için metin gönderimi onayı gerekli.')
    f = new_assistant('voice')
    assistant_pool.submit(assistant_work, f, body.model_dump())
    return assistant_read(f)

@app.get('/api/voices')
def list_voices():
    return {
        'local': p.list_local_voices(),
        'online': list(p.ONLINE_VOICES),
    }

@app.get('/api/assistant/{id}')
def assistant_status(id: str):
    return assistant_read(assistant_folder(id))

@app.get('/api/assistant/{id}/{name}')
def assistant_file(id: str, name: str):
    f = assistant_folder(id)
    if name not in ('preview.wav', 'frame-0.jpg', 'frame-1.jpg', 'frame-2.jpg', 'frame-3.jpg') or not (f / name).is_file():
        raise HTTPException(404)
    return FileResponse(f / name)

class Series(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default='', max_length=1500)
    style: str = Field(min_length=1, max_length=1000)

def series_list():
    path = p.OUT / 'series.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []

@app.get('/api/series')
def list_series():
    with lock:
        return series_list()

@app.post('/api/series', status_code=201)
def add_series(body: Series):
    with lock:
        items = series_list()
        item = {'id': uuid.uuid4().hex, **body.model_dump()}
        items.append(item)
        p.save(p.OUT / 'series.json', items)
        return item

@app.put('/api/series/{id}')
def edit_series(id: str, body: Series):
    with lock:
        items = series_list()
        for i, item in enumerate(items):
            if item['id'] == id:
                items[i] = {'id': id, **body.model_dump()}
                p.save(p.OUT / 'series.json', items)
                return items[i]
        raise HTTPException(404, 'Seri bulunamadı')

@app.delete('/api/series/{id}')
def delete_series(id: str):
    with lock:
        items = series_list()
        remaining = [item for item in items if item['id'] != id]
        if len(remaining) == len(items):
            raise HTTPException(404, 'Seri bulunamadı')
        p.save(p.OUT / 'series.json', remaining)
        return {'deleted': id}

class Approval(BaseModel):
    plan: dict
    reviewed: bool
    voice_id: str | None = Field(default=None, max_length=80)
    voice_rate: int = Field(default=0, ge=-25, le=25)
    voice_consent: bool = False
    engine: Literal['local', 'local_video'] | None = None

    @field_validator('voice_id')
    @classmethod
    def check_voice(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _check_voice(value)

def folder(id):
    if not re.fullmatch('[a-f0-9]{32}', id):
        raise HTTPException(404)
    f = p.OUT / id
    if not (f / 'job.json').exists():
        raise HTTPException(404)
    return f

def read(f):
    with lock:
        return json.loads((f / 'job.json').read_text(encoding='utf-8'))

def update(f, **changes):
    with lock:
        job = read(f)
        job.update(changes)
        job['updated_at'] = time.time()
        if 'message' in changes:
            event = {'time': time.time(), 'message': changes['message']}
            with (f / 'production.log').open('a', encoding='utf-8') as log:
                log.write(json.dumps(event, ensure_ascii=False) + '\n')
            job.setdefault('events', []).append(event)
            job['events'] = job['events'][-200:]
        p.save(f / 'job.json', job)

def work(f, render=False):
    try:
        job = read(f)
        if render:
            update(f, status='rendering', message='Üretim başladı')
            p.produce(f, job['spec'], job['plan'], lambda msg: update(f, message=msg))
            update(f, status='done', message='MP4 doğrulandı ve kaydedildi')
        else:
            if job['spec'].get('engine') == 'huggingface':
                update(f, status='rendering', message='Bulut video isteği gönderiliyor')
                p.cloud_video(f, job['spec'])
                update(f, status='done', message='AI video kaydedildi')
                return
            update(f, status='drafting', message='CPU üzerinde yerel senaryo hazırlanıyor')
            plan = p.draft(job['spec'], f)
            p.save(f / 'scenes.json', plan)
            update(f, status='review', plan=plan, message='Senaryoyu ve görsel istemlerini inceleyin')
    except Exception as exc:
        update(f, status='error', message=str(exc))

@app.get('/')
def index():
    return FileResponse(Path(__file__).with_name('index.html'))

def _ollama_model_matches(installed_names, target):
    if not target:
        return False
    for name in installed_names:
        if name == target or name == target + ':latest' or name.split(':')[0] == target and ':' not in target:
            return True
    return False

@app.get('/api/health')
def health():
    local_voices = p.list_local_voices()
    voice_ready = p.VOICE.is_file() and Path(str(p.VOICE) + '.json').is_file() and (p.VOICE.parent / 'LICENSE_APPROVED.txt').is_file()
    cloud_enabled = p.os.getenv('ENABLE_CLOUD_ENGINE', '0') == '1' and bool(p.os.getenv('HF_TOKEN'))
    result = {
        'cloud_ready': bool(p.os.getenv('HF_TOKEN')),
        'cloud_enabled': cloud_enabled,
        'model': p.MODEL,
        'vision_model': assist.VISION_MODEL,
        'checkpoint': p.CHECKPOINT,
        'ltx_checkpoint': p.LTX_CHECKPOINT,
        'ltx_text_encoder': p.LTX_TEXT_ENCODER,
        'voice_installed': p.VOICE.is_file(),
        'voice_ready': voice_ready or any(v['ready'] for v in local_voices),
        'local_voices': local_voices,
        'whisper_ready': assist.is_whisper_ready(),
        'llm_ready': False,
        'vision_ready': False,
        'checkpoint_ready': False,
        'ltx_ready': False,
    }
    try:
        tags = p.call(p.OLLAMA + '/api/tags', timeout=3)
        result['ollama'] = tags
        names = [m.get('name', '') for m in tags.get('models', []) if isinstance(m, dict)]
        result['llm_ready'] = _ollama_model_matches(names, p.MODEL)
        result['vision_ready'] = _ollama_model_matches(names, assist.VISION_MODEL)
    except Exception as exc:
        result['ollama'] = {'error': str(exc)}
    try:
        stats = p.call(p.COMFY + '/system_stats', timeout=3)
        result['comfyui'] = stats
        try:
            ckpt_info = p.call(p.COMFY + '/object_info/CheckpointLoaderSimple', timeout=3)
            ckpts = ckpt_info.get('CheckpointLoaderSimple', {}).get('input', {}).get('required', {}).get('ckpt_name', [[]])[0]
            result['checkpoint_ready'] = p.CHECKPOINT in ckpts
            has_ltx_ckpt = p.LTX_CHECKPOINT in ckpts
            clip_info = p.call(p.COMFY + '/object_info/CLIPLoader', timeout=3)
            clips = clip_info.get('CLIPLoader', {}).get('input', {}).get('required', {}).get('clip_name', [[]])[0]
            has_ltx_clip = p.LTX_TEXT_ENCODER in clips
            result['ltx_ready'] = bool(has_ltx_ckpt and has_ltx_clip)
        except Exception:
            pass
    except Exception as exc:
        result['comfyui'] = {'error': str(exc)}
    return result

@app.get('/api/jobs')
def jobs():
    return [read(f.parent) for f in sorted(p.OUT.glob('*/job.json'), key=lambda f: f.stat().st_mtime, reverse=True)][:100]

@app.post('/api/jobs', status_code=202)
def create(spec: Spec):
    if spec.series == 'suspense' and spec.age not in ('13+', '18+'):
        raise HTTPException(422, 'Gerilim serisi yalnızca 13+ veya 18+ için kullanılabilir.')
    with lock:
        snapshot = spec.model_dump()
        if not p.is_local_voice_id(spec.voice_id) and not spec.voice_consent:
            raise HTTPException(422, 'Çevrimiçi ses için metin gönderimi onayı gerekli.')
        if spec.reference_id:
            snapshot['reference'] = reference_snapshot(spec.reference_id)
        if spec.series not in ('custom', 'children', 'suspense'):
            selected = next((s for s in series_list() if s['id'] == spec.series), None)
            if selected is None:
                raise HTTPException(422, 'Seri bulunamadı')
            snapshot['series_config'] = selected
        if spec.engine == 'huggingface' and (not spec.cloud_consent or not p.os.getenv('HF_TOKEN')):
            raise HTTPException(422, 'Bulut gönderimi onayı ve sunucuda HF_TOKEN gerekli.')
        if sum(j['status'] in ('queued', 'drafting', 'rendering') for j in jobs()) >= 10:
            raise HTTPException(429, 'Kuyruk dolu')
        id = uuid.uuid4().hex
        f = p.OUT / id
        f.mkdir()
        p.save(f / 'job.json', {'id': id, 'spec': snapshot, 'status': 'queued', 'message': 'Sırada', 'created_at': time.time()})
        pool.submit(work, f)
    return read(f)

@app.get('/api/jobs/{id}')
def get(id: str):
    return read(folder(id))

@app.delete('/api/jobs/{id}')
def delete_job(id: str):
    f = folder(id)
    with lock:
        job = read(f)
        if job['status'] in ('queued', 'drafting', 'rendering'):
            raise HTTPException(409, 'Aktif çalışan iş silinemez.')
        shutil.rmtree(f)
    return {'deleted': id}

@app.post('/api/jobs/{id}/approve', status_code=202)
def approve(id: str, body: Approval):
    f = folder(id)
    if not body.reviewed:
        raise HTTPException(422, 'İçerik incelemesi gerekli')
    try:
        p.validate_plan(body.plan)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    with lock:
        if read(f)['status'] != 'review':
            raise HTTPException(409, 'İş inceleme durumunda değil')
        if read(f)['spec']['series'] in p.CHARACTERS and body.plan['character_guide'] != p.CHARACTERS[read(f)['spec']['series']]:
            raise HTTPException(422, 'Seri boyunca sabit karakter rehberini koruyun; sahne istemlerini düzenleyebilirsiniz.')
        if read(f)['spec']['series'] == 'children' and (body.plan.get('learning_fact') not in p.FACTS or body.plan['learning_fact'] not in body.plan['scenes'][-1]['narration']):
            raise HTTPException(422, 'Çocuk bölümünün son anlatımında learning_fact alanındaki onaylı doğa bilgisi bulunmalı.')
        if read(f)['spec']['series'] == 'children':
            try:
                p.check_children_behavior(body.plan)
            except ValueError as exc:
                raise HTTPException(422, str(exc))
        spec = read(f)['spec']
        if body.voice_id is not None:
            if not p.is_local_voice_id(body.voice_id) and not body.voice_consent:
                raise HTTPException(422, 'Çevrimiçi ses için metin gönderimi onayı gerekli.')
            spec = {**spec, 'voice_id': body.voice_id, 'voice_rate': body.voice_rate, 'voice_consent': body.voice_consent}
        if body.engine is not None:
            spec = {**spec, 'engine': body.engine}
        update(f, status='queued', spec=spec, plan=body.plan, message='Görsel üretim kuyruğunda', review_confirmed=True)
        pool.submit(work, f, True)
    return read(f)

@app.get('/api/jobs/{id}/files/{name}')
def download(id: str, name: str):
    f = folder(id)
    allowed = {'final.mp4', 'script.md', 'scenes.json', 'prompts.md', 'captions.srt', 'voice.wav', 'settings.json', 'verification.json', 'production.log'}
    if (name not in allowed and not re.fullmatch(r'(?:scene|clip)-0[0-7]\.(?:png|mp4)', name)) or not (f / name).is_file():
        raise HTTPException(404)
    return FileResponse(f / name)

@app.get('/api/jobs/{id}/previews')
def previews(id: str):
    return [f.name for f in sorted(folder(id).glob('scene-*.png')) if re.fullmatch(r'scene-0[0-7]\.png', f.name)]

@app.post('/api/jobs/{id}/retry', status_code=202)
def retry(id: str):
    f = folder(id)
    with lock:
        job = read(f)
        if job['status'] != 'error' or job['spec'].get('engine', 'local') not in ('local', 'local_video'):
            raise HTTPException(409, 'Yalnızca hatalı yerel işler yeniden denenebilir.')
        if any(j['status'] in ('queued', 'drafting', 'rendering') for j in jobs()):
            raise HTTPException(409, 'Devam eden üretim tamamlandıktan sonra yeniden deneyin.')
        render = bool(job.get('review_confirmed') and job.get('plan'))
        update(f, status='queued', message='Kayıtlı ayarlarla yeniden deneniyor')
        pool.submit(work, f, render)
    return read(f)
