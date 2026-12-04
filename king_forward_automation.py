"""M48: bounded orchestration of the unchanged frozen V2 collector."""
import argparse,hashlib,json,os,subprocess,sys,time
from pathlib import Path
from king_forward_v2 import summarize,canonical,write

DAY=86400
MAX_DAILY=12
MAX_SESSIONS=240
MAX_DAYS=30
MAX_ARCHIVE=512*1024*1024
COOLDOWN=6*3600
TIMEOUT=135
BRANCH='forward-v2-state'
STATE='FORWARD_AUTOMATION.json'
PROGRESS='FORWARD_PROGRESS.json'

def permit(s,r,now,public,archive):
    if not public: return 'NONPUBLIC_REPOSITORY'
    if r['version']!='forward-v2': raise ValueError('Wrong collector version')
    if r['pilot_blocked']: return 'PILOT_BLOCKED'
    if r['holdout']['settled']==r['holdout']['target'] and not r['pending']: return 'COMPLETE'
    if archive>=MAX_ARCHIVE: return 'ARCHIVE_LIMIT'
    if now-s['started']>=MAX_DAYS*DAY: return 'CAMPAIGN_EXPIRED'
    rs=s['sessions']
    if len(rs)>=MAX_SESSIONS: return 'SESSION_LIMIT'
    if sum(x['start']//DAY==now//DAY for x in rs)>=MAX_DAILY: return 'DAILY_LIMIT'
    if len(rs)>=3 and all(x['status']!='SUCCEEDED' for x in rs[-3:]):
        last=rs[-1].get('end',rs[-1]['start'])
        if now-last<COOLDOWN: return 'COOLDOWN'
    return 'READY'

def reserve(s,now,run,minutes):
    if minutes not in (30,60,105) or any(x['run']==run for x in s['sessions']): raise ValueError('Invalid or duplicate reservation')
    s=json.loads(canonical(s))
    if s['active'] is not None:
        a=s['sessions'][-1]
        if a['run']!=s['active'] or a['status']!='RUNNING': raise ValueError('Invalid active reservation')
        a.update(status='INTERRUPTED',end=now)
    s['sessions'].append(dict(run=run,start=now,minutes=minutes,status='RUNNING'))
    s['active']=run
    return s

def finish(s,run,now,status):
    if status not in ('SUCCEEDED','FAILED','NO_PROGRESS') or s['active']!=run: raise ValueError('Invalid finish')
    s=json.loads(canonical(s)); a=s['sessions'][-1]
    if a['run']!=run or a['status']!='RUNNING' or now<a['start']: raise ValueError('Invalid reservation')
    a.update(status=status,end=now)
    s['active']=None
    return s

def progress(s,r,now,archive,status):
    rs=s['sessions']; p=r['pilot']; h=r['holdout']
    return dict(version='automation-v1',status=status,updated=now,started=s['started'],
        sessions=len(rs),daily_sessions=sum(x['start']//DAY==now//DAY for x in rs),
        last_session=rs[-1] if rs else None,active=s['active'],
        limits=dict(daily_sessions=MAX_DAILY,campaign_sessions=MAX_SESSIONS,campaign_days=MAX_DAYS,
            admission_archive_bytes=MAX_ARCHIVE,job_timeout_minutes=TIMEOUT,cooldown_seconds=COOLDOWN),
        archive_bytes=archive,pilot={k:p[k] for k in ('markets','healthy_windows','settled','samples','paired_samples')},
        holdout={k:h[k] for k in ('markets','settled','target')},pending=r['pending'])

def read_report(state):
    journal=state/'forward.jsonl'; manifest=state/'FORWARD_MANIFEST.json'
    if not journal.is_file() or not manifest.is_file(): raise ValueError('M47 initialized journal/manifest required')
    f=json.loads(manifest.read_text())
    if f['version']!='forward-v2': raise ValueError('Invalid manifest version')
    root=Path(__file__).resolve().parent
    for name,digest in f['source_sha256'].items():
        if Path(name).name!=name or hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Frozen V2 source mismatch: '+name)
    rows=[json.loads(line) for line in journal.read_text().splitlines() if line.strip()]
    total=0
    for e in rows:
        if e['event']!='window': continue
        p=(state/e['snapshot_path']).resolve()
        if not p.is_relative_to(state.resolve()): raise ValueError('Unsafe archive path')
        raw=p.read_bytes(); total+=len(raw)
        if hashlib.sha256(raw).hexdigest()!=e['snapshot_sha256']: raise ValueError('Archive digest mismatch')
    return summarize(rows),total

def validate_state(s):
    if s['version']!=1 or not isinstance(s['sessions'],list): raise ValueError('Invalid automation state')
    rs=s['sessions']; ids=set(); previous=s['started']
    for i,a in enumerate(rs):
        if a['run'] in ids or a['start']<previous or a['minutes'] not in (30,60,105): raise ValueError('Invalid reservation history')
        ids.add(a['run']); previous=a['start']
        if a['status']=='RUNNING':
            if i!=len(rs)-1 or s['active']!=a['run']: raise ValueError('Invalid active state')
        elif a['status'] not in ('SUCCEEDED','FAILED','NO_PROGRESS','INTERRUPTED') or a['end']<a['start']:
            raise ValueError('Invalid session status')
    if s['active'] is not None and (not rs or rs[-1]['run']!=s['active'] or rs[-1]['status']!='RUNNING'):
        raise ValueError('Dangling active state')

def git(state,*args):
    return subprocess.check_output(['git','-C',str(state),*args],text=True,timeout=90).strip()

def assert_synced(state):
    # Never push partially committed child state or dirty/unpublished observations.
    if git(state,'status','--porcelain'): raise ValueError('Uncommitted state; recover from remote')
    local=git(state,'rev-parse','HEAD')
    remote=git(state,'ls-remote','origin','refs/heads/'+BRANCH).split()
    if not remote or local!=remote[0]: raise ValueError('Local state is not the durable remote checkpoint')

def checkpoint(state,s,p,msg):
    assert_synced(state)
    write(state/STATE,canonical(s)); write(state/PROGRESS,canonical(p))
    git(state,'add',STATE,PROGRESS); git(state,'commit','-m',msg)
    git(state,'push','origin','HEAD:refs/heads/'+BRANCH)
    assert_synced(state)

def publish(p):
    Path('forward_automation_session.json').write_bytes(canonical(p))
    print('FORWARD_AUTOMATION',json.dumps(p,allow_nan=False),flush=True)
    summary=os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary,'a') as f:
            f.write('# Forward collection status\n\n')
            f.write(f"Status: **{p['status']}**\n\n")
            f.write(f"Healthy pilot: {p['pilot']['healthy_windows']}/20; settled: {p['pilot']['settled']}\n\n")
            f.write(f"Holdout: {p['holdout']['settled']}/{p['holdout']['target']} settled; {p['holdout']['markets']} collected\n\n")
            f.write(f"Sessions: {p['sessions']}/{MAX_SESSIONS}; today: {p['daily_sessions']}/{MAX_DAILY}\n\n")
            f.write(f"Compressed observation bytes: {p['archive_bytes']}\n")

def main(state_dir,minutes,public,run):
    state=Path(state_dir).resolve()
    if not public: raise SystemExit('Automatic collection is restricted to public repositories')
    assert_synced(state)
    before,archive=read_report(state); now=time.time()
    s=json.loads((state/STATE).read_text()) if (state/STATE).exists() else dict(version=1,started=now,sessions=[],active=None)
    validate_state(s)
    admission=permit(s,before,now,public,archive)
    if admission!='READY':
        publish(progress(s,before,now,archive,admission)); return
    s=reserve(s,now,run,minutes)
    checkpoint(state,s,progress(s,before,now,archive,'RUNNING'),'Reserve forward automation session '+run)
    # Use the exact frozen program, not a modified copy or monkeypatch.
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('king_forward_v2.py')),
        '--minutes',str(minutes),'--state-dir',str(state)],check=False)
    assert_synced(state)
    after,archive=read_report(state)
    grew=any(after[k]['markets']>before[k]['markets'] or after[k]['settled']>before[k]['settled'] for k in ('pilot','holdout'))
    status='FAILED' if result.returncode else 'SUCCEEDED' if grew else 'NO_PROGRESS'
    now=time.time(); s=finish(s,run,now,status)
    next_status=permit(s,after,now,public,archive)
    p=progress(s,after,now,archive,status if next_status=='READY' else next_status)
    checkpoint(state,s,p,'Finish forward automation session '+run)
    publish(p)
    if result.returncode: raise SystemExit(result.returncode)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--state-dir',required=True); p.add_argument('--minutes',type=int,choices=(30,60,105),required=True)
    p.add_argument('--public',action='store_true'); p.add_argument('--run',required=True)
    a=p.parse_args(); main(a.state_dir,a.minutes,a.public,a.run)
