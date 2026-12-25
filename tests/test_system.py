"""Test fixed root worker without running it as root or changing system packages."""
import sys, tempfile, subprocess as sp, json, shutil, gzip, hashlib, datetime, email.utils, importlib.util
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/'system/usr/lib/evms-system-automation/worker.py'
spec=importlib.util.spec_from_file_location('system_worker',p)
worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
arch=sp.check_output(['dpkg','--print-architecture'],text=True).strip()
with tempfile.TemporaryDirectory() as h:
    root=Path(h);source=root/'fixture';(source/'DEBIAN').mkdir(parents=True)
    (source/'DEBIAN/control').write_text(f'Package: {worker.PACKAGE}\nVersion: 9.0\nArchitecture: {arch}\nMaintainer: Test <test@example.invalid>\nDescription: Empty test package\n')
    deb=root/'fixture.deb'
    sp.run(['dpkg-deb','--build',str(source),str(deb)],check=True,stdout=sp.DEVNULL)
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    receipt=dict(version='9.0',architecture=arch,sha256=digest(deb),size=deb.stat().st_size)
    worker.verify(deb,receipt)
    with patch.object(worker,'installed',return_value='9.1'),patch.object(worker,'run') as command,patch.object(worker,'verify'):
        worker.install(deb,receipt);command.assert_not_called()
    with patch.object(worker,'installed',return_value='8.0'),patch.object(worker,'run') as command,patch.object(worker,'verify'):
        worker.install(deb,receipt)
        assert len(command.call_args_list)==2
        update,install=[x.args for x in command.call_args_list]
        assert update[-1]=='update'
        assert install[-2:]==('install',str(deb))
        assert '--no-remove' in install and 'APT::Get::AllowUnauthenticated=false' in install
        assert 'APT::Get::allow-Downgrades=false' in install
        assert 'APT::Get::allow-Change-Held-Packages=false' in install
        assert not any('upgrade'==arg for arg in install)
    modified=root/'modified.deb';modified.write_bytes(deb.read_bytes()+b'invalid')
    try:worker.verify(modified,receipt);raise AssertionError('Modified package accepted')
    except ValueError:pass
    with patch.object(worker,'output',side_effect=['Candidate: 9.0',f'Package: {worker.PACKAGE}\nVersion: 9.0\nArchitecture: {arch}\nSize: {receipt["size"]}\nSHA256: {receipt["sha256"]}']):
        assert worker.candidate({},arch)==receipt
    with patch.object(worker,'output',side_effect=['Candidate: 9.0',f'Package: wrong-package\nVersion: 9.0\nArchitecture: {arch}\nSize: {receipt["size"]}\nSHA256: {receipt["sha256"]}']):
        try:worker.candidate({},arch);raise AssertionError('Wrong package accepted')
        except ValueError:pass
    configroot=root/'config';configroot.mkdir()
    env=worker.isolated_apt(configroot,root/'vendor.gpg',arch)
    dump=sp.check_output(['apt-config','dump'],env=env,text=True)
    assert 'Dir::Etc::parts "'+str(configroot/'empty')+'";' in dump
    assert 'APT::Get::AllowUnauthenticated "false";' in dump
    assert 'APT::Update::Post-Invoke' not in dump
    assert 'https://download.onlyoffice.com/repo/debian' in (configroot/'source.sources').read_text()
    assert not {'PYTHONPATH','SUDO_USER','LD_PRELOAD','http_proxy'}.intersection(env)
    if '--signed-fixture' in sys.argv:
        repo=root/'archive';pool=repo/'pool';pool.mkdir(parents=True)
        index=repo/'dists/stable/main'/f'binary-{arch}';index.mkdir(parents=True)
        shutil.copyfile(deb,pool/'fixture.deb')
        packages=sp.check_output(['dpkg-scanpackages','pool'],cwd=repo)
        (index/'Packages').write_bytes(packages)
        (index/'Packages.gz').write_bytes(gzip.compress(packages))
        release=repo/'dists/stable/Release'
        now=datetime.datetime.now(datetime.timezone.utc)
        release.write_text(f'Suite: stable\nCodename: stable\nArchitectures: {arch}\nComponents: main\nDate: {email.utils.format_datetime(now,usegmt=True)}\nSHA256:\n'+''.join(f' {digest(f)} {f.stat().st_size} {f.relative_to(release.parent)}\n' for f in index.iterdir()))
        gnupg=root/'signing';gnupg.mkdir(mode=0o700)
        gpg=['gpg','--batch','--homedir',str(gnupg)]
        sp.run(gpg+['--pinentry-mode','loopback','--passphrase','','--quick-generate-key','EVMS system fixture <test@example.invalid>','rsa3072','sign','1d'],check=True)
        pub=root/'fixture.gpg';pub.write_bytes(sp.check_output(gpg+['--export']))
        sp.run(gpg+['--pinentry-mode','loopback','--passphrase','','--clearsign','--output',str(release.parent/'InRelease'),str(release)],check=True)
        isolated=root/'authorized';isolated.mkdir()
        signed_env=worker.isolated_apt(isolated,pub,arch,repo.as_uri(),'stable')
        worker.run('/usr/bin/apt-get','update',env=signed_env)
        assert worker.candidate(signed_env,arch)==receipt
        worker.run('/usr/bin/apt-get','download',worker.PACKAGE+'=9.0',env=signed_env,cwd=isolated/'download')
        downloaded,=(isolated/'download').glob('*.deb');worker.verify(downloaded,receipt)
        downloaded.unlink();(pool/'fixture.deb').write_bytes(deb.read_bytes()+b'invalid')
        assert sp.run(['apt-get','download',worker.PACKAGE+'=9.0'],env=signed_env,cwd=isolated/'download').returncode!=0
        (release.parent/'InRelease').unlink()
        unsigned=root/'unauthorized';unsigned.mkdir()
        unsigned_env=worker.isolated_apt(unsigned,pub,arch,repo.as_uri(),'stable')
        assert sp.run(['apt-get','update'],env=unsigned_env).returncode!=0
print('PASS: fixed root package identity, isolated signed APT, no downgrade/removal, no user environment')
