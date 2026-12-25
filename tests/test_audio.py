"""Audio helper tests: no real sound, system service, package or mixer changes."""
import sys,json
from pathlib import Path
from unittest.mock import patch,call
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui'))
import surface
pulse=[
  {'name':'auto_null','description':'Dummy Output','mute':False,'volume':{},'properties':{}},
  {'name':'alsa_output.pci-0000_00_1b.0.analog-stereo','description':'Built-in Audio Analog Stereo','mute':True,'volume':{'front-left':{'value_percent':'0%'},'front-right':{'value_percent':'22%'}},'properties':{},'ports':[{'name':'analog-output-speaker','availability':'unknown'},{'name':'analog-output-headphones','availability':'available'}]},
  {'name':'alsa_output.pci-0000_01_00.1.hdmi-stereo','description':'HDMI','mute':False,'volume':{'front-left':{'value_percent':'35%'}},'properties':{}}
]
rows=surface.audio_pulse_outputs(pulse,pulse[1]['name'])
assert len(rows)==2 and rows[0]['default'] and rows[0]['muted'] and rows[0]['volume']==22
assert rows[0]['speaker_port']=='analog-output-speaker' and 'speaker_port' not in rows[1]
wp='''Audio
 ├─ Devices:
 │      42. Built-in Audio [alsa]
 ├─ Sinks:
 │  *   45. Built-in Audio Analog Stereo [vol: 0.35 MUTED]
 │      46. HDMI [vol: 0.70]
 ├─ Sources:
 │      48. Microphone [vol: 1.00]
'''
assert surface.audio_wire_outputs(wp)==[
 dict(id='45',label='Built-in Audio Analog Stereo',default=True,muted=True,volume=35),
 dict(id='46',label='HDMI',default=False,muted=False,volume=70)]
with patch.object(surface,'audio_cmd',side_effect=[json.dumps(pulse),pulse[1]['name']]):
    assert surface.audio_snapshot()==('pactl',rows)
with patch.object(surface,'audio_snapshot',return_value=('pactl',rows)),patch.object(surface,'audio_cmd') as run:
    surface.audio_activate('pactl',rows[0]['id'])
    assert run.call_args_list==[call('pactl','set-default-sink',rows[0]['id']),call('pactl','set-sink-volume',rows[0]['id'],'35%'),call('pactl','set-sink-mute',rows[0]['id'],'0')]
with patch.object(surface,'audio_snapshot',return_value=('pactl',rows)),patch.object(surface,'audio_cmd') as run:
    assert surface.audio_activate_internal()==rows[0]['id']
    assert run.call_args_list[0]==call('pactl','set-sink-port',rows[0]['id'],'analog-output-speaker')
with patch.object(surface,'audio_snapshot',return_value=('pactl',[rows[1]])),patch.object(surface,'audio_cmd') as run:
    try:surface.audio_activate_internal();raise AssertionError('HDMI accepted as internal speaker')
    except ValueError:pass
    run.assert_not_called()
with patch.object(surface,'audio_snapshot',return_value=('wpctl',surface.audio_wire_outputs(wp))),patch.object(surface,'audio_cmd') as run:
    surface.audio_activate('wpctl','45')
    assert run.call_args_list==[call('wpctl','set-default','45'),call('wpctl','set-volume','45','35%'),call('wpctl','set-mute','45','0')]
    try:surface.audio_activate('wpctl','999');raise AssertionError('Unknown output accepted')
    except ValueError:pass
with patch.object(surface,'audio_services',return_value={'pipewire.service':'inactive','wireplumber.service':'inactive','pipewire-pulse.service':'inactive'}),patch.object(surface,'audio_cmd') as run:
    surface.audio_start_services()
    run.assert_called_once_with('systemctl','--user','start','pipewire.service','wireplumber.service','pipewire-pulse.service',timeout=12)
with patch.object(surface,'audio_services',return_value={'pulseaudio.service':'active','pipewire-pulse.service':'inactive'}),patch.object(surface,'audio_cmd') as run:
    surface.audio_start_services();run.assert_not_called()
with patch.object(surface,'audio_services',return_value={'pulseaudio.service':'inactive','pipewire-pulse.service':'inactive'}),patch.object(surface,'audio_cmd') as run:
    try:surface.audio_start_services();raise AssertionError('Conflicting audio stack changed')
    except ValueError:pass
    run.assert_not_called()
print('PASS: PulseAudio / PipeWire output selection, mute/volume, missing outputs, safe user service activation')
