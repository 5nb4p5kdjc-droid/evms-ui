#!/usr/bin/python3
"""One-time, explicitly approved migration of the packaged EVMS updater.
Download this reviewed script from the development branch and run as your normal user.
It verifies the device-specific signed bootstrap and UI before requesting sudo.
"""
import hashlib, importlib.util, json, os, re, stat, subprocess, sys, tempfile, time
import urllib.request
from pathlib import Path

REPO='5nb4p5kdjc-droid/evms-ui'
ISSUER='https://token.actions.githubusercontent.com'
TARGET=Path('/usr/lib/evms-desktop/updates.py')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def device_from_vendor(vendor):
    vendor=vendor.strip().casefold()
    if vendor in ('acer','acer inc.'):return 'acer'
    if vendor in ('apple inc.','apple computer, inc.','apple computer inc.'):return 'mac-mini'
    raise ValueError('Gerät konnte nicht eindeutig zugeordnet werden.')

def get(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'EVMS-Desktop','Cache-Control':'no-cache'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as res:
        if res.status!=200 or res.geturl()!=url:raise ValueError('Unerwartete Quelle')
        raw=res.read(limit+1)
    if len(raw)>limit:raise ValueError('Datei zu groß')
    return json.loads(raw.decode('utf-8'))

def verify_bootstrap(env,device,folder):
    if type(env)!=dict or set(env)!={'bundle','payload'} or any(type(v)!=str for v in env.values()):
        raise ValueError('Ungültiger Signaturnachweis')
    for name,value in env.items():(folder/(name+'.json')).write_text(value,encoding='utf-8')
    subprocess.run(['/usr/bin/cosign','verify-blob','--bundle','bundle.json',
        '--certificate-identity',f'https://github.com/{REPO}/.github/workflows/device-release.yml@refs/heads/devices/{device}',
        '--certificate-oidc-issuer',ISSUER,'payload.json'],cwd=folder,check=True,timeout=90,
        stdin=subprocess.DEVNULL,env={'HOME':str(Path.home()),'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
    data=json.loads(env['payload'])
    if (type(data)!=dict or set(data)!={'schema','product','device','issued','sha256','source'}
        or type(data['schema'])!=int or data['schema']!=1 or data['product']!='evms-device-updater'
        or data['device']!=device or type(data['issued'])!=int or not -900<=time.time()-data['issued']<=45*86400
        or type(data['source'])!=str or len(data['source'])>65536):
        raise ValueError('Unpassender Updater')
    source=data['source'].encode()
    if hashlib.sha256(source).hexdigest()!=data['sha256']:raise ValueError('Prüfsumme stimmt nicht')
    if not re.search(r'^DEVICE='+repr(device)+r'$',data['source'],re.M):raise ValueError('Falsches Geräteprofil')
    compile(source,'updates.py','exec')
    return source

def main():
    if os.getuid()==0 or len(sys.argv)!=1:
        raise ValueError('Als normaler EVMS-Benutzer ohne sudo starten.')
    if not Path('/usr/bin/cosign').is_file():raise ValueError('Zuerst das Debian-Paket cosign installieren.')
    device=device_from_vendor(Path('/sys/class/dmi/id/sys_vendor').read_text())
    target_info=TARGET.lstat()
    if not stat.S_ISREG(target_info.st_mode) or target_info.st_uid!=0 or target_info.st_mode&0o022:
        raise ValueError('Der vorhandene EVMS-Updater ist keine geschützte reguläre Datei.')
    repo=get('https://api.github.com/repos/'+REPO,131072)
    if repo['id']!=1510708887 or repo['owner']['id']!=373318680 or repo['full_name']!=REPO:
        raise ValueError('Repository-Identität stimmt nicht.')
    base=f'https://raw.githubusercontent.com/{REPO}/updates-{device}/'
    with tempfile.TemporaryDirectory(prefix='evms-device-') as tmp:
        folder=Path(tmp)
        source=verify_bootstrap(get(base+'bootstrap.json',256*1024),device,folder)
        path=folder/'updates.py';path.write_bytes(source)
        # Signature checked before importing any new code. Also preflight current signed UI.
        spec=importlib.util.spec_from_file_location('evms_new_updater',path)
        updater=importlib.util.module_from_spec(spec);spec.loader.exec_module(updater)
        if updater.DEVICE!=device or updater.UPDATE_URL!=base+'update.json':raise ValueError('Falscher Kanal')
        release=updater.verify(get(base+'update.json',1048576))
        if updater.key(release['version'])<=updater.key(updater.local()[0]):
            raise ValueError('Geräte-UI muss neuer als die lokale Basis sein.')
        print('Gerät:',device,'· geprüfte Oberfläche:',release['version'])
        print('Es wird nur der lokale EVMS-Updater ersetzt. Der alte Updater bleibt als Sicherung erhalten.')
        print('Anschließend bitte neu starten und in der EVMS-Zentrale die Programmupdates aktivieren.')
        if input('Diesen Rechner umstellen? [ja/N] ').strip().casefold()!='ja':return
        updater.PROFILE.mkdir(parents=True,exist_ok=True)
        updater.CACHE.mkdir(parents=True,exist_ok=True)
        # Keep the old watch process paused until reboot. Stage the verified UI in
        # the isolated cache, without unpausing the real legacy program/design flags.
        updater.write(updater.PAUSE,'1')
        updater.write(updater.PROFILE/'.design-pause','1')
        updater.PAUSE=folder/'staging-pause'
        with (updater.CACHE/'lock').open('a') as lock:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX)
            updater.install(release)
            if updater.resolve()[0]!=release['version']:raise ValueError('Geräte-UI konnte nicht bereitgestellt werden.')
        # Only the reviewed, signature-verified updater is installed with root
        # privileges; the four UI files remain entirely in the user profile.
        subprocess.run(['/usr/bin/sudo','/bin/sh','-eu','-c','''
dest=/usr/lib/evms-desktop/updates.py
test -f "$dest" && test ! -L "$dest"
backup="$dest.evms-shared-backup"
if [ ! -e "$backup" ]; then
    cp -p -- "$dest" "$backup"
fi
stage=$(mktemp /usr/lib/evms-desktop/.updates-device.XXXXXX)
trap 'rm -f -- "$stage"' EXIT
install -o root -g root -m 0644 -- "$1" "$stage"
mv -fT -- "$stage" "$dest"
''','evms-enroll',str(path)],check=True)
    print('Gerätekanal eingerichtet:',device)
    print('Bitte jetzt neu starten und Programmupdates einmal aktivieren.')

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as err:
        print('Einrichtung abgebrochen:',err,file=sys.stderr)
        raise SystemExit(1)
