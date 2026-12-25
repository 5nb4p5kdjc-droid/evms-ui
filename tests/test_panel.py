"""Regression: an absent Xfce panel after live EVMS refresh must never pop a dialog."""
import sys
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui'))
import surface,glass
from gi.repository import Gio,GLib
with patch.object(glass.Gio,'bus_get_sync') as connect,patch.object(surface.sp,'Popen') as launch:
    bus=connect.return_value
    bus.call_sync.side_effect=GLib.Error('The name org.xfce.Panel was not provided by any .service files')
    assert surface.panel_cmd(False) is False
    call=bus.call_sync.call_args.args
    assert call[:4]==('org.xfce.Panel','/org/xfce/Panel','org.xfce.Panel','Terminate')
    assert call[4].unpack()==(False,)
    assert call[6]==Gio.DBusCallFlags.NO_AUTO_START
    glass.restart()
    assert bus.call_sync.call_args.args[4].unpack()==(True,)
    launch.assert_not_called()
with patch.object(glass.Gio,'bus_get_sync') as connect,patch.object(surface.sp,'Popen') as launch:
    bus=connect.return_value
    bus.call_sync.return_value=GLib.Variant('(b)',(True,))
    assert surface.panel_cmd(True) is False
    launch.assert_not_called()
    bus.call_sync.return_value=GLib.Variant('(b)',(False,))
    assert surface.panel_cmd(True) is True
    launch.assert_called_once_with(['xfce4-panel'],stdout=surface.sp.DEVNULL,stderr=surface.sp.DEVNULL)
with patch.object(glass.Gio,'bus_get_sync',side_effect=GLib.Error('No session bus')),patch.object(surface.sp,'Popen') as launch:
    assert glass.panel_running() is None
    assert surface.panel_cmd(True) is False
    assert surface.panel_cmd(False) is False
    launch.assert_not_called()
# Exercise the exact reported failure against a fresh, real D-Bus with no panel.
if '--live-bus' in sys.argv:
    assert glass.panel_running() is False
    assert glass.panel_terminate(False) is False
    assert glass.panel_terminate(True) is False
print('PASS: absent panel, race/disconnect, silent restart, no duplicate panel start')

if '--live-bus' in sys.argv:
    import subprocess
    loop=GLib.MainLoop()
    signals=[]
    def received():
        signals.append(True)
        loop.quit()
        return False
    with patch.object(surface,'snip',received):
        app=surface.snip_listener()
        assert not app.get_is_remote()
        child=subprocess.Popen([sys.executable,'-IB','-c',"""
import sys
sys.path.insert(0,sys.argv[1])
import surface
app=surface.snip_listener()
assert app.get_is_remote()
app.activate()
app.get_dbus_connection().flush_sync(None)
""",sys.path[0]])
        GLib.timeout_add_seconds(8,loop.quit)
        loop.run()
        assert child.wait(timeout=5)==0 and signals==[True]
        print('PASS: shortcut reaches desktop through session bus')
