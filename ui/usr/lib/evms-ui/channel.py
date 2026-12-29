"""Receive bounded, declarative desktop preferences. No plugins or remote commands."""
import json, time, urllib.request, datetime, subprocess, re, fcntl, http.client, os, hashlib, struct
from pathlib import Path
import glass
from gi.repository import GLib
P = glass.PROFILE
BASE = 'https://evms-dock.preciousjewel4096.chatgpt.site/'
LAST = P/'design-history.json'
OPTIONS = P/'interface.json'
PAUSED = P/'.design-pause'
STATUS = P/'design-status.txt'
TRIGGER = P/'.design-refresh'
NETFAIL = glass.FAIL+(http.client.HTTPException,RecursionError,KeyError,TypeError)
COLORS=('graphite','crystal','ice')
LIMITS={'clockSize':(54,160),'clockTop':(72,420),'sleepAfter':(5,300),'greetingSeconds':(2,15),'notchWidth':(96,240)}
BOOLEANS=('clock','troll','seconds','showDate')
THEMES=('evms','duenen')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

def get(path,limit):
    url=BASE+path
    req=urllib.request.Request(url,headers={'Cache-Control':'no-cache','User-Agent':'EVMS-Desktop/2.3.3'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as result:
        if result.geturl()!=url or result.status!=200: raise ValueError('Abruf fehlgeschlagen')
        data=result.read(limit+1)
        if len(data)>limit: raise ValueError('Datei zu groß')
        return data

def validate(body):
    if (type(body)!=dict or set(body)!={'schema','version','values'} or
        type(body['schema'])!=int or body['schema']!=2 or type(body['version'])!=int or
        not 0<body['version']<=2147483647 or type(body['values'])!=dict):
        raise ValueError('Ungültige Version')
    v=body['values']
    for k,x in v.items():
        if k in BOOLEANS: valid=type(x)==bool
        elif k in LIMITS: valid=type(x)==int and LIMITS[k][0]<=x<=LIMITS[k][1]
        elif k in ('clockColor','eyesColor','notchColor'):
            valid=type(x)==str and bool(re.fullmatch(r'#[a-fA-F0-9]{6}',x))
        elif k=='wallpaper':
            valid=type(x)==str and (x in THEMES or bool(re.fullmatch('[a-f0-9]{64}',x)))
        elif k=='dock':
            valid=(type(x)==dict and set(x)=={'color','gap','zoom'} and
                type(x['gap'])==int and x['gap'] in glass.GAPS and x['color'] in COLORS and type(x['zoom'])==bool)
        else: valid=False
        if not valid: raise ValueError('Unzulässige Designeinstellung')
    return body

def read(path,default):
    if not path.is_file(): return default
    return json.loads(path.read_text(encoding='utf-8'))

def extra():
    try:
        opts=validate({'schema':2,'version':1,'values':read(OPTIONS,{})})['values']
        return {k:x for k,x in opts.items() if k not in ('wallpaper','clock','troll','dock')}
    except NETFAIL: return {}

def imagefile(key):
    if not re.fullmatch('[a-f0-9]{64}',key): raise ValueError('Ungültiges Bild')
    file=P/'bilder'/(key+'.png')
    data=file.read_bytes() if file.is_file() else get('images/'+key+'.png',12*1024*1024)
    if (hashlib.sha256(data).hexdigest()!=key or len(data)<40 or
        data[:16]!=bytes.fromhex('89504e470d0a1a0a0000000d49484452')):
        raise ValueError('Bildprüfung fehlgeschlagen')
    w,h=struct.unpack('>II',data[16:24])
    if not (0<w<=7680 and 0<h<=4320 and w*h<=18000000): raise ValueError('Auflösung zu hoch')
    if not file.exists(): glass.write(file,data)
    return file

def status(s):
    glass.write(STATUS,datetime.datetime.now().strftime('%d.%m. %H:%M   ')+s)

def pause_old():
    # Keep a reversible copy of the previous standalone EVMS-Link launcher.
    for path in (P/'autostart/evms-link.desktop',glass.ROOT/'abruf.txt'):
        if path.is_file() and not path.is_symlink():
            if path.suffix=='.desktop' and 'glass-dock/EVMS-Link.py' not in path.read_text(): continue
            path.rename(path.with_suffix(path.suffix+'.vor-22'))

# Separate layout endpoint keeps the desktop.json contract for earlier versions.
LAYOUT_HISTORY=P/'remote-layout.json'
LAYOUT=P/'widgets-23.json'
DOCK_ITEMS={'start'}|{str(i) for i in range(3,13)}
QUICK_ITEMS={'search','files','sound','widgets','session'}
LOCATION_KEYS={'clock','calendar','storage','note'}
def validate_layout(obj):
    if (type(obj)!=dict or set(obj)!={'schema','version','values'} or type(obj['schema'])!=int or
        obj['schema']!=1 or type(obj['version'])!=int or not 1<=obj['version']<=2147483647 or
        type(obj['values'])!=dict):
        raise ValueError('Ungültige Layoutversion')
    for key,v in obj['values'].items():
        if key in ('calendar','storage','note','dockVisible','wave'):
            valid=type(v)==bool
        elif key=='side':
            valid=v in ('main','left','right')
        elif key in ('order','actions'):
            allowed=DOCK_ITEMS if key=='order' else QUICK_ITEMS
            valid=(type(v)==list and len(v)==len(allowed) and all(type(i)==str for i in v) and set(v)==allowed)
        elif key.startswith('place_') and key[6:] in LOCATION_KEYS:
            valid=v is None or (type(v)==list and len(v)==3 and v[0] in ('main','left','right')
                and all(type(n)==int and 0<=n<=1000 for n in v[1:]))
        elif key=='sleep':valid=type(v)==int and v in (0,60,120,300,600)
        elif key=='lift':valid=type(v)==int and 0<=v<=8
        else:valid=False
        if not valid:raise ValueError('Unzulässige Layoutoption')
    return obj

def merge_layout(**values):
    P.mkdir(parents=True,exist_ok=True)
    with (P/'layout.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        d=read(LAYOUT,{})
        if not isinstance(d,dict):raise ValueError('Lokale Anordnung ist beschädigt')
        for k in LOCATION_KEYS:
            if 'pos_'+k in values and 'place_'+k not in values:d.pop('place_'+k,None)
        for k,v in values.items():
            if v is None:d.pop(k,None)
            else:d[k]=v
        glass.write(LAYOUT,json.dumps(d,ensure_ascii=False))

def layout_release(release):
    validate_layout(release)
    previous=read(LAYOUT_HISTORY,{'version':0,'values':{}})
    if release['version']<previous['version']:raise ValueError('Ältere Anordnung ignoriert')
    if release['version']==previous['version']:
        if release!=previous:raise ValueError('Layoutversion doppelt vergeben')
        return
    changes={k:v for k,v in release['values'].items() if k not in previous['values'] or v!=previous['values'][k]}
    changes.pop('order',None)  # Dock pins belong to the local user.
    if 'dockVisible' in changes:changes['dock']=changes.pop('dockVisible')
    if 'side' in changes:
        for k in LOCATION_KEYS:
            changes['pos_'+k]=None
            if 'place_'+k in release['values']:changes['place_'+k]=release['values']['place_'+k]
    for k in LOCATION_KEYS:
        if 'place_'+k in changes:changes['pos_'+k]=None
    if PAUSED.exists():return
    if changes:merge_layout(**changes)
    glass.write(LAYOUT_HISTORY,json.dumps(release))

def device_profile():
    return os.environ.get('EVMS_DEVICE') if os.environ.get('EVMS_DEVICE') in ('acer','mac-mini') else None

def enroll():
    if device_profile():return
    # A previous pause or a linked local design takes precedence.
    if not ENABLED.exists() and not PAUSED.exists() and not (P/'design-source.txt').exists():
        enable()

def apply_release(release,current,save,wallpaper,composited):
    version=release['version']
    previous=read(LAST,{'version':0,'values':{}})
    if version<previous['version']: raise ValueError('Ältere Version ignoriert')
    if version==previous['version']:
        if release!=previous: raise ValueError('Versionskonflikt')
        return
    changes={k:v for k,v in release['values'].items() if v!=previous['values'].get(k)}
    if 'wallpaper' in changes and changes['wallpaper'] not in THEMES:
        imagefile(changes['wallpaper'])
    if PAUSED.exists(): return
    opts=extra()
    user=current()
    old=user.copy()
    for k,v in changes.items():
        if k in ('clock','troll','wallpaper'): user[k]=v
        elif k!='dock': opts[k]=v
    # The native dock reads the validated profile at runtime, even offline.
    if 'wallpaper' in changes and not wallpaper(user['wallpaper']):
        raise RuntimeError('Hintergrund konnte nicht gesetzt werden')
    if user!=old: save(user)
    # Update matching local overrides only if this field actually changed.
    layout={}
    if 'clockSize' in changes:layout['localSize']=None
    if 'clockTop' in changes:layout.update(pos_clock=None,place_clock=None)
    if 'seconds' in changes:layout['seconds']=None
    if 'sleepAfter' in changes:layout['sleep']=None
    if layout:merge_layout(**layout)
    glass.write(OPTIONS,json.dumps(opts))
    glass.write(LAST,json.dumps(release))
    
def update(current,save,wallpaper,composited):
    if device_profile() or PAUSED.exists(): return
    try:
        with (P/'design.lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            rel=validate(json.loads(get('desktop.json',4096).decode('utf-8')))
            apply_release(rel,current,save,wallpaper,composited)
            if PAUSED.exists():return
            revision=validate_layout(json.loads(get('layout.json',4096).decode('utf-8')))
            layout_release(revision)
            if not PAUSED.exists():status('Verbunden   ·   Design '+str(rel['version'])+'   ·   Anordnung '+str(revision['version']))
    except NETFAIL as err:
        status('Abruf oder Übernahme fehlgeschlagen. Neuer Versuch folgt. '+type(err).__name__)

def timer(current,save,wallpaper,composited):
    import threading
    if device_profile():return
    enroll()
    if ENABLED.exists(): pause_old()
    next_check=0
    worker=None
    def tick():
        nonlocal next_check,worker
        if not ENABLED.exists() or PAUSED.exists() or worker and worker.is_alive(): return True
        if time.monotonic()>=next_check or TRIGGER.exists():
            TRIGGER.unlink(missing_ok=True)
            next_check=time.monotonic()+60
            worker=threading.Thread(target=update,args=(current,save,wallpaper,composited()),daemon=True)
            worker.start()
        return True
    GLib.timeout_add_seconds(2,tick)

ENABLED=P/'.design-auto'
def enable():
    if device_profile():return
    pause_old()
    glass.write(ENABLED,'2')
    PAUSED.unlink(missing_ok=True)
    glass.write(TRIGGER,'1')

def resetdock():
    with (P/'design.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if glass.BACKUP.exists():
            glass.change(0,0,False,None)
            if LAST.exists():
                d=read(LAST,{})
                d['values'].pop('dock',None)
                d['version']=0
                glass.write(LAST,json.dumps(d))

