"""
Reproducible Linux Docker HTTP-to-Celery-prefork cancellation E2E.

Opt-in integration harness (requires Docker daemon + Linux containers).
Does NOT run in the normal fast test suite.

What it verifies (real components, no mocks):
- Fresh image built from current working tree (source hash checked in container)
- Real Flask HTTP cancellation endpoint (CSRF + ownership)
- Real Celery prefork worker (concurrency>=2)
- Real ffmpeg subprocess
- Cancellation -> process exit/reap -> DB cancelled -> output cleaned
- No orphan ffmpeg processes remain for the job (container scan)
- Unrelated sentinel file outside job output dir is untouched
- Worker remains responsive and second task succeeds

Usage (from repo root, Docker running):
  python scripts/e2e_cancel_prefork_docker.py

Exit code 0 = PASS, non-zero = FAIL.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = os.environ.get("SNPRO_E2E_IMAGE", "snpro-phase766:local")
REDIS_IMAGE = os.environ.get("SNPRO_E2E_REDIS_IMAGE", "redis:7-alpine")
NETWORK = "snpro-e2e-net"
REDIS = "snpro-e2e-redis"
CONTAINER = "snpro-e2e-runner"

FILES = [
    "app/tools/tasks.py",
    "app/tools/_test_tasks.py",
    "tests/test_phase74_live_worker_cancel.py",
    "tests/test_phase76_cancel_safety.py",
]

def run(cmd, **kw):
    print("+", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, text=True, encoding='utf-8', errors='replace', capture_output=True, **kw)
    if r.stdout:
        print(r.stdout[-4000:])
    if r.stderr:
        print(r.stderr[-4000:])
    return r

def must(cmd, **kw):
    r = run(cmd, **kw)
    if r.returncode != 0:
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(cmd)}")
    return r

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    # host checks
    must(["docker", "info", "--format", "{{.OSType}}"])
    local_hashes = {f: sha256(ROOT / f) for f in FILES}
    print("LOCAL_HASHES=" + json.dumps(local_hashes))

    # build image from current working tree
    if os.environ.get("SNPRO_E2E_SKIP_BUILD") == "1":
        print("SKIP_BUILD=1 (using existing image)")
    else:
        dockerfile = os.environ.get("SNPRO_E2E_DOCKERFILE", str(ROOT / "scripts" / "Dockerfile.e2e"))
        build_cmd = ["docker", "build", "-t", IMAGE, "-f", dockerfile, "."]
        must(build_cmd, cwd=str(ROOT))
    img = must(["docker", "image", "inspect", IMAGE, "--format", "{{.Id}} {{.Created}}"])
    print("IMAGE=" + img.stdout.strip())

    # verify source in image
    py = "import hashlib,json; fs=%s;\nprint(json.dumps({f:hashlib.sha256(open(f,'rb').read()).hexdigest() for f in fs}))" % (json.dumps(FILES),)
    r = must(["docker", "run", "--rm", IMAGE, "python", "-c", py])
    inside = json.loads(r.stdout.strip().splitlines()[-1])
    print("INSIDE_HASHES=" + json.dumps(inside))
    for f in FILES:
        if inside[f].lower() != local_hashes[f].lower():
            raise SystemExit(f"hash mismatch for {f}: host={local_hashes[f]} image={inside[f]}")
    print("RESULT source_hash_match: PASS")

    # cleanup old resources
    subprocess.run(["docker", "rm", "-f", CONTAINER, REDIS], capture_output=True)
    subprocess.run(["docker", "network", "rm", NETWORK], capture_output=True)
    must(["docker", "network", "create", NETWORK])
    must(["docker", "run", "-d", "--rm", "--name", REDIS, "--network", NETWORK, REDIS_IMAGE])

    inner = r'''
import os, sys, time, subprocess, tempfile, json, re
sys.path.insert(0,'/app'); os.chdir('/app')
os.environ.setdefault("FLASK_SKIP_DOTENV","1")
os.environ.setdefault("CELERY_BROKER_URL","redis://snpro-e2e-redis:6379/0")
os.environ.setdefault("CELERY_RESULT_BACKEND","redis://snpro-e2e-redis:6379/1")
os.environ.setdefault("SNPRO_TEST_TASKS","1")
os.environ.setdefault("RATELIMIT_ENABLED","false")
tmp=tempfile.mkdtemp(prefix='snpro_e2e_')
storage_root=os.path.join(tmp,'storage'); os.makedirs(storage_root, exist_ok=True)
db_path=os.path.join(tmp,'e2e.db'); db_uri='sqlite:///'+db_path
os.environ['STORAGE_ROOT']=storage_root; os.environ['DATABASE_URL']=db_uri; os.environ['WTF_CSRF_ENABLED']='true'
import config as config_module
config_module.Config.SQLALCHEMY_DATABASE_URI=db_uri
config_module.Config.STORAGE_ROOT=storage_root
config_module.Config.WTF_CSRF_ENABLED=True
try: config_module.Config.RATELIMIT_ENABLED=False
except Exception: pass
from app import create_app
from extensions import db, make_celery
from models import User, Job
app=create_app(); app.config['TESTING']=False; app.config['WTF_CSRF_ENABLED']=True
app.config['SQLALCHEMY_DATABASE_URI']=db_uri; app.config['STORAGE_ROOT']=storage_root
app.config['SQLALCHEMY_ENGINE_OPTIONS']={"connect_args":{"timeout":30,"check_same_thread":False},"pool_pre_ping":True}
try:
    from extensions import limiter as _lim
    _lim.enabled=False
except Exception: pass
celery_app=make_celery(app)
results={}
def ok(name,cond,detail=''):
    results[name]={'pass':bool(cond),'detail':detail}
    print(f'RESULT {name}: {"PASS" if cond else "FAIL"} {detail}', flush=True)
    if not cond: raise SystemExit(f'FAIL {name} {detail}')

worker_log=os.path.join(storage_root,'worker.log'); logf=open(worker_log,'w',encoding='utf-8')
cmd=[sys.executable,'-m','celery','-A','celery_worker.celery','worker','-P','prefork','-c','2','-Q','light','-I','app.tools._test_tasks','--loglevel=info']
proc=subprocess.Popen(cmd,stdout=logf,stderr=subprocess.STDOUT,text=True,env=os.environ.copy(),cwd=os.getcwd())
try:
    ready=False; t0=time.time(); last_err=None
    while time.time()-t0<90:
        try:
            pong=celery_app.control.ping(timeout=2)
            if pong: ready=True; break
        except Exception as e: last_err=repr(e)
        if proc.poll() is not None:
            logf.flush(); logf.close(); print(open(worker_log).read()[-4000:]); raise SystemExit(f'worker exited rc={proc.returncode}')
        time.sleep(0.5)
    ok('worker_ready_prefork', ready, f'ping={ready} last_err={last_err}')

    with app.app_context():
        db.create_all(); db.session.execute(db.text('PRAGMA journal_mode=WAL')); db.session.execute(db.text('PRAGMA busy_timeout=30000')); db.session.commit()
        owner=User(username='owner',email='owner@example.com',is_verified=True); owner.set_password('password123')
        other=User(username='other',email='other@example.com',is_verified=True); other.set_password('password123')
        db.session.add_all([owner,other]); db.session.commit(); owner_id,other_id=owner.id,other.id
        db.session.remove(); db.engine.dispose()

    def get_csrf(client,path):
        html=client.get(path).get_data(as_text=True)
        m=re.search(r'name="csrf_token"[^>]*value="([^"]+)"',html)
        if not m: m=re.search(r'csrf-token" content="([^"]+)"',html)
        return m.group(1) if m else None
    def login(client,email,pw):
        token=get_csrf(client,'/auth/login')
        r=client.post('/auth/login',data={'username':email,'password':pw,'csrf_token':token},follow_redirects=False)
        return r.status_code, token

    client_owner=app.test_client(); client_other=app.test_client()
    csrf_owner_login=get_csrf(client_owner,'/auth/login')
    csrf_other_login=get_csrf(client_other,'/auth/login')
    s1=client_owner.post('/auth/login',data={'username':'owner@example.com','password':'password123','csrf_token':csrf_owner_login},follow_redirects=False).status_code
    s2=client_other.post('/auth/login',data={'username':'other@example.com','password':'password123','csrf_token':csrf_other_login},follow_redirects=False).status_code
    ok('owner_login', s1 in (200,302), f'status={s1}')
    ok('other_login', s2 in (200,302), f'status={s2}')
    csrf_owner=get_csrf(client_owner,'/tools/remove-audio') or csrf_owner_login
    csrf_other=get_csrf(client_other,'/tools/remove-audio') or csrf_other_login
    ok('csrf_token_obtained', bool(csrf_owner) and bool(csrf_other), f'owner={bool(csrf_owner)} other={bool(csrf_other)}')

    # sentinel outside job output dir
    sentinel=os.path.join(storage_root,'SENTINEL_DO_NOT_DELETE.txt')
    open(sentinel,'w').write('keep-me')

    with app.app_context():
        job=Job(user_id=owner_id,tool='test_long_ffmpeg_cancel',status='pending')
        db.session.add(job); db.session.commit(); job_id=job.id; db.session.remove(); db.engine.dispose()

    from app.tools._test_tasks import task_test_long_ffmpeg_cancel, task_test_quick_ok
    res=task_test_long_ffmpeg_cancel.apply_async(args=(job_id,), queue='light')

    t0=time.time(); running=False
    while time.time()-t0<30:
        with app.app_context():
            db.session.expire_all(); j=db.session.get(Job,job_id)
            if j and j.status=='running': running=True; db.session.remove(); break
            db.session.remove()
        time.sleep(0.2)
    ok('job_running', running)

    out_dir=os.path.join(storage_root,'temp_cancel_test',str(job_id))
    pid_file=os.path.join(out_dir,'ffmpeg.pid'); ffmpeg_pid=None; t0=time.time()
    while time.time()-t0<30:
        if os.path.exists(pid_file):
            try: ffmpeg_pid=int(open(pid_file).read().strip())
            except: ffmpeg_pid=None
        if ffmpeg_pid:
            try: os.kill(ffmpeg_pid,0); break
            except Exception: ffmpeg_pid=None
        time.sleep(0.1)
    ok('ffmpeg_pid_alive_before_cancel', ffmpeg_pid is not None and ffmpeg_pid>0, f'pid={ffmpeg_pid}')

    # orphan scan baseline: record ffmpeg processes before cancel
    def ffmpeg_scan():
        p=subprocess.run(['bash','-lc',"ps -eo pid,ppid,pgid,args | grep ffmpeg | grep -v grep || true"], capture_output=True,text=True,timeout=10)
        return [l for l in (p.stdout or '').splitlines() if l.strip()]
    before_scan=ffmpeg_scan()
    print('FFMPEG_SCAN_BEFORE=' + json.dumps(before_scan), flush=True)

    r=client_owner.post(f'/tools/job/{job_id}/cancel', data={}, follow_redirects=False)
    ok('csrf_reject_missing', r.status_code in (400,403), f'status={r.status_code}')
    r=client_other.post(f'/tools/job/{job_id}/cancel', data={'csrf_token':csrf_other}, follow_redirects=False)
    ok('other_user_reject', r.status_code in (403,404), f'status={r.status_code}')
    r=client_owner.post(f'/tools/job/{job_id}/cancel', data={'csrf_token':csrf_owner}, follow_redirects=False)
    ok('owner_cancel_http', r.status_code in (200,302), f'status={r.status_code}')

    t0=time.time(); terminal=None
    while time.time()-t0<60:
        with app.app_context():
            db.session.expire_all(); j=db.session.get(Job,job_id)
            if j and j.status in ('cancelled','failure','success'): terminal=j.status; db.session.remove(); break
            db.session.remove()
        time.sleep(0.2)
    with app.app_context():
        db.session.expire_all(); j=db.session.get(Job,job_id)
        final_status=j.status if j else None; final_msg=j.message if j else None; db.session.remove()
    ok('job_cancelled_status', terminal=='cancelled' and final_status=='cancelled', f'terminal={terminal} status={final_status} msg={final_msg}')

    t0=time.time(); alive=True
    while time.time()-t0<15:
        try: os.kill(ffmpeg_pid,0); alive=True
        except Exception: alive=False
        if not alive: break
        time.sleep(0.2)
    ok('ffmpeg_exited', not alive, f'pid={ffmpeg_pid} alive={alive}')

    t0=time.time()
    while time.time()-t0<45 and os.path.exists(out_dir): time.sleep(0.25)
    ok('output_cleaned', not os.path.exists(out_dir), f'exists={os.path.exists(out_dir)}')

    # orphan scan after cancel (give short settle window)
    time.sleep(1)
    after_scan=ffmpeg_scan()
    print('FFMPEG_SCAN_AFTER=' + json.dumps(after_scan), flush=True)
    # the job's ffmpeg pid should not remain; isolated container means no unrelated ffmpeg expected
    pid_still=[l for l in after_scan if str(ffmpeg_pid) in l.split()]
    ok('no_orphan_ffmpeg_for_job', len(pid_still)==0 and not alive, f'pid={ffmpeg_pid} remaining={pid_still} after_count={len(after_scan)}')

    # sentinel untouched
    ok('sentinel_untouched', os.path.exists(sentinel) and open(sentinel).read()=='keep-me', f'exists={os.path.exists(sentinel)}')

    with app.app_context():
        job2=Job(user_id=owner_id,tool='test_quick_ok',status='pending')
        db.session.add(job2); db.session.commit(); job2_id=job2.id; db.session.remove()
    res2=task_test_quick_ok.apply_async(args=(job2_id,),queue='light')
    got=res2.get(timeout=30)
    with app.app_context():
        db.session.expire_all(); j2=db.session.get(Job,job2_id); st2=j2.status if j2 else None; msg2=j2.message if j2 else None; db.session.remove()
    ok('second_task_success', st2=='success', f'status={st2} msg={msg2} result={got}')
    ok('worker_responsive_after_cancel', st2=='success')

    print('ALL_RESULTS='+json.dumps(results))
finally:
    try:
        if proc.poll() is None:
            proc.terminate(); proc.wait(timeout=10)
    except Exception:
        try: proc.kill()
        except: pass
    try: logf.close()
    except: pass
'''
    with tempfile.NamedTemporaryFile('w', delete=False, suffix='.py', encoding='utf-8') as f:
        f.write(inner)
        inner_path = f.name
    try:
        r = run(["docker", "run", "--rm", "--name", CONTAINER, "--network", NETWORK, "-w", "/app",
                 "-v", f"{inner_path}:/tmp/e2e.py:ro",
                 "-e", "FLASK_SKIP_DOTENV=1", "-e", "SNPRO_TEST_TASKS=1",
                 "-e", "CELERY_BROKER_URL=redis://snpro-e2e-redis:6379/0",
                 "-e", "CELERY_RESULT_BACKEND=redis://snpro-e2e-redis:6379/1",
                 IMAGE, "python", "/tmp/e2e.py"])
        print("E2E_EXIT=" + str(r.returncode))
        if r.returncode != 0:
            raise SystemExit(r.returncode)
    finally:
        os.unlink(inner_path)
        subprocess.run(["docker", "rm", "-f", CONTAINER, REDIS], capture_output=True)
        subprocess.run(["docker", "network", "rm", NETWORK], capture_output=True)

if __name__ == '__main__':
    main()
