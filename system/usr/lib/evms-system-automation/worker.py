"""Root-owned, fixed-purpose ONLYOFFICE updater. No user configuration or code."""
import os, json, hashlib, re, shutil, tempfile, time, urllib.request, subprocess as sp
from pathlib import Path

STATE=Path('/var/lib/evms-system-automation')
PACKAGE='onlyoffice-desktopeditors'
SOURCE='https://download.onlyoffice.com/repo/debian'
KEY='https://download.onlyoffice.com/GPG-KEY-ONLYOFFICE'
KEY_ID='8320CA65CB2DE8E5'
LIMIT=1024**3
# Never inherit user-controlled APT, Python, shell, or proxy settings.
ENV={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/root','LC_ALL':'C','DEBIAN_FRONTEND':'noninteractive'}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def status(state,message,**values):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=STATE,delete=False) as out:
        json.dump(dict(state=state,message=message,time=int(time.time()),**values),out,ensure_ascii=False)
        out.flush()
        os.fsync(out.fileno())
        os.fchmod(out.fileno(),0o644)
    os.replace(out.name,STATE/'status.json')

def run(*args,env=ENV,**kwargs):
    return sp.run(list(args),env=env,stdin=sp.DEVNULL,check=True,**kwargs)

def output(*args,env=ENV,timeout=30):
    return run(*args,env=env,capture_output=True,text=True,timeout=timeout).stdout.strip()

def installed():
    result=sp.run(['/usr/bin/dpkg-query','-W','-f=${db:Status-Status}|${Version}',PACKAGE],
        env=ENV,capture_output=True,text=True,timeout=15)
    return result.stdout.split('|',1)[1].strip() if result.returncode==0 and result.stdout.startswith('installed|') else ''

def newer(version,current):
    return not current or sp.run(['/usr/bin/dpkg','--compare-versions',version,'gt',current],env=ENV,timeout=10).returncode==0

def fetch_key(root):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(KEY,timeout=30) as res:
        if res.status!=200 or res.geturl()!=KEY:raise ValueError('Herstellerschlüssel nicht erreichbar.')
        data=res.read(65537)
    if not 0<len(data)<=65536:raise ValueError('Ungültige Schlüsseldatei.')
    key=root/('vendor.asc' if data.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----') else 'vendor.gpg')
    key.write_bytes(data);key.chmod(0o644)
    home=root/'gnupg';home.mkdir(mode=0o700)
    info=output('/usr/bin/gpg','--batch','--no-options','--homedir',str(home),'--with-colons','--show-keys',str(key))
    ids=[line.split(':')[4] for line in info.splitlines() if line.startswith('pub:')]
    if ids!=[KEY_ID]:raise ValueError('Herstellerschlüssel geändert; neue ausdrückliche Freigabe erforderlich.')
    return key

def isolated_apt(root,key,arch,source=SOURCE,suite='squeeze'):
    # Source, key and paths all come from the root-owned program, not the UI.
    for name in ('lists/partial','cache/archives/partial','empty','download'):
        (root/name).mkdir(parents=True,exist_ok=True)
    (root/'status').touch()
    (root/'source.sources').write_text(f'Types: deb\nURIs: {source}\nSuites: {suite}\nComponents: main\nArchitectures: {arch}\nSigned-By: {key}\n')
    opts={
        'Dir::Etc':str(root),'Dir::Etc::parts':str(root/'empty'),'Dir::Etc::main':'-',
        'Dir::Etc::netrc':'-','Dir::Etc::netrcparts':str(root/'empty'),
        'Dir::Etc::sourcelist':str(root/'source.sources'),'Dir::Etc::sourceparts':str(root/'empty'),
        'Dir::Etc::trusted':'-','Dir::Etc::trustedparts':str(root/'empty'),
        'Dir::Etc::preferences':'-','Dir::Etc::preferencesparts':'-',
        'Dir::State':str(root),'Dir::State::status':str(root/'status'),'Dir::State::lists':str(root/'lists'),
        'Dir::Cache':str(root/'cache'),'Dir::Cache::pkgcache':'','Dir::Cache::srcpkgcache':'',
        'Dir::Log':str(root),'APT::Architecture':arch,'APT::Get::AllowUnauthenticated':'false',
        'Acquire::AllowInsecureRepositories':'false','Acquire::AllowDowngradeToInsecureRepositories':'false',
        'Acquire::Check-Valid-Until':'true','Acquire::Languages':'none','Acquire::Retries':'1',
        'Acquire::https::Timeout':'45','Acquire::https::AllowRedirect':'false','APT::Update::Error-Mode':'any',
    }
    config=root/'apt.conf';config.write_text(''.join(f'{k} {json.dumps(v)};\n' for k,v in opts.items()))
    return dict(ENV,APT_CONFIG=str(config))

def candidate(env,arch):
    policy=output('/usr/bin/apt-cache','policy',PACKAGE,env=env,timeout=60)
    match=re.search(r'^\s*Candidate:\s*(\S+)',policy,re.M)
    if not match or match[1]=='(none)':raise ValueError('Kein Herstellerpaket verfügbar.')
    version=match[1]
    result=output('/usr/bin/apt-cache','show',PACKAGE+'='+version,env=env,timeout=60)
    for paragraph in result.split('\n\n'):
        fields=dict(line.split(': ',1) for line in paragraph.splitlines() if ': ' in line and not line.startswith(' '))
        if (fields.get('Package')==PACKAGE and fields.get('Version')==version and fields.get('Architecture') in (arch,'all')
            and re.fullmatch('[a-f0-9]{64}',fields.get('SHA256','')) and re.fullmatch('[0-9]+',fields.get('Size',''))):
            size=int(fields['Size'])
            if not 0<size<=LIMIT:raise ValueError('Paketgröße außerhalb des Freigabelimits.')
            return dict(version=version,architecture=fields['Architecture'],sha256=fields['SHA256'],size=size)
    raise ValueError('Signierte Paketmetadaten fehlen.')

def verify(path,receipt):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=receipt['size']:
        raise ValueError('Paketgröße stimmt nicht.')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=receipt['sha256']:raise ValueError('Paketprüfsumme stimmt nicht.')
    fields={field:output('/usr/bin/dpkg-deb','-f',str(path),field) for field in ('Package','Version','Architecture')}
    if fields!=dict(Package=PACKAGE,Version=receipt['version'],Architecture=receipt['architecture']):
        raise ValueError('Paketname, Version oder Architektur stimmt nicht.')

def install(path,receipt):
    # Re-check immediately before invoking APT, on the root-owned file.
    verify(path,receipt)
    if not newer(receipt['version'],installed()):return
    # The normal system trust configuration is used for dependencies only.
    # No vendor source is added to it; no removals, downgrades, or held-package overrides.
    options=('/usr/bin/apt-get','-o','APT::Get::AllowUnauthenticated=false','-o','Acquire::AllowInsecureRepositories=false',
        '-o','Acquire::AllowDowngradeToInsecureRepositories=false','-o','DPkg::Lock::Timeout=180',
        '-o','APT::Get::allow-Downgrades=false','-o','APT::Get::allow-Change-Held-Packages=false')
    run(*options,'-o','APT::Update::Error-Mode=any','update',timeout=600)
    run(*options,'--yes','--no-remove','--no-install-recommends','install',str(path))

def office_running():
    # Process names only; no document names, command lines or user data.
    for path in Path('/proc').glob('[0-9]*/comm'):
        try:
            if path.read_text().strip().casefold() in ('desktopeditors','onlyoffice-desk'):return True
        except (OSError,UnicodeError):pass
    return False

def main():
    if os.getuid()!=0 or STATE.is_symlink() or not STATE.is_dir() or STATE.stat().st_uid!=0 or STATE.stat().st_mode&0o022:
        raise SystemExit('Nur als installierter, root-geschützter Systemdienst starten.')
    try:
        arch=output('/usr/bin/dpkg','--print-architecture')
        if arch!='amd64':raise ValueError('Nur amd64 ist für diesen Systemdienst freigegeben.')
        status('checking','ONLYOFFICE: Herstellerquelle wird geprüft.')
        with tempfile.TemporaryDirectory(prefix='apt-',dir=STATE) as folder:
            root=Path(folder);root.chmod(0o755)
            env=isolated_apt(root,fetch_key(root),arch)
            run('/usr/bin/apt-get','update',env=env,timeout=300)
            receipt=candidate(env,arch)
            if not newer(receipt['version'],installed()):
                status('current','ONLYOFFICE ist aktuell.',version=installed());return
            if office_running():
                status('waiting','ONLYOFFICE ist geöffnet. Das Update wartet bis zur nächsten Prüfung.');return
            if shutil.disk_usage(root).free<receipt['size']+512*1024**2:raise ValueError('Nicht genug freier Speicher.')
            status('downloading','ONLYOFFICE wird automatisch geladen.',version=receipt['version'])
            run('/usr/bin/apt-get','download',PACKAGE+'='+receipt['version'],env=env,cwd=root/'download',timeout=7200)
            paths=list((root/'download').glob('*.deb'))
            if len(paths)!=1:raise ValueError('Unerwartete Download-Dateien.')
            verify(paths[0],receipt)
            if office_running():
                status('waiting','ONLYOFFICE ist geöffnet. Das Update wartet bis zur nächsten Prüfung.');return
            status('installing','ONLYOFFICE wird automatisch installiert.',version=receipt['version'])
            install(paths[0],receipt)
            if not installed() or newer(receipt['version'],installed()):raise ValueError('Installation nicht abgeschlossen.')
            status('current','ONLYOFFICE ist automatisch installiert und aktuell.',version=installed())
    except (OSError,ValueError,sp.SubprocessError) as err:
        status('error','Systeminstallation nicht abgeschlossen. '+(str(err) if isinstance(err,ValueError) else 'Herstellerquelle, Netzwerk oder Paketverwaltung prüfen.'))
        raise

if __name__=='__main__':main()
