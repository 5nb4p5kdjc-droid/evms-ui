"""Offline regression tests for device-bound update selection and validation."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import types
from pathlib import Path
from unittest.mock import patch

SOURCE=Path(__file__).resolve().parents[1]/'client/updates.py'
spec=importlib.util.spec_from_file_location('updates',SOURCE)
u=importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
OTHER='mac-mini' if u.DEVICE=='acer' else 'acer'

class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.home=tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        home=Path(self.home.name)
        profile=home/'.config/evms-desktop'
        cache=home/'.local/share/evms-ui/devices'/u.DEVICE
        profile.mkdir(parents=True)
        cache.mkdir(parents=True)
        patcher=patch.multiple(u,HOME=home,PROFILE=profile,CACHE=cache,ACTIVE=cache/'current.json',
            HIGHEST=cache/'accepted.json',PAUSE=profile/'.program-pause',STATUS=profile/'status')
        patcher.start()
        self.addCleanup(patcher.stop)
        local=patch.object(u,'local',return_value=(u.BASE,u.APP))
        local.start()
        self.addCleanup(local.stop)
        self.data=dict(schema=2,product='evms-ui',device=u.DEVICE,version='2.8.3-1',
            issued=int(time.time()),files={name:'print("fixture")\n' for name in u.FILES})

    def envelope(self,**changes):
        return {'payload':json.dumps(dict(self.data,**changes)),'bundle':'fixture'}

    def test_identity_url_and_cache(self):
        self.assertTrue(u.IDENTITY.endswith('@refs/heads/devices/'+u.DEVICE))
        self.assertTrue(u.UPDATE_URL.endswith('/updates-'+u.DEVICE+'/update.json'))
        self.assertEqual(u.CACHE.name,u.DEVICE)
        original=u.CACHE.parent.parent/'current.json'
        original.write_text('shared')
        u.install(self.data)
        self.assertEqual(original.read_text(),'shared')
        self.assertEqual(u.resolve()[0],self.data['version'])

    def test_signature_is_mandatory(self):
        with patch.object(u.subprocess,'run',side_effect=subprocess.CalledProcessError(1,'cosign')) as verify:
            with self.assertRaises(subprocess.CalledProcessError):u.verify(self.envelope())
        args=verify.call_args.args[0]
        self.assertEqual(args[args.index('--certificate-identity')+1],u.IDENTITY)
        self.assertEqual(args[args.index('--certificate-oidc-issuer')+1],u.ISSUER)
        self.assertNotIn('--insecure-ignore-tlog',args)
        self.assertFalse(u.ACTIVE.exists())

    def test_device_signed_payload(self):
        with patch.object(u.subprocess,'run') as sig:
            self.assertEqual(u.verify(self.envelope()),self.data)
            sig.assert_called_once()
            for change in (dict(device=OTHER),dict(schema=1),dict(issued=0),
                           dict(files={'evil.py':'pass'}),dict(version='2.8.3'),dict(product='other')):
                with self.subTest(change=change),self.assertRaises(ValueError):u.verify(self.envelope(**change))
        with self.assertRaises(ValueError):u.install(dict(self.data,device=OTHER))
        self.assertFalse(u.ACTIVE.exists())

    def test_check_has_no_shared_fallback(self):
        info={'id':1510708887,'owner':{'id':373318680},'full_name':u.REPO}
        with patch.object(u,'get',side_effect=[info,self.envelope()]) as get,patch.object(u.subprocess,'run'):
            u.check()
        self.assertEqual(get.call_args_list[1].args[0],u.UPDATE_URL)
        self.assertEqual(get.call_count,2)
        with patch.object(u,'get',side_effect=[info,OSError('offline')]) as get:
            u.check()
        self.assertEqual(get.call_count,2)
        self.assertEqual(u.resolve()[0],self.data['version'])
        with patch.object(u,'get',return_value=dict(info,id=0)) as get:
            u.check()
        self.assertEqual(get.call_count,1)

    def test_pause_reset_rollback_and_reused_version(self):
        u.install(self.data)
        before=u.ACTIVE.read_bytes()
        u.PAUSE.write_text('1')
        with patch.object(u,'get') as get:u.check()
        get.assert_not_called()
        u.install(dict(self.data,version='3.0.0-1'))
        self.assertEqual(u.ACTIVE.read_bytes(),before)
        u.work('reset')
        self.assertFalse(u.ACTIVE.exists())
        self.assertTrue(u.PAUSE.exists())
        u.PAUSE.unlink()
        with self.assertRaises(ValueError):u.install(dict(self.data,version='2.8.2-1'))
        modified=dict(self.data,files=dict(self.data['files'],**{'channel.py':'pass'}))
        with self.assertRaises(ValueError):u.install(modified)
        u.install(self.data)
        self.assertEqual(u.resolve()[0],self.data['version'])

    def test_wrong_device_or_damaged_cache_never_executes(self):
        u.install(self.data)
        meta=json.loads(u.ACTIVE.read_text())
        meta['device']=OTHER
        u.ACTIVE.write_text(json.dumps(meta))
        self.assertEqual(u.resolve()[0],u.BASE)
        meta['device']=u.DEVICE
        u.ACTIVE.write_text(json.dumps(meta))
        (u.CACHE/meta['dir']/'channel.py').write_text('pass')
        self.assertEqual(u.resolve()[0],u.BASE)

class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location('enroll',SOURCE.parent/'enroll-device.py')
        self.e=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.e)

    def test_device_vendor_is_explicit_and_unknown_stops(self):
        for vendor,device in [('Acer','acer'),('Apple Inc.','mac-mini'),('Apple Computer, Inc.','mac-mini')]:
            self.assertEqual(self.e.device_from_vendor(vendor),device)
        for vendor in ('','ASUS','Unknown'):
            with self.assertRaises(ValueError):self.e.device_from_vendor(vendor)

    def test_bootstrap_scope_and_checksum(self):
        source=SOURCE.read_text()
        payload=dict(schema=1,product='evms-device-updater',device=u.DEVICE,issued=int(time.time()),
                     sha256=u.sha(source.encode()),source=source)
        with tempfile.TemporaryDirectory() as d,patch.object(self.e.subprocess,'run') as sig:
            folder=Path(d)
            def env(**changes):return dict(bundle='fixture',payload=json.dumps(dict(payload,**changes)))
            self.assertEqual(self.e.verify_bootstrap(env(),u.DEVICE,folder),source.encode())
            self.assertIn(u.IDENTITY,sig.call_args.args[0])
            for change in (dict(device=OTHER),dict(sha256='0'*64),dict(issued=0),dict(product='other')):
                with self.assertRaises(ValueError):self.e.verify_bootstrap(env(**change),u.DEVICE,folder)
            other_source=source.replace("DEVICE="+repr(u.DEVICE),"DEVICE="+repr(OTHER))
            with self.assertRaises(ValueError):
                self.e.verify_bootstrap(env(source=other_source,sha256=u.sha(other_source.encode())),u.DEVICE,folder)
        with tempfile.TemporaryDirectory() as d,patch.object(self.e.subprocess,'run',side_effect=subprocess.CalledProcessError(1,'cosign')):
            with self.assertRaises(subprocess.CalledProcessError):self.e.verify_bootstrap(env(),u.DEVICE,Path(d))

    def test_shared_design_is_disabled_in_device_session(self):
        with tempfile.TemporaryDirectory() as d:
            profile=Path(d)
            glass=types.SimpleNamespace(PROFILE=profile,FAIL=(OSError,ValueError))
            gi=types.ModuleType('gi')
            gir=types.ModuleType('gi.repository');gir.GLib=types.SimpleNamespace()
            spec=importlib.util.spec_from_file_location('channel',SOURCE.parents[1]/'ui/usr/lib/evms-ui/channel.py')
            channel=importlib.util.module_from_spec(spec)
            with patch.dict(sys.modules,{'glass':glass,'gi':gi,'gi.repository':gir}):
                spec.loader.exec_module(channel)
            with patch.dict(os.environ,{'EVMS_DEVICE':u.DEVICE}),patch.object(channel,'get') as get:
                channel.enroll()
                channel.enable()
                channel.update(None,None,None,None)
                channel.timer(None,None,None,None)
                get.assert_not_called()
                self.assertFalse(channel.ENABLED.exists())

if __name__=='__main__':unittest.main(verbosity=2)
