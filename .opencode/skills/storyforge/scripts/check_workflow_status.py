#!/usr/bin/env python3
import os, sys, json, requests

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

REPO = os.environ.get('GITHUB_REPOSITORY', 'asu-dev-ai/storyforge')
WORKFLOW = sys.argv[1] if len(sys.argv) > 1 else 'storyforge-render.yml'
TOKEN_FILE = os.environ.get('GITHUB_TOKEN_FILE', r'D:\New folder (2)\github api .txt')

token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
if not token and os.path.exists(TOKEN_FILE):
    token = open(TOKEN_FILE, 'r', encoding='utf-8-sig').read().strip()
    for line in token.splitlines():
        line=line.strip()
        if line.startswith('ghp_') or line.startswith('github_pat_') or len(line)>20:
            token=line.strip(); break
if not token:
    print(json.dumps({'ok':False,'error':'missing token'})); sys.exit(2)

h={'Authorization':f'Bearer {token}','Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
runs = requests.get(f'https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?per_page=1', headers=h, timeout=30).json()
run = (runs.get('workflow_runs') or [None])[0]
if not run:
    print(json.dumps({'ok':False,'error':'no runs'})); sys.exit(1)
out={'ok':True,'run_id':run['id'],'status':run['status'],'conclusion':run['conclusion'],'url':run['html_url'],'branch':run['head_branch'],'sha':run['head_sha'][:12]}
jobs = requests.get(run['jobs_url'], headers=h, timeout=30).json().get('jobs',[])
out['jobs']=[{'name':j['name'],'status':j['status'],'conclusion':j['conclusion']} for j in jobs]
failed = next((j for j in jobs if j.get('conclusion')=='failure'), None)
if failed:
    log = requests.get(f"https://api.github.com/repos/{REPO}/actions/jobs/{failed['id']}/logs", headers=h, timeout=60)
    lines = log.text.splitlines()
    # capture error context
    keys=['error','traceback','failed','exception','skia_import_failed','module not found','no such file']
    hits=[]
    for i,l in enumerate(lines):
        if any(k in l.lower() for k in keys):
            hits.append(i)
    picked=[]
    seen=set()
    for i in hits[-30:]:
        for j in range(max(0,i-2), min(len(lines),i+3)):
            if j not in seen:
                seen.add(j); picked.append(lines[j])
    out['failure_tail']='\n'.join(picked[-120:] or lines[-60:])
print(json.dumps(out, ensure_ascii=False, indent=2))
if run.get('conclusion') == 'failure':
    sys.exit(1)
