"""Small user-session updater. Installed with the base, never replaced by a UI release."""
import datetime, fcntl, hashlib, json, os, re, shutil, subprocess, sys
import tempfile, time, urllib.request, http.client
from pathlib import Path
APP=Path(__file__).resolve().parent
BASE='2.3.3-1'
# Fixed at build time for this device branch; never read from a network response.
DEVICE='mac-mini'
if DEVICE not in ('acer','mac-mini'):raise RuntimeError('Unknown device profile')
HOME=Path.home()
PROFILE=HOME/'.config/evms-desktop'
CACHE=HOME/'.local/share/evms-ui/devices'/DEVICE
ACTIVE=CACHE/'current.json'
HIGHEST=CACHE/'accepted.json'
PAUSE=PROFILE/'.program-pause'
STATUS=PROFILE/'program-status.txt'
REPO='5nb4p5kdjc-droid/evms-ui'
IDENTITY=f'https://github.com/{REPO}/.github/workflows/device-release.yml@refs/heads/devices/{DEVICE}'
UPDATE_URL=f'https://raw.githubusercontent.com/{REPO}/updates-{DEVICE}/update.json'
ISSUER='https://token.actions.githubusercontent.com'
FILES={'evms-center','channel.py','glass.py','surface.py'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
def get(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'EVMS-Desktop','Cache-Control':'no-cache'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=18) as res:
        if res.status!=200 or res.geturl()!=url: raise ValueError()
        data=res.read(limit+1)
        if len(data)>limit: raise ValueError()
        return json.loads(data.decode('utf-8'))
def key(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{1,5}\.\d{1,5}\.\d{1,5}-\d{1,5}',v,re.ASCII): raise ValueError()
    return tuple(int(k) for k in re.split('[.-]',v))
def write(path,s):
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,delete=False) as f:
        f.write(s)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)
