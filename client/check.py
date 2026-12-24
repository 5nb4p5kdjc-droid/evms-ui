"""Debian 13 UI release test under an unprivileged temporary account."""
import json, os, sys, tempfile, subprocess
from pathlib import Path
src=Path(__file__).resolve().parent
os.setgroups([])
os.setgid(65534)
os.setuid(65534)
sys.path.insert(0,str(src))
with tempfile.TemporaryDirectory() as tmp:
    os.environ['HOME']=tmp
    import updates as client
    assert client.HOME==Path(tmp)
    client.CACHE.mkdir(parents=True)
    client.PROFILE.mkdir(parents=True)
    if len(sys.argv)>1 and sys.argv[1]=='live':
        client.BASE='2.3.3-1'
        client.check()
        print(client.STATUS.read_text())
        assert 'Signatur geprüft' in client.STATUS.read_text() and client.resolve()[0]!=client.BASE
    else:
        env={k:Path(k+'.json').read_text() for k in ('payload','bundle')}
        data=client.verify(env)
        try:
            client.verify(dict(env,payload=env['payload']+' '))
        except subprocess.CalledProcessError:
            print('Modified release rejected')
        else: raise AssertionError('Modified release was accepted')
        client.BASE='2.3.3-1'
        client.install(data)
        version,where=client.resolve()
        assert version==data['version'] and where!=client.APP
        print('Installed and validated',version)
        try:client.install(dict(data,version='2.3.1-1'))
        except ValueError:pass
        else:raise AssertionError('Rollback not blocked')
        client.work('reset')
        assert client.PAUSE.exists() and client.resolve()[0]==client.BASE
        client.install(data)
        assert not client.ACTIVE.exists()
        print('Rollback blocked, recovery and pause verified')
