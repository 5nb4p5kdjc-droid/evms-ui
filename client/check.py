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
    assert client.DEVICE==sys.argv[1]
    client.CACHE.mkdir(parents=True)
    client.PROFILE.mkdir(parents=True)
    env={k:Path(k+'.json').read_text() for k in ('payload','bundle')}
    data=client.verify(env)
    try:client.verify(dict(env,payload=env['payload']+' '))
    except subprocess.CalledProcessError:print('PASS: modified bytes rejected')
    else:raise AssertionError('Modified release was accepted')
    other='mac-mini' if client.DEVICE=='acer' else 'acer'
    identity=client.IDENTITY
    client.IDENTITY=identity.replace('/'+client.DEVICE,'/'+other)
    try:
        try:client.verify(env)
        except subprocess.CalledProcessError:print('PASS: other device certificate rejected')
        else:raise AssertionError('Other device certificate accepted')
    finally:client.IDENTITY=identity
    wrong={k:Path('wrong-'+k+'.json').read_text() for k in ('payload','bundle')}
    try:client.verify(wrong)
    except ValueError:print('PASS: valid signature with wrong signed device rejected')
    else:raise AssertionError('Wrong device payload accepted')
    client.install(data)
    version,where=client.resolve()
    assert version==data['version'] and where!=client.APP
    print('PASS: installed and validated',version,client.DEVICE)
    client.work('reset')
    assert client.PAUSE.exists() and client.resolve()[0]==client.BASE
    client.install(data)
    assert not client.ACTIVE.exists()
    client.PAUSE.unlink()
    try:client.install(dict(data,version='2.3.1-1'))
    except ValueError:print('PASS: rollback rejected even after reset')
    else:raise AssertionError('Rollback accepted')
    client.install(data)
    assert client.resolve()[0]==data['version']
    print('PASS: recovery and pause verified')
