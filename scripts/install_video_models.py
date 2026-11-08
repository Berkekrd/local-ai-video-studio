"""Install official low-memory LTX assets with publisher SHA256 verification."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
import time
import requests
ROOT=Path(__file__).resolve().parent.parent
ASSETS=[('Lightricks/LTX-Video','ltxv-2b-0.9.8-distilled-fp8.safetensors','checkpoints'),('Comfy-Org/mochi_preview_repackaged','split_files/text_encoders/t5xxl_fp8_e4m3fn_scaled.safetensors','text_encoders')]
def install(asset):
    repo,name,kind=asset
    meta=requests.get('https://huggingface.co/api/models/'+repo,params={'blobs':'true'},timeout=60)
    meta.raise_for_status();meta=meta.json()
    entry=next(s for s in meta['siblings'] if s['rfilename']==name)
    expected=entry['lfs']['sha256'];size=entry['lfs']['size']
    target=ROOT/'models'/'comfyui'/kind/Path(name).name
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and target.stat().st_size==size:
        with target.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()==expected:
                print('Verified existing',target.name,flush=True);return
    part=target.with_suffix('.part')
    for attempt in range(4):
        offset=part.stat().st_size if part.exists() else 0
        if offset==size:break
        url=f'https://huggingface.co/{repo}/resolve/{meta["sha"]}/{name}?download=true&ts={int(time.time())}'
        try:
            with requests.get(url,headers={'Range':f'bytes={offset}-'} if offset else {},stream=True,timeout=(30,120)) as response:
                response.raise_for_status()
                if offset and response.status_code!=206:raise RuntimeError('Server did not honor resume')
                last=offset//(256*1024**2)
                with part.open('ab' if offset else 'wb') as f:
                    for chunk in response.iter_content(1024*1024):
                        f.write(chunk);offset+=len(chunk)
                        if offset//(256*1024**2)>last:
                            last=offset//(256*1024**2);print(target.name,round(offset/size*100),'%',flush=True)
            break
        except requests.RequestException:
            if attempt==3:raise
            time.sleep(2)
    with part.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=expected:raise RuntimeError('SHA256 mismatch: '+target.name)
    part.replace(target)
    target.with_suffix('.download.json').write_text(json.dumps({'repo':repo,'revision':meta['sha'],'file':name,'size':size,'sha256':digest},indent=2))
    print('Installed',target.name,flush=True)
if __name__=='__main__':
    if shutil.disk_usage(ROOT).free<25*1024**3:raise SystemExit('At least 25 GiB free required')
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(install,ASSETS))
