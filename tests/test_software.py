"""Offline checks for the software delivery path; optional real signed APT fixture in CI."""
import os,sys,subprocess as sp,tempfile,hashlib,json,gzip,datetime,email.utils,shutil
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui'))
with tempfile.TemporaryDirectory() as h:
    os.environ['HOME']=h
    import surface
    root=Path(h);key='onlyoffice';spec=surface.SOFTWARE[key]
    arch=sp.check_output(['dpkg','--print-architecture'],text=True).strip()
    package=spec['package']
    source=root/'fixture';(source/'DEBIAN').mkdir(parents=True)
    (source/'DEBIAN/control').write_text(f'Package: {package}\nVersion: 9.0\nArchitecture: {arch}\nMaintainer: Test <test@example.invalid>\nDescription: Empty test package\n')
    deb=root/'fixture.deb'
    sp.run(['dpkg-deb','--build',str(source),str(deb)],check=True,stdout=sp.DEVNULL)
    receipt=dict(version='9.0',architecture=arch,sha256=surface.software_hash(deb),size=deb.stat().st_size)
    # Authenticity and exact package/architecture/version/size checks.
    folder=surface.software_dir(key);folder.mkdir(parents=True)
    shutil.copyfile(deb,folder/'package.deb')
    (folder/'receipt.json').write_text(json.dumps(receipt))
    with patch.object(surface,'software_installed',return_value=''):
        assert surface.software_verified_package(key)==(folder/'package.deb','9.0')
        data=deb.read_bytes();(folder/'package.deb').write_bytes(data[:-1]+bytes([data[-1]^1]))
        try:surface.software_verified_package(key);raise AssertionError('Modified package accepted')
        except ValueError:pass
    shutil.copyfile(deb,folder/'package.deb')
    with patch.object(surface,'software_installed',return_value='9.1'):
        try:surface.software_verified_package(key);raise AssertionError('Downgrade accepted')
        except ValueError:pass
    # No subprocess or remote request when paused; no elevated commands in the worker.
    surface.SOFTWARE_PAUSE.touch()
    with patch.object(surface,'software_key') as fetch:
        surface.software_download(key,True);fetch.assert_not_called()
    surface.SOFTWARE_PAUSE.unlink()
    configroot=root/'config';configroot.mkdir()
    env=surface.software_apt_config(configroot,spec,configroot/'test.gpg',arch)
    dump=sp.check_output(['apt-config','dump'],env=env,text=True)
    assert 'APT::Get::AllowUnauthenticated "false";' in dump
    assert 'Acquire::AllowInsecureRepositories "false";' in dump
    assert 'Dir::Etc::parts "'+str(configroot/'empty')+'";' in dump
    assert 'Dir::State::status "'+str(configroot/'status')+'";' in dump
    assert 'Dir::Etc::sourcelist "'+str(configroot/'source.sources')+'";' in dump
    assert 'APT::Update::Post-Invoke' not in dump
    with patch.object(surface.sp,'check_output',side_effect=[f'  Candidate: 9.0\n',f'Package: {package}\nVersion: 9.0\nArchitecture: {arch}\nSize: {receipt["size"]}\nSHA256: {receipt["sha256"]}\n']):
        assert surface.software_candidate(env,package,arch)==receipt
    with patch.object(surface.sp,'check_output',side_effect=['  Candidate: 9.0\n',f'Package: {package}\nVersion: 9.0\nArchitecture: {arch}\n']):
        try:surface.software_candidate(env,package,arch);raise AssertionError('Missing SHA256 accepted')
        except ValueError:pass
    if '--signed-fixture' in sys.argv:
        # A genuine, ephemeral key and file:// APT repository, not a mock signature.
        repo=root/'archive';pool=repo/'pool';pool.mkdir(parents=True)
        index=repo/'dists/stable/main'/f'binary-{arch}';index.mkdir(parents=True)
        shutil.copyfile(deb,pool/'fixture.deb')
        packages=sp.check_output(['dpkg-scanpackages','pool'],cwd=repo)
        (index/'Packages').write_bytes(packages)
        (index/'Packages.gz').write_bytes(gzip.compress(packages))
        release=repo/'dists/stable/Release'
        now=datetime.datetime.now(datetime.timezone.utc)
        release.write_text(f'Suite: stable\nCodename: stable\nArchitectures: {arch}\nComponents: main\nDate: {email.utils.format_datetime(now,usegmt=True)}\nSHA256:\n'+''.join(f' {surface.software_hash(f)} {f.stat().st_size} {f.relative_to(release.parent)}\n' for f in index.iterdir()))
        gnupg=root/'signing';gnupg.mkdir(mode=0o700)
        gpg=['gpg','--batch','--homedir',str(gnupg)]
        sp.run(gpg+['--pinentry-mode','loopback','--passphrase','','--quick-generate-key','EVMS fixture <test@example.invalid>','rsa3072','sign','1d'],check=True)
        pub=root/'fixture.gpg';pub.write_bytes(sp.check_output(gpg+['--export']))
        sp.run(gpg+['--pinentry-mode','loopback','--passphrase','','--clearsign','--output',str(release.parent/'InRelease'),str(release)],check=True)
        isolated=root/'authorized';isolated.mkdir()
        local_spec=dict(spec,url=repo.as_uri(),suite='stable')
        signed_env=surface.software_apt_config(isolated,local_spec,pub,arch)
        sp.run(['apt-get','update'],env=signed_env,check=True)
        assert surface.software_candidate(signed_env,package,arch)==receipt
        sp.run(['apt-get','download',package+'=9.0'],env=signed_env,cwd=isolated/'download',check=True)
        downloaded,=(isolated/'download').glob('*.deb')
        assert surface.software_hash(downloaded)==receipt['sha256']
        downloaded.unlink();(pool/'fixture.deb').write_bytes(deb.read_bytes()+b'invalid')
        assert sp.run(['apt-get','download',package+'=9.0'],env=signed_env,cwd=isolated/'download').returncode!=0
        # Removing the signature MUST fail when checking a fresh package index.
        (release.parent/'InRelease').unlink()
        unsigned=root/'unauthorized';unsigned.mkdir()
        unsigned_env=surface.software_apt_config(unsigned,local_spec,pub,arch)
        assert sp.run(['apt-get','update'],env=unsigned_env).returncode!=0
    print('PASS: isolated APT, authenticated metadata, package hash, architecture, downgrade and pause checks')
