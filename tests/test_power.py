"""Real, isolated Xfconf readback; never lock, sleep or change host settings."""
import os,sys,subprocess
from pathlib import Path
assert os.environ.get('DBUS_SESSION_BUS_ADDRESS'), 'Use dbus-run-session'
# The test runner sets temporary HOME and XDG dirs before launching D-Bus,
# so even broker-activated xfconfd cannot access user settings.
assert os.environ.get('EVMS_POWER_TEST')=='1'
assert Path(os.environ['XDG_CONFIG_HOME']).parent==Path(os.environ['HOME'])
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui'))
import surface
checks=[
    ('xfce4-screensaver','/saver/idle-activation/delay','int',60),
    ('xfce4-screensaver','/lock/enabled','bool',True),
    ('xfce4-screensaver','/lock/saver-activation/delay','int',0),
    ('xfce4-power-manager','/xfce4-power-manager/inactivity-sleep-mode-on-ac','uint',1),
    ('xfce4-power-manager','/xfce4-power-manager/inactivity-on-ac','uint',60),
    ('xfce4-power-manager','/xfce4-power-manager/lock-screen-suspend-hibernate','bool',True),
    ('xfce4-power-manager','/xfce4-power-manager/blank-on-ac','int',60),
    ('xfce4-power-manager','/xfce4-power-manager/dpms-on-ac-off','uint',60),
    ('xfce4-power-manager','/xfce4-power-manager/power-button-action','uint',0),
    ('xfce4-power-manager','/xfce4-power-manager/logind-handle-power-key','bool',False),
    ('xfce4-power-manager','/xfce4-power-manager/dpms-enabled','bool',True)]
for channel,key,kind,value in checks:
    surface.power_setting(channel,key,kind,value)
    read=subprocess.check_output(['/usr/bin/xfconf-query','-c',channel,'-p',key],text=True).strip()
    assert read==(str(value).lower() if isinstance(value,bool) else str(value)),(key,read)
    surface.power_setting(channel,key,kind,value) # repeat safely
surface.power_setting(*checks[4][:-1],0)
assert subprocess.check_output(['/usr/bin/xfconf-query','-c','xfce4-power-manager','-p','/xfce4-power-manager/inactivity-on-ac'],text=True).strip()=='0'
print('PASS: real isolated Xfconf D-Bus settings, readback, repeat and no-suspend fallback')
