"""Build the flat, single-package APT index. Run in a fresh directory."""
from pathlib import Path
import datetime, email.utils, gzip, hashlib, subprocess, sys
p=Path(sys.argv[1]).resolve()
if len(sys.argv)!=3 or sys.argv[2] not in ('acer','mac-mini'):
    raise SystemExit('Specify an explicit device: acer or mac-mini')
device=sys.argv[2]
if p.exists(): raise SystemExit('Choose a new build folder')
p.mkdir()
ui=Path('ui')
control=(ui/'DEBIAN/control').read_text()
if not control.startswith('Package: evms-ui\n') or list((ui/'DEBIAN').iterdir())!=[ui/'DEBIAN/control']:
    raise SystemExit('Expected evms-ui without maintainer scripts')
allowed={'DEBIAN/control','usr/lib/evms-ui/evms-center','usr/lib/evms-ui/glass.py','usr/lib/evms-ui/surface.py','usr/lib/evms-ui/channel.py'}
if any(f.is_symlink() for f in ui.rglob('*')) or {str(f.relative_to(ui)) for f in ui.rglob('*') if f.is_file()}!=allowed:
    raise SystemExit('Unexpected package contents')
for f in sorted((ui/'usr/lib/evms-ui').iterdir()):
    compile(f.read_bytes(),str(f),'exec')
    f.chmod(0o755 if f.name=='evms-center' else 0o644)
subprocess.run(['dpkg-deb','--root-owner-group','-Zxz','--build','ui',str(p)],check=True)
deb,=p.glob('*.deb')
assert subprocess.check_output(['dpkg-deb','-f',str(deb),'Package']).strip()==b'evms-ui'
idx=subprocess.check_output(['dpkg-scanpackages','--multiversion','.'],cwd=p)
(p/'Packages').write_bytes(idx)
(p/'Packages.gz').write_bytes(gzip.compress(idx,mtime=0))
now=datetime.datetime.now(datetime.timezone.utc)
header=['Origin: EVMS','Label: EVMS','Suite: stable','Codename: evms','Architectures: amd64 all',
        'Date: '+email.utils.format_datetime(now,usegmt=True),
        'Valid-Until: '+email.utils.format_datetime(now+datetime.timedelta(days=45),usegmt=True),
        'SHA256:']
for name in ['Packages','Packages.gz']:
    data=(p/name).read_bytes()
    header.append(f' {hashlib.sha256(data).hexdigest()} {len(data)} {name}')
(p/'Release').write_text('\n'.join(header)+'\n')

# Sign a single UI payload. The desktop never installs a package as root.
import json, time, re
version=re.search(r'^Version: (.+)$',control,re.M)[1]
if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-[0-9]+',version):
    raise ValueError('Unexpected version format')
files={f.name:f.read_text(encoding='utf-8') for f in (ui/'usr/lib/evms-ui').iterdir()}
data=dict(schema=2,product='evms-ui',device=device,version=version,issued=int(time.time()),files=files)
(p/'payload.json').write_text(json.dumps(data,ensure_ascii=False,sort_keys=True),encoding='utf-8')


# Separate, explicitly administrator-installed system package. It is never contained
# in the auto-applied four-file UI payload. Future root code requires a new approval.
system=Path('system')
sysallowed={'DEBIAN/control','DEBIAN/postinst','DEBIAN/prerm','DEBIAN/postrm',
            'usr/lib/evms-system-automation/worker.py',
            'usr/lib/systemd/system/evms-system-automation.service',
            'usr/lib/systemd/system/evms-system-automation.timer'}
if any(f.is_symlink() for f in system.rglob('*')) or {str(f.relative_to(system)) for f in system.rglob('*') if f.is_file()}!=sysallowed:
    raise SystemExit('Unexpected system package contents')
for name in sysallowed:
    f=system/name
    f.chmod(0o755 if name in ('DEBIAN/postinst','DEBIAN/prerm','DEBIAN/postrm') else 0o644)
    if f.suffix=='.py':compile(f.read_bytes(),str(f),'exec')
    if f.parent.name=='DEBIAN' and f.name!='control':subprocess.run(['/bin/sh','-n',str(f)],check=True)
sysout=p/'system'
sysout.mkdir()
import os
system_env=dict(os.environ)
try:
    system_env['SOURCE_DATE_EPOCH']=subprocess.check_output(['git','log','-1','--pretty=%ct','--','system'],text=True).strip() or '0'
except subprocess.CalledProcessError:
    system_env['SOURCE_DATE_EPOCH']='0'
subprocess.run(['dpkg-deb','--root-owner-group','-Zxz','--build',str(system),str(sysout)],check=True,env=system_env)
sysdeb,=sysout.glob('*.deb')
assert subprocess.check_output(['dpkg-deb','-f',str(sysdeb),'Package'],text=True).strip()=='evms-system-automation'
sysversion=subprocess.check_output(['dpkg-deb','-f',str(sysdeb),'Version'],text=True).strip()
import base64
binary=sysdeb.read_bytes()
(p/'system-payload.json').write_text(json.dumps(dict(schema=2,product='evms-system-automation',device=device,version=sysversion,issued=int(time.time()),
    sha256=hashlib.sha256(binary).hexdigest(),deb=base64.b64encode(binary).decode('ascii')),sort_keys=True),encoding='utf-8')

# The root-owned updater is a separate, signed, manually installed bootstrap.
# It is never executed by the UI and is not included in its four-file payload.
source=Path('client/updates.py').read_text(encoding='utf-8')
if not re.search(r"^DEVICE="+repr(device)+r"$",source,re.M):
    raise ValueError('Updater and release device do not match')
compile(source,'updates.py','exec')
(p/'bootstrap-payload.json').write_text(json.dumps(dict(schema=1,product='evms-device-updater',
    device=device,issued=int(time.time()),sha256=hashlib.sha256(source.encode()).hexdigest(),source=source),
    sort_keys=True),encoding='utf-8')