def status(msg):
    write(STATUS,datetime.datetime.now().strftime('%d.%m. %H:%M · ')+DEVICE+' · '+msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def local():
    path=Path('/usr/lib/evms-ui')
    if (path/'evms-center').is_file():
        try:
            v=subprocess.check_output(['/usr/bin/dpkg-query','-W','-f=${Status} ${Version}','evms-ui'],stderr=subprocess.DEVNULL,text=True,timeout=2).split()
            if v[:3]==['install','ok','installed'] and key(v[3])>key(BASE):return v[3],path
        except (ValueError,OSError,IndexError,subprocess.SubprocessError):pass
    return BASE,APP
def resolve():
    v,where=local()
    try:
        meta=json.loads(ACTIVE.read_text())
        newer=meta['version']
        if type(meta)==dict and meta.get('device')==DEVICE and key(newer)>key(v) and re.fullmatch('build-[a-f0-9]{64}',meta['dir']):
            path=CACHE/meta['dir']
            if all(sha((path/n).read_bytes())==meta['hash'][n] for n in FILES):
                return newer,path
    except (OSError,ValueError,TypeError,AttributeError,KeyError,RecursionError):pass
    return v,where
def verify(envelope):
    if type(envelope)!=dict or set(envelope)!={'bundle','payload'} or any(type(v)!=str for v in envelope.values()):raise ValueError()
    with tempfile.TemporaryDirectory() as tmp:
        for name,value in envelope.items():
            (Path(tmp)/(name+'.json')).write_bytes(value.encode('utf-8'))
        subprocess.run(['/usr/bin/cosign','verify-blob','--bundle','bundle.json',
          '--certificate-identity',IDENTITY,'--certificate-oidc-issuer',ISSUER,'payload.json'],
          cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
          check=True,timeout=90,env={'HOME':str(HOME),'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
    data=json.loads(envelope['payload'])
    if (type(data)!=dict or set(data)!={'schema','product','device','version','issued','files'} or type(data['schema'])!=int or data['schema']!=2
        or data['product']!='evms-ui' or data['device']!=DEVICE or type(data['issued'])!=int or not -900<=time.time()-data['issued']<=45*86400
        or type(data['files'])!=dict or set(data['files'])!=FILES):raise ValueError()
    key(data['version'])
    for n,s in data['files'].items():
        if type(s)!=str or not s:raise ValueError()
        compile(s,n,'exec')
    return data
def install(data):
    if data.get('device')!=DEVICE or data.get('schema')!=2:raise ValueError('Wrong device channel')
    v=data['version']
    current=resolve()[0]
    if PAUSE.exists():return
    hashes={n:sha(s.encode()) for n,s in data['files'].items()}
    name='build-'+sha(json.dumps([v,hashes],sort_keys=True).encode())
    if HIGHEST.exists():
        previous=json.loads(HIGHEST.read_text())
        if key(v)<key(previous['version']) or (key(v)==key(previous['version']) and name!=previous['dir']):
            raise ValueError('Rollback or reused version')
    if key(v)<key(current):raise ValueError()
    if key(v)==key(current):
        status('Signatur geprüft · '+v+' aktuell')
        return
    target=CACHE/name
    stage=Path(tempfile.mkdtemp(dir=CACHE))
    try:
        for n,s in data['files'].items():(stage/n).write_bytes(s.encode())
        (stage/'evms-center').chmod(0o700)
        if not target.exists():os.rename(stage,target)
        if not all(sha((target/n).read_bytes())==hashes[n] for n in FILES):raise ValueError()
        if PAUSE.exists():return
        write(HIGHEST,json.dumps(dict(version=v,dir=name)))
        write(ACTIVE,json.dumps(dict(device=DEVICE,version=v,dir=name,hash=hashes)))
        status('Signatur geprüft · '+v+' bereit')
    finally:
        if stage.exists():shutil.rmtree(stage)
def check():
    if PAUSE.exists():return
    try:
        status('Prüfe Programmversion …')
        info=get('https://api.github.com/repos/'+REPO,131072)
        if info['id']!=1510708887 or info['owner']['id']!=373318680 or info['full_name']!=REPO:raise ValueError()
        envelope=get(UPDATE_URL,1048576)
        install(verify(envelope))
    except (subprocess.SubprocessError,FileNotFoundError):
        status('Signaturprüfung nicht erfolgreich · bisherige Version bleibt')
    except (OSError,http.client.HTTPException):
        status('Quelle nicht erreichbar · neuer Versuch folgt')
    except (ValueError,KeyError,TypeError,AttributeError,RecursionError,SyntaxError,OverflowError):
        status('Update ungültig oder veraltet · bisherige Version bleibt')
def work(mode):
    if mode=='reset':write(PAUSE,'1')
    with (CACHE/'lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|(0 if mode=='reset' else fcntl.LOCK_NB))
        except BlockingIOError:return
        if mode=='reset':
            ACTIVE.unlink(missing_ok=True)
            status('Lokale Version '+local()[0])
        else:check()
def run():
    if os.getuid()==0 or os.getenv('EVMS_SESSION')!='1' or os.getenv('XDG_CONFIG_HOME')!=str(PROFILE):
        raise SystemExit(1)
    os.umask(0o077)
    PROFILE.mkdir(parents=True,exist_ok=True)
    CACHE.mkdir(parents=True,exist_ok=True)
    mode=sys.argv[1]
    if mode=='device': print(DEVICE)
    elif mode=='version': print(resolve()[0])
    elif mode in ('check','reset'):work(mode)
    elif mode=='launch':
        v,path=resolve()
        os.environ['EVMS_UI_RUNNING']=v
        os.environ['EVMS_DEVICE']=DEVICE
        # Also pause the legacy declarative design channel in the bundled fallback.
        write(PROFILE/'.design-pause','1')
        args=sys.argv[2:]
        if '--widgets' in args and '--refresh' not in args:
            subprocess.Popen(['/usr/bin/python3','-I',str(APP/'updates.py'),'watch',str(os.getpid())],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        os.execv('/usr/bin/python3',['python3','-I','-B',str(path/'evms-center'),*args])
    elif mode=='watch':
        import select
        poll=select.poll()
        poll.register(os.pidfd_open(int(sys.argv[2])),select.POLLIN)
        if poll.poll(12000):return
        while True:
            work('check')
            if poll.poll(900000):return
    else: raise SystemExit(2)
if __name__=='__main__':run()
