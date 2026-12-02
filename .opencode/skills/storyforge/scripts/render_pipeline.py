#!/usr/bin/env python3
import argparse, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def sh(cmd, cwd=None, env=None, check=True):
    print('+', ' '.join(cmd))
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if check and r.returncode != 0:
        raise SystemExit(r.returncode)
    return r.returncode

def load_cfg(path):
    return json.load(open(path, encoding='utf-8'))

def ensure_dirs(cfg):
    for k in ['assets_dir','cache_dir','out_dir']:
        os.makedirs(os.path.join(BASE, cfg['paths'].get(k,k)), exist_ok=True)

def build_timeline():
    sh([sys.executable, 'scripts/time_fit.py', 'script.json', 'voices', 'timeline.json'], cwd=BASE)

def align_shots():
    sh([sys.executable, 'scripts/align_shots_to_timeline.py', 'shots.json', 'timeline.json'], cwd=BASE)

def lint():
    sh([sys.executable, 'scripts/lint_shots.py', 'shots.json', '--timeline', 'timeline.json', '--voices-dir', 'voices', '--script', 'script.txt'], cwd=BASE)

def build_bed():
    sh([sys.executable, 'scripts/audio_score.py', 'cues.json', 'out/bed.wav'], cwd=BASE)

def build_voice_track():
    code = r'''import json,os,numpy as np,soundfile as sf
tl=json.load(open('timeline.json',encoding='utf-8'))
sr=48000; total=tl['total_s']+1.0
buf=np.zeros(int(total*sr)+1,dtype=np.float32)
for L in tl['lines']:
    if L.get('speaker')=='__CARD__' or not L.get('wav_path'): continue
    p=L['wav_path']
    if not os.path.isabs(p): p=os.path.abspath(p)
    if not os.path.exists(p):
        p=os.path.abspath(os.path.join('voices',os.path.basename(p)))
    audio,asr=sf.read(p,dtype='float32')
    if audio.ndim>1: audio=audio.mean(axis=1)
    if asr!=sr:
        x_old=np.linspace(0,len(audio)/asr,len(audio),endpoint=False)
        x_new=np.linspace(0,len(audio)/asr,int(len(audio)*sr/asr),endpoint=False)
        audio=np.interp(x_new,x_old,audio).astype(np.float32)
    start=int(L['start_s']*sr); end=start+len(audio)
    if end>len(buf): buf=np.pad(buf,(0,end-len(buf)))
    buf[start:end]+=audio
peak=np.max(np.abs(buf)) if len(buf) else 1.0
if peak>0.99: buf=buf/(peak/0.99)
os.makedirs('out',exist_ok=True)
sf.write('out/voice.wav',buf,sr)
print('ok')'''
    sh([sys.executable,'-c',code], cwd=BASE)

def render_local_shots(parallel=1):
    shots=json.load(open(os.path.join(BASE,'shots.json'),encoding='utf-8'))['shots']
    idxs=list(range(len(shots)))
    env=os.environ.copy()
    env['STORYFORGE_PROFILE']=os.path.join(BASE,'style_profile.json')
    if parallel<=1:
        for i in idxs:
            sh([sys.executable,'driver.py','shot',str(i)], cwd=BASE, env=env)
    else:
        # render in small batches via subprocesses
        def one(i):
            r=subprocess.run([sys.executable,'driver.py','shot',str(i)], cwd=BASE, env=env)
            if r.returncode!=0:
                raise RuntimeError(f'shot {i} failed')
            return i
        with ThreadPoolExecutor(max_workers=parallel) as ex:
            futs=[ex.submit(one,i) for i in idxs]
            for f in as_completed(futs):
                print('done',f.result())
    sh([sys.executable,'driver.py','concat'], cwd=BASE, env=env)

def mix_master():
    mix=os.path.join(BASE,'scripts','mix_master.sh')
    sh(['bash', mix, 'out/video.mp4','out/voice.wav','out/bed.wav','out/final.mp4'], cwd=BASE)

def qc():
    sh([sys.executable,'scripts/qc_video.py','out/final.mp4','--json','out/qc.json'], cwd=BASE, check=False)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--config', default='pipeline.config.json')
    ap.add_argument('--parallel', type=int, default=None)
    args=ap.parse_args()
    cfg=load_cfg(os.path.join(BASE,args.config))
    ensure_dirs(cfg)
    parallel=args.parallel if args.parallel is not None else int(cfg.get('render',{}).get('parallel_shots',1))
    provider=cfg.get('provider','storyforge')
    build_timeline()
    align_shots()
    lint()
    build_bed()
    build_voice_track()
    if provider=='storyforge':
        render_local_shots(parallel=parallel)
    else:
        print(f'Provider {provider} configured as external adapter stub. Set API key and implement adapter in scripts/provider_render.py.')
        print('Falling back to local storyforge render for now.')
        render_local_shots(parallel=parallel)
    mix_master()
    qc()
    print('DONE out/final.mp4')

if __name__=='__main__':
    main()
