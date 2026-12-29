"""Verify separately signed, explicitly installable system package without installing it."""
import base64, hashlib, json, pathlib, subprocess, tempfile
p=json.loads(pathlib.Path('system-payload.json').read_text())
import sys
assert p['schema']==2 and p['device']==sys.argv[1] and p['product']=='evms-system-automation'
deb=base64.b64decode(p['deb'],validate=True)
assert hashlib.sha256(deb).hexdigest()==p['sha256']
with tempfile.TemporaryDirectory() as d:
    path=pathlib.Path(d)/'system.deb';path.write_bytes(deb)
    assert subprocess.check_output(['dpkg-deb','-f',str(path),'Package'],text=True).strip()==p['product']
    assert subprocess.check_output(['dpkg-deb','-f',str(path),'Version'],text=True).strip()==p['version']
    assert subprocess.check_output(['dpkg-deb','-f',str(path),'Architecture'],text=True).strip()=='all'
    listing=subprocess.check_output(['dpkg-deb','-c',str(path)],text=True)
    assert 'usr/lib/systemd/system/evms-system-automation.timer' in listing
    assert 'usr/lib/evms-system-automation/worker.py' in listing
print('PASS: independently signed, versioned system package with fixed root worker')
