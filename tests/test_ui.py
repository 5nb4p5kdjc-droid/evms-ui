import os,runpy,tempfile,io,cairo,json,subprocess
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory() as h:
    p=Path(h)/'.config/evms-desktop';p.mkdir(parents=True)
    os.environ.update(HOME=h,EVMS_SESSION='1',XDG_CONFIG_HOME=str(p))
    api=runpy.run_path(str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui/evms-center'),run_name='test');Gtk=api['Gtk'];surface=api['surface']
    # A cold Office launch goes straight to the editor without importing GTK.
    binary=Path(h)/'onlyoffice-desktopeditors';binary.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n');binary.chmod(0o700)
    env=dict(os.environ,PATH=str(binary.parent)+':'+os.environ['PATH'])
    entry=Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui/evms-center'
    for kind,flag in [('writer','word'),('sheets','cell'),('slides','slide')]:
        result=subprocess.check_output(['/usr/bin/python3','-I',str(entry),'--office-launch',kind],env=env,text=True,timeout=5)
        assert result.strip()=='--new:'+flag
    assert api['libre_packages']('ii libreoffice-writer\nii onlyoffice-desktopeditors\nrc libreoffice-core:amd64\nii libobasis24.2-calc\nii libreofficefoo\nii --force-all')==['libobasis24.2-calc','libreoffice-core:amd64','libreoffice-writer']
    with patch.object(subprocess,'Popen') as launch,patch.object(Gtk,'MessageDialog') as dialog,patch.dict(api['remove_libre'].__globals__,libre_plan=lambda:[['/usr/bin/dpkg','--remove','libreoffice-writer']]):
        dialog.return_value.run.return_value=Gtk.ResponseType.CANCEL
        api['remove_libre']()
        launch.assert_not_called()
        dialog.return_value.run.return_value=Gtk.ResponseType.OK
        with patch.object(subprocess,'run',return_value=subprocess.CompletedProcess([],1,stderr='dependency')) as sim:
            api['remove_libre']()
            assert '--no-act' in sim.call_args.args[0]
            launch.assert_not_called()
    assert api['libre_dependencies']('Remv python3-uno [1]\nRemv xfce4\nRemv onlyoffice-desktopeditors',[])==['python3-uno']
    # Safe migration for machines that cannot wake from hardware suspend.
    names={'org.xfce.ScreenSaver','org.xfce.PowerManager'}
    stop=('xfce4-power-manager','/xfce4-power-manager/inactivity-on-ac','uint',0)
    button=('xfce4-power-manager','/xfce4-power-manager/power-button-action','uint',0)
    handle=('xfce4-power-manager','/xfce4-power-manager/logind-handle-power-key','bool',False)
    with patch.object(surface.os,'getuid',return_value=1000),patch.object(surface,'power_bus_names',return_value=names),patch.object(surface,'power_missing',return_value=[]),patch.object(surface,'power_can_suspend',return_value=True) as can_sleep,patch.object(surface,'power_button_guard',return_value=True),patch.object(surface,'power_setting') as setting,patch.object(surface.sp,'Popen') as spawn:
        result=surface.power_setup(True)
        assert 'eingeschaltet' in result and surface.POWER_DONE.exists()
        assert surface.POWER_MODE.read_text()=='display'
        calls=[call.args for call in setting.call_args_list]
        assert calls[:3]==[stop,button,handle]
        assert ('xfce4-screensaver','/saver/idle-activation/delay','int',60) in calls
        assert ('xfce4-screensaver','/lock/enabled','bool',True) in calls
        assert ('xfce4-screensaver','/lock/saver-activation/delay','int',0) in calls
        assert ('xfce4-power-manager','/xfce4-power-manager/dpms-enabled','bool',True) in calls
        assert calls[-1]==stop
        can_sleep.assert_not_called()
        setting.reset_mock()
        assert surface.power_setup()==result
        setting.assert_not_called()
        assert 'Nur sperren' in surface.power_setup(True,'lock')
        assert ('xfce4-power-manager','/xfce4-power-manager/dpms-enabled','bool',False) in [c.args for c in setting.call_args_list]
        assert setting.call_args.args==stop
        setting.reset_mock()
        assert 'Sperren und Standby' in surface.power_setup(True,'standby')
        assert setting.call_args.args==(*stop[:-1],60)
        assert surface.POWER_MODE.read_text()=='standby'
        with patch.object(surface,'power_can_suspend',return_value=False):
            assert 'Bildschirm aus' in surface.power_setup(True,'standby')
            assert setting.call_args.args==stop
        setting.reset_mock()
        with patch.object(surface,'power_missing',return_value=['xfce4-screensaver']):
            assert 'Noch nicht aktiviert' in surface.power_setup(True)
        assert [c.args for c in setting.call_args_list]==[stop,button,handle]
        setting.reset_mock()
        with patch.object(surface,'power_locker',return_value='other'):
            assert 'andere Bildschirmsperre' in surface.power_setup(True)
        assert [c.args for c in setting.call_args_list]==[stop,button,handle]
        setting.reset_mock()
        def fail_lock(channel,*args):
            if channel=='xfce4-screensaver':raise ValueError('Pflicht-Sperre nicht bestätigt')
        setting.side_effect=fail_lock
        assert 'nicht vollständig bestätigt' in surface.power_setup(True,'standby')
        assert setting.call_count==4 and setting.call_args.args[0]=='xfce4-screensaver'
        spawn.assert_not_called()
    surface.POWER_DONE.unlink(missing_ok=True)
    surface.POWER_MODE.unlink(missing_ok=True)
    # First start: a locker that cannot be confirmed must never enable suspend.
    with patch.object(surface.os,'getuid',return_value=1000),patch.object(surface,'power_bus_names',return_value=set()),patch.object(surface,'power_missing',return_value=[]),patch.object(surface,'power_locker',return_value='none'),patch.object(surface,'power_wait',return_value=False),patch.object(surface,'power_setting') as setting,patch.object(surface.sp,'Popen') as spawn:
        assert 'Standby wurde nicht aktiviert' in surface.power_setup(True,'standby')
        assert not surface.POWER_DONE.exists()
        assert [c.args for c in setting.call_args_list[:3]]==[stop,button,handle]
        assert all(call.args[0]=='xfce4-screensaver' for call in setting.call_args_list[3:])
        assert spawn.call_args.args[0]==['/usr/bin/xfce4-screensaver']
    print('PASS: safe screen-only profile, power key guard, optional suspend, lock-first, fallback, no unattended root')
    center=api['Center']();assert center.tabs.get_n_pages()==9;center.tabs.set_current_page(6)
    def tab_label(index):
        tab=center.tabs.get_tab_label(center.tabs.get_nth_page(index))
        image,label=tab.get_children()
        assert isinstance(image,Gtk.Image) and image.get_pixbuf().get_width()==26
        return label.get_text()
    # Exercise the actual printer window under Xvfb without contacting hardware.
    assert tab_label(8)=='Drucker'
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')):
        api['printer_launcher']()
        subprocess.run(['desktop-file-validate',str(Path(h)/'menu/applications/evms-printer.desktop')],check=True)
    envprint=api['scan_page'].__globals__
    with patch.object(api['PrintCenter'],'discover'):
        printerwin=api['PrintCenter']()
    assert not hasattr(printerwin,'copybtn') and not hasattr(printerwin,'count')
    assert [printerwin.stack.child_get_property(child,'title') for child in printerwin.stack.get_children()]==['Scannen','Drucken','Wartung']
    def immediate(msg,task,done):
        done(task())
        printerwin.buttons()
    printerwin.work=immediate
    printcalls=[]
    def device(*args,**kwargs):
        printcalls.append(args)
        if args[0]=='lpstat':return 'WLAN_Office'
        if args[:2]==('scanimage','-f'):return 'airscan:e0:Office\tWLAN Office'
        if args[0]=='scanimage':
            cairo.ImageSurface(cairo.FORMAT_RGB24,80,40).write_to_png(kwargs['out'])
            return ''
        assert args[0]=='lp'
        return 'WLAN_Office-1'
    with patch.dict(envprint,print_run=device):
        printerwin.discover()
        assert printerwin.scanbtn.get_sensitive()
        printerwin.scan()
        assert printerwin.unsaved and printerwin.savebtn.get_sensitive()
        assert not any(cmd[0]=='lp' for cmd in printcalls)
        printerwin.test()
        assert printcalls[-1][-1].endswith('test.pdf')
        for ext,header in [('pdf',b'%PDF'),('jpg',b'\xff\xd8'),('png',b'\x89PNG')]:
            target=Path(h)/('scan.'+ext)
            api['save_page'](printerwin.page,target)
            assert target.read_bytes().startswith(header)
        with patch.object(Gtk.MessageDialog,'run',return_value=Gtk.ResponseType.CANCEL):
            assert printerwin.closing()
            printerwin.install()
            assert printcalls[-1][0]=='lp'
    with patch.dict(envprint,print_run=lambda *a,**kw:''):
        printerwin.discover()
        assert not printerwin.scanbtn.get_sensitive()
    printerwin.destroy()
    assert api['printer_url']('ipp://192.168.10.11:631/ipp/print')=='http://192.168.10.11/'
    assert api['printer_url']('ipps://office.local:631/printer')=='https://office.local/'
    for uri in ('http://example.org','ipp://localhost','ipp://127.0.0.1','socket://user@192.168.1.1','file:///etc/hosts'):
        assert not api['printer_url'](uri)
    print('PASS: printer center, copies, scan preview, PDF, JPEG, PNG, status gating and setup cancellation')
    assert tab_label(center.office_index)=='Office'
    with patch.object(surface,'office_command',return_value=None),patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')),patch.object(surface.GLib,'get_user_special_dir',return_value=str(Path(h)/'Desktop')):
        center.refresh_office();assert center.note_button.get_sensitive() and not any(b.get_sensitive() for b in center.office_buttons)
        assert surface.office_shortcuts(True)==8 and surface.office_shortcuts(True)==0
        for f in (Path(h)/'Desktop').glob('*.desktop'):subprocess.run(['desktop-file-validate',str(f)],check=True)
    with patch.object(surface,'office_command',return_value='onlyoffice-desktopeditors'):
        center.refresh_office();assert all(b.get_sensitive() for b in center.office_buttons)
    assert tab_label(center.software_index)=='Programme'
    with patch.object(surface,'software_schedule') as schedule:
        center.toggle_software();assert surface.SOFTWARE_PAUSE.exists()
        center.toggle_software();assert not surface.SOFTWARE_PAUSE.exists();schedule.assert_called_once_with(True)
    with patch.object(surface,'software_verified_package',return_value=(Path(h)/'checked.deb','9.0')),patch.object(center,'dialog',return_value=False),patch.object(center,'launch') as launch:
        center.install_software('onlyoffice');launch.assert_not_called()
    with patch.object(surface,'software_verified_package',return_value=(Path(h)/'checked.deb','9.0')),patch.object(center,'dialog',return_value=True),patch.object(center,'launch') as launch:
        center.install_software('onlyoffice');launch.assert_called_once_with('gdebi-gtk',str(Path(h)/'checked.deb'))
    # Explicit, one-time system installation; downloaded UI does not start root code itself.
    with patch.object(surface,'system_installed',return_value=''),patch.object(surface,'system_package_ready',return_value=True),patch.object(center,'dialog',return_value=False),patch.object(center,'launch') as launch:
        center.setup_system();launch.assert_not_called()
    with patch.object(surface,'system_installed',return_value=''),patch.object(surface,'system_package_ready',return_value=True),patch.object(center,'dialog',return_value=True),patch.object(center,'launch') as launch:
        center.setup_system();launch.assert_called_once_with('gdebi-gtk',str(surface.SYSTEM_ROOT/'system.deb'))
    with patch.object(surface,'system_installed',return_value=''),patch.object(surface,'system_package_ready',return_value=False),patch.object(surface,'system_package_schedule') as schedule:
        center.setup_system();schedule.assert_called_once()
    with patch.object(surface,'system_installed',return_value='1.0.0-1'),patch.object(surface,'system_timer_active',return_value=True),patch.object(center,'dialog',return_value=True),patch.object(center,'launch') as launch:
        center.toggle_system();launch.assert_called_once_with('/usr/bin/pkexec','/usr/bin/systemctl','disable','--now',surface.SYSTEM_TIMER)
    with patch.object(surface,'system_installed',return_value='1.0.0-1'),patch.object(surface,'software_download') as download:
        surface.software_check(True);download.assert_not_called()
    # Old data survives migration. Rich text survives reload, attachments and backups round-trip.
    file=p/'test-notes.json';file.write_text(json.dumps([{'id':'legacy','title':'Alte Notiz','body':'Hallo Welt'}]));notes=api['NoteStore'](file);assert notes.get('legacy')['body']=='Hallo Welt'
    book=notes.add_book('Arbeit');sec=notes.add_section(book['id'],'Projekte');n=notes.add(sec['id']);n['title']='Planung';n['body']='Projekt starten';notes.save()
    window=api['NoteWindow'](notes);assert window.selected==n['id'];assert window.title_entry.get_text()=='Planung';assert window.book_combo.get_active_id()==book['id']
    window.buffer.select_range(window.buffer.get_iter_at_offset(0),window.buffer.get_iter_at_offset(7));window.format('bold');assert ['bold',0,7] in n['styles'];assert window.flush()
    window.buffer.begin_user_action();window.buffer.set_text('Teil 1');window.buffer.end_user_action();assert window.flush();window.history(False);assert n['body']=='Projekt starten';window.history(True);assert n['body']=='Teil 1';window.history(False);assert window.flush()
    window.buffer.place_cursor(window.buffer.get_start_iter());window.line_prefix('☐ ');assert n['body'].startswith('☐ ');window.line_prefix('☐ ');assert n['body'].startswith('☑ ')
    file2=Path(h)/'attachment.txt';file2.write_text('Anhang');notes.attach(n,file2);window.mark();assert window.flush();assert notes.assets.joinpath(n['attachments'][0]['file']).read_text()=='Anhang'
    backup=Path(h)/'backup.zip';notes.backup(backup);html=Path(h)/'page.html';notes.export_html(n,html);assert 'Planung' in html.read_text()
    restored=api['NoteStore'](p/'restored.json');restored.import_backup(backup);assert any(x['title']=='Planung' and x['body']==n['body'] for x in restored.items);assert any(x['title']=='Alte Notiz' for x in restored.items)
    reread=api['NoteStore'](file);assert reread.get(n['id'])['body']==n['body'];assert reread.get('legacy')['body']=='Hallo Welt'
    # Troll eyes are present at rest, including when login greeting is disabled.
    def notch_pixels(island,data):
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,366,66);island.render(cairo.Context(image),366,66,data);image.flush()
        pixels=bytes(image.get_data());bright=red=0
        for b,g,r,a in zip(pixels[0::4],pixels[1::4],pixels[2::4],pixels[3::4]):
            bright+=r>200 and g>200 and b>200 and a>200
            red+=r>170 and r>g*1.35 and r>b*1.35 and a>100
        return bright,red
    data=dict(troll=True,greetingSeconds=5,sleepAfter=120)
    island=api['Island']();island.advance(8,data,0)
    bright,red=notch_pixels(island,data);assert bright>20 and red==0
    # The exposed host area is neither a visible nor an input rectangle.
    image=cairo.ImageSurface(cairo.FORMAT_ARGB32,366,66)
    island.render(cairo.Context(image),366,66,data)
    region=surface.alpha_region(image)
    assert region.contains_point(183,5) and not region.contains_point(0,5)
    assert not region.contains_point(183,60)
    assert region.get_extents().width<366
    # Widgets can reach the edges, including previously reserved regions.
    assert surface.bound(-10,-10,100,100,[(0,0,1000,800)])==(0,0)
    assert surface.bound(999,799,100,100,[(0,0,1000,800)])==(900,700)
    assert surface.bound(-950,0,100,100,[(0,0,1000,800),(-1000,0,1000,800)])==(-950,0)
    below=surface.newwin();assert below.get_type_hint()==surface.Gdk.WindowTypeHint.NORMAL;below.destroy()
    overlay=surface.newwin(True,overlay=True);assert overlay.get_window_type()==Gtk.WindowType.POPUP;overlay.destroy()
    # A stationary cell stays identical while neighbouring digits fold.
    def clock_pixels(stamp,old,t,**opts):
        frame=cairo.ImageSurface(cairo.FORMAT_ARGB32,350,216)
        api['clock_face'](cairo.Context(frame),350,216,dict(_clockStamp=stamp,_clockPrevious=old,_clockProgress=t,**opts))
        frame.flush()
        return bytes(frame.get_data())
    a=clock_pixels('02:57','02:56',0)
    b=clock_pixels('02:57','02:56',1)
    assert a!=b and clock_pixels('02:57','02:56',.3,flip=False)==b
    for t in (.15,.45,.5,.75,.9):
        mid=clock_pixels('02:57','02:56',t)
        assert mid not in (a,b)
        assert all(mid[i:i+1050]==b[i:i+1050] for i in range(0,len(b),1400))
        assert any(clock_pixels('00:00','23:59',t))
    for width,height in [(800,600),(1920,1080),(3840,2160)]:
        rs=[(0,0,width,height)]
        for seconds in (True,False):
            opts,(cw,ch)=surface.clock_layout({},dict(seconds=seconds,showDate=True,dialHeight=520),rs)
            x,y=surface.position('clock',{},cw,ch,rs,88)
            assert x>=0 and y>=0 and x+cw<=width and y+ch<=height-80
    assert surface.position('clock',{'pos_clock':[50,150]},400,250,rs,88)==(50,150)
    clock_image=cairo.ImageSurface(cairo.FORMAT_ARGB32,400,150)
    api['paint'](cairo.Context(clock_image),400,150,0,dict(_clockStamp='12:31',_clockPrevious='12:30',_clockProgress=.5,clockSize=95),False,0,True)
    assert not surface.alpha_region(clock_image).is_empty()
    assert island.hit(island.width/2,island.height/2) is None
    island.point(183,18,366)
    for i in range(1,70):island.advance(8+i/60,data,0)
    assert island.open.x>.9
    bright,red=notch_pixels(island,data);assert bright>20 and red>20
    assert island.hit(*island.power_position())==0 and island.hit(40,island.height/2) is None
    for i,x,r in island.buttons():assert island.hit(x,island.height/2)==i
    helper=island.helper
    with patch.object(surface.time,'monotonic',return_value=100):
        helper.timer(5);assert helper.remaining()=='05:00'
    helper.timer(0);assert not helper.remaining()
    with patch.object(api['sp'],'Popen') as launch:
        helper.action(6,None,None);launch.assert_called_once_with(['xdg-open','https://chatgpt.com/'])
    note=surface.Tile('note',api['paint'])
    cal=surface.Tile('calendar',api['paint'])
    for tile in (note,cal):tile.update({},dict(note=True,calendar=True),[(0,0,1024,768)],(1,1),'')
    note.buf.set_text('Schöne Grüße! '*150)
    assert surface.read_note()=='Schöne Grüße! '*150
    os.utime(surface.NOTE,(1,1))
    helper.check();assert helper.old
    helper.decide(helper.old,1);assert not helper.old and surface.read_note()
    day=surface.datetime.date(2028,2,29)
    cal.agenda(day);cal.title.set_text('Kaffee');cal.when.set_text('25:30');cal.add_event()
    assert not surface.events()
    cal.when.set_text('08:15');cal.add_event()
    assert surface.events()==[['2028-02-29 08:15','Kaffee']]
    cal.agenda(day)
    import sys
    with patch.object(sys,'excepthook') as errors:
        while Gtk.events_pending():Gtk.main_iteration()
        if os.getenv('GITHUB_ACTIONS') or not errors.called:
            assert not errors.called,errors.call_args_list
            assert note.win.visible_shape and cal.win.visible_shape
        else:
            assert all('foreign struct converter' in str(call.args[1]) for call in errors.call_args_list)
            print('Local GTK cairo bridge unavailable, drawing checked in CI')
    assert cal.title.get_mapped() and note.view.get_mapped()
    button=Gtk.Button(label='×')
    cal.remove_event(button,surface.events()[0]);assert surface.events()
    cal.remove_event(button,surface.events()[0]);assert not surface.events()
    note.win.destroy();cal.win.destroy()
    island.leave()
    assert island.hit(*island.power_position()) is None
    for i in range(70,150):island.advance(8+i/60,data,0)
    assert island.open.x<.01 and notch_pixels(island,data)[0]>20 and notch_pixels(island,data)[1]==0
    for i in range(60):island.advance(200+i/60,data,190)
    assert island.sleep.x>.9 and notch_pixels(island,data)[0]>0
    quiet=api['Island']();quiet.advance(0,dict(troll=False),0)
    assert quiet.ready and notch_pixels(quiet,dict(troll=False))[0]>20
    # Build the real audio dialog without connecting to any audio device.
    with patch.object(surface,'audio_snapshot',return_value=('pactl',[dict(id='alsa_output.test',label='Test-Lautsprecher',default=True,muted=False,volume=35)])),patch.object(Gtk.Dialog,'run',return_value=Gtk.ResponseType.CLOSE):
        center.audio_settings()
    with patch.object(Gtk,'MessageDialog') as d,patch.object(api['sp'],'Popen') as launch:
        d.return_value.run.return_value=Gtk.ResponseType.CANCEL;api['quick_action'](None);launch.assert_not_called();d.return_value.run.return_value=Gtk.ResponseType.YES
        with patch.object(surface.GLib,'timeout_add') as schedule:
            api['quick_action'](None)
            launch.assert_not_called()
            schedule.call_args.args[1]()
            launch.assert_called_once_with(['xfce4-session-logout','--halt'])
    # The first click opens a menu, never a power operation.
    with patch.dict(helper.action.__globals__,power_menu=lambda w,e:menu_called.append((w,e))):
        menu_called=[]
        helper.action(0,None,None)
        assert menu_called==[(None,None)]
    with patch.object(Gtk.Menu,'popup_at_pointer') as show,patch.object(surface.GLib,'idle_add') as idle,patch.object(api['sp'],'Popen') as launch:
        menu=api['power_menu'](None,None)
        assert len(menu.get_children())==3
        assert [x.get_child().get_children()[1].get_text() for x in menu.get_children()]==['Sperren','Neustart','Herunterfahren']
        show.assert_called_once();launch.assert_not_called();idle.assert_not_called()
        menu.get_children()[0].activate();idle.assert_called_once()
        launch.assert_not_called()
        menu.destroy()
    # Native lock invocation and error handling; no custom authentication.
    with patch.object(surface,'power_bus_names',return_value={'org.xfce.ScreenSaver'}),patch.object(surface.GLib,'timeout_add') as schedule,patch.object(api['sp'],'Popen') as launch:
        assert api['lock_screen'](None)
        assert launch.call_args.args[0]==['/usr/bin/xfce4-screensaver-command','--lock']
        launch.return_value.poll.return_value=0
        assert schedule.call_args.args[1]()==False
    with patch.object(surface,'power_bus_names',return_value=set()),patch.dict(api['lock_screen'].__globals__,power_error=lambda *args:None),patch.object(api['sp'],'Popen') as launch:
        assert not api['lock_screen'](None)
        launch.assert_not_called()
    with patch.object(Gtk,'MessageDialog') as d,patch.object(api['sp'],'Popen') as launch:
        d.return_value.run.return_value=Gtk.ResponseType.CANCEL
        api['quick_action'](None,'restart');launch.assert_not_called()
        d.return_value.run.return_value=Gtk.ResponseType.YES
        api['quick_action'](None,'restart')
        launch.assert_called_once_with(['/usr/bin/xfce4-session-logout','--reboot'])
    print('PASS: power menu first-click safe, native lock, confirmed restart and shutdown')
    window.hide();center.hide();print('PASS: real GTK Office center, shortcut creation, note migration, hierarchy, persistent formatting, undo/redo, checklist, attachments, backup import, HTML export, notch confirmation')

    assert surface.selection((500,-4),(-2,300),400,240)==(0,0,400,240)
    with patch.object(surface,'capture_preview') as preview:
        capture=surface.Snip()
        capture.copy((180,175),(30,55))
        clip=Gtk.Clipboard.get(surface.Gdk.SELECTION_CLIPBOARD)
        assert clip.wait_for_image().get_width()==150
        assert preview.call_args.args[0].get_height()==120
        surface.Snip().close()
        assert surface.Snip.current is None and clip.wait_for_image().get_width()==150
    with patch.object(surface.sp,'check_output',side_effect=['/commands/custom/<Super><Shift>s','existing']),patch.object(surface.sp,'check_call') as change:
        assert 'belegt' in surface.snip_shortcut()
        change.assert_not_called()
    print('PASS: crop, cancel, clipboard and shortcut conflict')
    from unittest.mock import Mock
    from types import SimpleNamespace
    firefox=Mock()
    firefox.get_executable.return_value='/usr/bin/firefox-esr'
    pins={'4':('Internet',None,firefox)}
    tabs=[]
    for name in ('Firefox','firefox-esr','org.mozilla.firefox','Editor','Editor'):
        task=Mock()
        task.get_class_group_name.return_value=name
        task.get_class_instance_name.return_value=name
        task.get_name.return_value=name
        task.get_mini_icon.return_value=None
        tabs.append(task)
    items,targets=surface.dock_groups(['4'],pins,tabs,5)
    assert len(items)==2 and items[0][0]=='Firefox'
    assert targets['4']==tabs[:3] and items[1][2]==tabs[3:]
    dock=Mock()
    dock.monitor=(0,0,800,600)
    dock.screen.get_windows.return_value=tabs
    picker=surface.Switcher(dock,tabs[:3])
    assert dock.picker is picker
    picker.step(1)
    picker.close(True)
    dock.activate.assert_called_once_with(tabs[1],select=True)
    corner=surface.DesktopCorner(dock)
    event=SimpleNamespace(x=5,y=6,button=1,time=123,type=surface.Gdk.EventType.BUTTON_PRESS)
    dock.show_desktop=lambda:surface.Dock.show_desktop(dock)
    dock.screen.get_windows_stacked.return_value=tabs
    for i,task in enumerate(tabs):
        task.is_skip_tasklist.return_value=i==2
        task.is_minimized.return_value=i==3
        task.is_on_workspace.return_value=i!=4
        task.get_pid.return_value=0
    corner.press(None,event);corner.release(None,event)
    for i,task in enumerate(tabs):
        assert task.minimize.call_count==int(i<2)
        task.close.assert_not_called()
    corner.win.destroy()
    tabs[0].get_class_group_name.return_value='Navigator'
    tabs[0].get_class_instance_name.return_value='Navigator'
    tabs[0].get_class_group.return_value.get_id.return_value='firefox-esr'
    tabs[1].get_class_group_name.return_value='Mozilla Firefox ESR'
    tabs[1].get_class_instance_name.return_value='Navigator'
    tabs[2].get_class_group_name.return_value='Navigator'
    tabs[2].get_class_instance_name.return_value='Navigator'
    tabs[2].get_pid.return_value=12345
    tabs[2].is_skip_tasklist.return_value=False
    firefox.get_executable.return_value='env'
    firefox.get_commandline.return_value='env MOZ_ENABLE_WAYLAND=0 firefox-esr'
    with patch.object(os,'readlink',return_value='/usr/lib/firefox-esr/firefox-esr'):
        items,targets=surface.dock_groups(['4'],pins,tabs,5)
        assert len(items)==2 and targets['4']==tabs[:3]
        dock.press_at=(0,0);dock.held=None;dock.hit.return_value=0
        dock.items=items;dock.ids=['4'];dock.targets=targets
        dock.opening_until={}
        dock.picker=None
        dock.screen.get_windows.return_value=tabs
        event.x=25
        with patch.object(surface.GLib,'idle_add') as idle:
            surface.Dock.release(dock,None,event)
            idle.assert_called_once_with(dock.choose_windows,tabs[:3])
        dock.screen.get_windows.return_value=tabs[:1]
        dock.press_at=(0,0);dock.activate.reset_mock()
        surface.Dock.release(dock,None,event)
        dock.activate.assert_called_once_with(tabs[0])
        firefox.launch.assert_not_called()
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'isolated')):
        surface.snip_launcher()
        path=Path(h)/'isolated/applications/evms-snip.desktop'
        assert 'EVMS-Schere' in path.read_text()
        path.write_text('custom');surface.snip_launcher();assert path.read_text()=='custom'
    with patch.object(surface,'software_installed',return_value='1'),patch.object(center,'dialog',return_value=False) as confirm,patch.object(surface.sp,'Popen') as launch,patch.object(surface.GLib,'timeout_add'):
        center.remove_screenshooter();launch.assert_not_called()
        confirm.return_value=True;center.remove_screenshooter()
        launch.assert_called_once_with(['/usr/bin/pkexec','/usr/bin/dpkg','--remove','xfce4-screenshooter'],stdin=subprocess.DEVNULL)
    print('PASS: desktop minimization, Firefox instances and launcher, scoped removal')
    # Local dock customizations survive a remote order update and do not
    # permit remote layouts to supply launcher paths.
    old=surface.ORDER[::-1]
    assert surface.order(dict(order=old))==old
    assert surface.order(dict(dockPins=[],order=old))==[]
    assert surface.order(dict(dockPins=['app:../oops.desktop']))==['start']
    assert surface.pin_move(['3','5','6'],['5'],3)==['3','6','5']
    assert surface.pin_move(['3','5','6'],['5','5','7'],0)==['5','7','3','6']
    assert surface.dock_groups([],{},[],3)[0][0][0]=='App hinzufügen'
    for key,kind in surface.OFFICE_PINS.items():
        name,pix,app=surface.office_pin(kind)
        assert pix.get_width()==96 and app is None
        dock.ids=[key];dock.items=[(name,pix,app)]
        dock.press_at=(0,0)
        with patch.object(surface,'office_command',return_value='onlyoffice-desktopeditors'),patch.object(surface.sp,'Popen') as launch:
            surface.Dock.release(dock,None,event)
            launch.assert_called_once_with(['onlyoffice-desktopeditors','--new:'+{'5':'word','6':'cell','7':'slide'}[key]])
        dock.press_at=(0,0)
        with patch.object(surface,'office_command',return_value=None),patch.object(surface,'office_menu') as setup:
            surface.Dock.release(dock,None,event)
            setup.assert_called_once()
    link=Path(h)/'Desktop'/'My test.desktop'
    original='[Desktop Entry]\nType=Application\nName=Probe\nExec=/bin/true --demo-evms\nIcon=edit-cut\n'
    link.write_text(original);link.chmod(0o755)
    with patch.object(surface.Gio.AppInfo,'get_all',return_value=[]),patch.object(surface.sp,'Popen') as launch:
        custom=surface.drop_pin(link.as_uri(),{})
        assert surface.pin_valid(custom) and surface.app_item(custom)[0]=='Probe'
        launch.assert_not_called()
        surface.commit(dockPins=[custom,'5'],order=old)
        assert surface.order(surface.load())==[custom,'5']
        surface.commit(dockPins=['5'])
        assert surface.order(surface.load())==['5'] and link.read_text()==original
        link.write_text(original.replace('true','false'))
        assert surface.app_item(custom)[2] is None
        link.chmod(0o644)
        try:surface.drop_pin(link.as_uri(),{})
        except ValueError:pass
        else:raise AssertionError('Untrusted launcher accepted')
    with patch.object(surface,'BASE',Path(h)/'stock'),patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')):
        for key in surface.OFFICE_PINS:
            rel=f'xfce4/panel/launcher-{key}/{key}.desktop'
            for root in (surface.P,surface.BASE/'defaults'):
                target=root/rel
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text('Exec=xdg-open https://go.microsoft.com/fwlink')
        (surface.P/rel).write_text('custom')
        surface.migrate_panel_office()
        assert '--office-launch writer' in (surface.P/'xfce4/panel/launcher-5/5.desktop').read_text()
        assert (surface.P/rel).read_text()=='custom'
    print('PASS: Office dock launch, safe desktop drop, pin sorting, removal and Xfce migration')
    # Original settings-only glass icons; both sizes are real pixbufs.
    for category in api['SETTINGS_PALETTE']:
        for size in (26,30):
            pix=api['settings_icon'](category,size)
            assert pix.get_width()==size and pix.get_height()==size and pix.get_has_alpha()
    assert api['settings_action_icon']('Ton prüfen','System')=='Ton'
    # Folder overview preserves real files and separately stores favorites/recent.
    folder=Path(h)/'folder-demo';folder.mkdir();child=folder/'Fotos';child.mkdir()
    media=folder/'Probe.txt';media.write_text('unverändert')
    history=api['FolderHistory'](Path(h)/'places.json')
    assert history.favorite(str(child))
    history.recent(str(folder));history.recent(str(child))
    assert history.data['recent']==[str(child),str(folder)]
    assert api['FolderHistory'](history.path).data==history.data
    assert not history.favorite(str(child))
    monitor=Mock();monitor.get_mounts.return_value=[];monitor.get_volumes.return_value=[]
    filewin=api['FolderWindow'](history,monitor)
    assert filewin.rows_by_key['overview'].get_style_context().has_class('current')
    filewin.open_folder(str(folder))
    filewin.search.set_text('Fotos')
    assert not filewin.rows_by_key['overview'].get_style_context().has_class('current')
    assert filewin.groups[0].get_children()[0].get_child().terms=='fotos'
    assert filewin.path==str(folder) and media.read_text()=='unverändert'
    filewin.toggle_favorite();assert str(folder) in history.data['favorites']
    filewin.show_section('devices');assert filewin.path is None
    filewin.destroy();assert monitor.disconnect.call_count==5
    stock=b'[Desktop Entry]\nType=Application\nName=Dateien\nExec=thunar\nIcon=system-file-manager\n'
    migrated=surface.files_factory(stock)
    assert b'Name=Dateien' in migrated and b'Exec=/usr/bin/evms-center --files' in migrated and b'Icon=system-file-manager' in migrated
    with patch.object(surface,'BASE',Path(h)/'folder-stock'),patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'folder-menu')):
        rel='xfce4/panel/launcher-3/3.desktop'
        default=surface.BASE/'defaults'/rel;default.parent.mkdir(parents=True);default.write_bytes(stock)
        dest=surface.P/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(stock.replace(b'Name=Dateien',b'Name=Ordner System'))
        surface.migrate_panel_office();assert dest.read_bytes()==migrated
        dest.write_text('custom');surface.migrate_panel_office();assert dest.read_text()=='custom'
        entry=surface.file_launcher();assert '--files' in entry.read_text()
        entry.write_text('custom');surface.file_launcher();assert entry.read_text()=='custom'
    print('PASS: settings glass icons, folder overview, favorites/recent, safe native launcher migration')

    win=Gtk.Window()
    win.drag_dest_set(Gtk.DestDefaults.MOTION|Gtk.DestDefaults.HIGHLIGHT,[],surface.Gdk.DragAction.COPY)
    win.drag_dest_add_uri_targets()
    assert hasattr(win,'drag_get_data') and hasattr(win,'drag_dest_find_target')
    win.destroy()
    dock.ids=['start','4','7'];dock.geo=[(30,10,20),(90,10,20),(150,10,20)]
    dock.pins={}
    selection=Mock();selection.get_uris.return_value=[link.as_uri()]
    link.write_text(original);link.chmod(0o755)
    with patch.object(Gtk,'drag_finish') as finish,patch.object(surface.Gio.AppInfo,'get_all',return_value=[]):
        surface.Dock.drop_apps(dock,None,None,70,0,selection,0,1)
        dock.add_keys.assert_called_once_with([custom],1)
        finish.assert_called_once_with(None,True,False,1)
    assert link.read_text()==original
    print('PASS: GTK drag target and copy-only insertion')
    assert [surface.office_pin(k)[0] for k in ('writer','sheets','slides')]==['Schreiben','Tabelle','Präsentieren']
    with patch.object(surface.sp,'run') as command:
        surface.desktop_icons()
        assert [x.args[0][4] for x in command.call_args_list]==['/desktop-icons/file-icons/show-filesystem','/desktop-icons/file-icons/show-home']
        assert all(x.args[0][-1]=='false' for x in command.call_args_list)
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')),patch.object(surface.GLib,'get_user_special_dir',return_value=str(Path(h)/'Desktop')):
        doc=Path(h)/'Desktop/evms-office-writer.desktop'
        doc.write_text(doc.read_text().replace('Name=Schreiben','Name=EVMS Write'))
        custom=Path(h)/'Desktop/evms-office-slides.desktop'
        custom.write_text('custom')
        surface.office_shortcuts(True)
        assert 'Name=Schreiben' in doc.read_text() and os.access(doc,os.X_OK)
        assert custom.read_text()=='custom'
    print('PASS: German launcher names, existing shortcut update and two Xfce icon switches')
    # Native window decorations and GTK headerbar styling use distinct paths.
    Gtk.CssProvider().load_from_data(surface.FRAME_CSS.encode())
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'theme-test')),patch.object(surface.sp,'run') as config:
        css=p/'gtk-3.0/gtk.css'
        css.parent.mkdir(exist_ok=True)
        css.write_text('/* private */')
        surface.install_frames();surface.install_frames()
        assert css.read_text().startswith('/* private */') and css.read_text().count(surface.FRAME_CSS)==1
        args=[c.args[0] for c in config.call_args_list]
        assert any('/general/button_layout' in cmd and cmd[-1]=='O|HMC' for cmd in args)
        assert any('/general/double_click_action' in cmd and cmd[-1]=='maximize' for cmd in args)
        folder=Path(h)/'theme-test/themes'/surface.FRAME_NAME/'xfwm4'
        for part in ('hide','maximize','maximize-toggled','close'):
            for state in ('active','inactive','prelight','pressed'):
                file=folder/(part+'-'+state+'.xpm')
                assert file.is_file()
                assert file.read_text().splitlines()[2]=='"48 42 4 1",'
        assert '#e81123' in (folder/'close-prelight.xpm').read_text()
    from types import SimpleNamespace as NS
    from unittest.mock import Mock
    Gtk.CssProvider().load_from_data(surface.FRAME4_CSS.encode())
    css.write_text('/* private */\n'+surface.LEGACY_FRAME_CSS)
    surface.install_headerbars()
    assert css.read_text()=='/* private */\n'+surface.FRAME_CSS
    assert (p/'gtk-4.0/gtk.css').read_text().count(surface.FRAME4_CSS)==1
    for v in ('3','4'):
        assert (p/f'gtk-{v}.0/settings.ini').read_text().count('gtk-decoration-layout=menu:minimize,maximize,close')==1
    task=Mock()
    task.get_geometry.return_value=task.get_client_window_geometry.return_value=(20,30,500,320)
    task.get_window_type.return_value=1
    task.is_minimized.return_value=task.is_fullscreen.return_value=task.is_maximized.return_value=False
    task.get_xid.return_value=77
    task.get_actions.return_value=15
    wm=Mock()
    wm.Screen.get_default.return_value.get_active_window.return_value=task
    wm.Screen.get_default.return_value.get_windows_stacked.return_value=[task]
    wm.Screen.get_default.return_value.get_windows.return_value=[task]
    wm.WindowType=NS(NORMAL=1,DIALOG=2)
    wm.WindowActions=NS(MINIMIZE=1,MAXIMIZE=2,UNMAXIMIZE=4,CLOSE=8)
    with patch.object(surface.GLib,'timeout_add'):
        keys=surface.WindowKeys(NS(dock=None),wm)
    def reveal_keys(index):
        x=24+48*index
        with patch.object(surface.Gdk,'get_default_root_window') as root:
            root.return_value.get_device_position.return_value=(None,376+x,32,0)
            keys.poll();assert not keys.win.get_visible()
            keys.poll();assert keys.win.get_visible()
        event=NS(x=x,y=14,type=surface.Gdk.EventType.BUTTON_PRESS,button=1,time=123)
        keys.press(keys.win,event)
        return event
    for i,op in enumerate(('minimize','maximize','unmaximize','close')):
        task.is_maximized.return_value=i==2
        keys.release(keys.win,reveal_keys([0,1,1,2][i]))
        getattr(task,op).assert_called_once()
    event=reveal_keys(2)
    task.get_xid.return_value=78
    keys.release(keys.win,event)
    task.close.assert_called_once_with(123)
    task.get_actions.return_value=8
    assert keys.current()[1][-1]==(None,None,'close')
    task.is_fullscreen.return_value=True
    assert keys.current()[1] is None
    task.is_fullscreen.return_value=False
    task.get_client_window_geometry.return_value=(24,72,492,274)
    assert keys.current()[1] is None
    # Two independent browsers, without mouse motion or activation.
    def browser_mock(name,x,xid):
        b=Mock()
        b.get_geometry.return_value=b.get_client_window_geometry.return_value=(x,0,500,320)
        b.get_window_type.return_value=1
        b.is_minimized.return_value=b.is_fullscreen.return_value=b.is_maximized.return_value=False
        b.is_skip_tasklist.return_value=False
        b.is_visible_on_workspace.return_value=True
        b.get_class_group_name.return_value=name
        b.get_actions.return_value=15
        b.get_xid.return_value=xid
        return b
    left=browser_mock('Firefox-esr',0,10)
    right=browser_mock('Google-chrome',500,11)
    screen=wm.Screen.get_default.return_value
    screen.get_windows_stacked.return_value=[left,right]
    screen.get_active_window.return_value=right
    keys.invalidate();keys.poll()
    assert set(keys.bars)=={10,11} and all(b.win.get_visible() for b in keys.bars.values())
    assert keys.bars[10].win.target==(356,0,144,38)
    assert keys.bars[11].win.target==(856,0,144,34)
    bar=keys.bars[10]
    event=NS(x=20,y=18,type=surface.Gdk.EventType.BUTTON_PRESS,button=1,time=123)
    bar.press(bar.win,event);bar.release(bar.win,event)
    left.minimize.assert_called_once();right.minimize.assert_not_called()
    left.is_minimized.return_value=True
    keys.invalidate();keys.poll()
    assert set(keys.bars)=={11}
    blocker=browser_mock('other',500,13)
    screen.get_windows_stacked.return_value.append(blocker)
    keys.invalidate();keys.poll()
    assert not keys.bars
    # Repeated idle polls no longer rescan every browser window; a window
    # event or the one-second fallback must still restore correct controls.
    with patch.object(keys,'sync_browsers',wraps=keys.sync_browsers) as scans,patch.object(surface.time,'monotonic',return_value=100):
        keys.invalidate()
        for _ in range(10):keys.poll()
        assert scans.call_count==1
        keys.invalidate();keys.poll()
        assert scans.call_count==2
    # WM_CLASS fields can be missing or non-text; OnlyOffice may advertise
    # either its class group or its instance name.
    for group,instance,expected in [
        ('ONLYOFFICE',None,True), (None,'DesktopEditors',True),
        (Mock(),'onlyoffice-desktopeditors',True),
        ('Firefox-esr',Mock(),True), ('unrelated',Mock(),False),
        (None,None,False), (42,Mock(),False),
    ]:
        candidate=browser_mock(group,0,14)
        candidate.get_class_instance_name.return_value=instance
        screen.get_windows_stacked.return_value=[candidate]
        assert set(surface.browser_targets(screen,wm,1))==({14} if expected else set())
    print('PASS: browser and OnlyOffice controls, missing or non-text WM_CLASS, inactive monitor, minimize and occlusion')
    keys.win.destroy()
    print('PASS: custom title buttons, GTK migration, target changes, unsupported actions and fullscreen')
    tile=surface.Tile('clock',api['paint'])
    with patch.object(tile.win,'queue_draw') as paint,patch.object(surface.time,'strftime',return_value='02:57'):
        for i in range(60):tile.update(dict(clock=True),{},[(0,0,1920,1080)],(1,1),'')
        assert paint.call_count==1
        tile.update(dict(clock=True),dict(dialOpacity=77),[(0,0,1920,1080)],(1,1),'')
        assert paint.call_count==2
    tile.win.destroy()
    assert api['notch_delay'](quiet,30,0)>=200
    quiet.hover=True
    assert api['notch_delay'](quiet,30,0)==16
    with patch.dict(api['Helper'].check.__globals__,media=Mock()) as env:
        helper=api['Helper']()
        with patch.object(surface.time,'monotonic',return_value=10):
            for _ in range(10):
                helper.check();helper.detected(False)
        assert env['media'].call_count==1
        with patch.object(surface.time,'monotonic',return_value=16):helper.check()
        assert env['media'].call_count==2
    print('PASS: frame assets, GTK CSS, layout, idle redraw suppression, media polling budget and hover response')
    chrome=Mock()
    chrome.get_executable.return_value='/usr/bin/google-chrome-stable'
    chrome.get_commandline.return_value='/usr/bin/google-chrome-stable %U'
    other=Mock()
    other.get_executable.return_value='flatpak'
    other.get_commandline.return_value='flatpak run com.google.Chrome %U'
    cp='app:google-chrome.desktop'
    pins[cp]=('Chrome',None,chrome)
    pins['alt']=('Web',None,other)
    assert surface.unique_pins(['4',cp,'alt'],pins)==['4',cp]
    browsers=[]
    for cls in ('google-chrome','Google Chrome','com.google.Chrome','Chromium','firefox-esr'):
        win=Mock()
        win.get_class_group_name.return_value=cls
        win.is_skip_tasklist.return_value=False
        win.get_pid.return_value=0
        browsers.append(win)
    items,targets=surface.dock_groups([cp,'4'],pins,browsers,5)
    assert len(items)==3 and targets[cp]==browsers[:3] and targets['4']==browsers[4:]
    dock.items=items;dock.ids=[cp,'4'];dock.targets=targets
    dock.screen.get_windows.return_value=browsers
    dock.press_at=(0,0)
    with patch.object(surface.GLib,'idle_add') as idle:
        surface.Dock.release(dock,None,event)
        idle.assert_called_once_with(dock.choose_windows,browsers[:3])
    dock.screen.get_windows.return_value=browsers[:1]
    dock.press_at=(0,0);dock.activate.reset_mock()
    surface.Dock.release(dock,None,event)
    dock.activate.assert_called_once_with(browsers[0])
    chrome.launch.assert_not_called()
    dock.screen.get_windows.return_value=[]
    for _ in range(2):
        dock.press_at=(0,0)
        surface.Dock.release(dock,None,event)
    chrome.launch.assert_called_once()
    pending={}
    launch=Mock()
    with patch.object(surface.time,'monotonic',return_value=10):
        assert surface.launch_once(pending,'office-writer',launch)
        assert not surface.launch_once(pending,'office-writer',launch)
    with patch.object(surface.time,'monotonic',return_value=23):
        assert surface.launch_once(pending,'office-writer',launch)
    assert launch.call_count==2
    with patch.object(surface.sp,'Popen') as spawn:
        surface.software_schedule()
        cmd=spawn.call_args.args[0]
        if Path('/usr/bin/nice').exists():assert '/usr/bin/nice' in cmd
        if Path('/usr/bin/ionice').exists():assert '/usr/bin/ionice' in cmd
        surface.software_schedule(True)
        assert spawn.call_args.args[0]==['/usr/bin/evms-center','--software-check','--now']
    print('PASS: Chrome reuse, launch debounce, lower-priority background downloads and distinct groups')
    # Classic Office geometry, folded pages and document type changes within
    # a shared ONLYOFFICE window. Retain the paper when minimized.
    office_ids=list(surface.OFFICE_KEYS)
    pinmap={key:surface.office_pin(kind) for key,kind in surface.OFFICE_KEYS.items()}
    for key,kind in surface.OFFICE_KEYS.items():
        closed=surface.office_pin(kind)[1]
        opened=surface.office_pin(kind,True)[1]
        assert closed.get_pixels()!=opened.get_pixels()
        assert opened is surface.office_pin(kind,True)[1]
        pixels=closed.get_pixels()
        assert pixels[closed.get_rowstride()*6+6*4+3]==0
        assert pixels[closed.get_rowstride()*6+88*4+3]>200
    editor=Mock()
    editor.is_skip_tasklist.return_value=False
    editor.is_minimized.return_value=True
    editor.get_pid.return_value=789
    editor.get_class_group_name.return_value='DesktopEditors'
    editor.get_class_instance_name.return_value='ONLYOFFICE'
    for title,key in [('Plan.docx - ONLYOFFICE Desktop Editors','5'),('Tabelle1','6'),('Q4.xlsx','6'),('Präsentation1','7'),('Vortrag.pptx','7')]:
        editor.get_name.return_value=title
        items,targets=surface.dock_groups(office_ids,pinmap,[editor],6)
        assert len(items)==4 and targets[key]==[editor]
        for i,k in enumerate(office_ids):
            assert items[i][1] is surface.office_pin(surface.OFFICE_KEYS[k],k==key)[1]
    dock.items=items;dock.ids=office_ids;dock.targets=targets
    dock.press_at=(2,0);dock.hit.return_value=2;dock.activate.reset_mock()
    dock.screen.get_windows.return_value=[editor]
    with patch.object(surface,'office_launch') as launch:
        surface.Dock.release(dock,None,event)
        dock.activate.assert_called_once_with(editor)
        launch.assert_not_called()
    editor.get_class_group_name.return_value='Google-chrome'
    assert surface.task_key(editor)=='chrome'
    editor.get_class_group_name.return_value='EVMS-Note'
    editor.get_class_instance_name.return_value='evms-note'
    editor.get_name.return_value='EVMS Note'
    assert surface.dock_groups(office_ids,pinmap,[editor],6)[0][-1][1] is surface.office_pin('note',True)[1]
    assert surface.dock_groups(office_ids,pinmap,[],6)[0]==list(pinmap.values())
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')):
        link=Path(h)/'menu/applications/evms-office-note.desktop'
        link.write_text(link.read_text().replace('-classic.png','.png'))
        surface.office_shortcuts()
        assert 'note-classic.png' in link.read_text()
    print('PASS: closed and active Office artwork, shared window, restore and asset migration')
    with patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')),patch.object(surface.GLib,'get_user_special_dir',return_value=str(Path(h)/'Desktop255')):
        folder=Path(h)/'Desktop255'
        surface.office_shortcuts(True)
        marker=p/'.manual-desktop'
        marker.unlink()
        surface.retire_auto_links()
        assert len(list((p/'desktop-backup-255').glob('*.desktop')))==4 and not list(folder.iterdir())
        surface.office_shortcuts()
        assert not list(folder.iterdir())
        surface.office_shortcuts(True,'writer')
        surface.retire_auto_links()
        assert [x.name for x in folder.iterdir()]==['evms-office-writer.desktop']
        surface.office_shortcuts(True)
        marker.unlink()
        (folder/'evms-office-writer.desktop').write_text('custom')
        surface.retire_auto_links()
        assert len(list(folder.iterdir()))==4
        assert surface.order({})==['start']
        assert surface.order(dict(order=['4','start']))==['4','start']
        print('PASS: manual desktop selection, stock backup and custom file protection')
    chrome=p/'google-chrome'
    prefs=chrome/'Default/Preferences'
    prefs.parent.mkdir(parents=True)
    prefs.write_text('{"browser":{"other":3,"custom_chrome_frame":true},"x":"ä"}')
    lock=chrome/'SingletonLock'
    lock.symlink_to('host-123')
    ff=Path(h)/'.mozilla/firefox'
    profile=ff/'abc.default-esr'
    profile.mkdir(parents=True)
    (ff/'profiles.ini').write_text('[Install123]\nDefault=abc.default-esr\n[Profile0]\nIsRelative=1\nPath=abc.default-esr\n')
    js=profile/'prefs.js'
    js.write_bytes(b'user_pref("other", 1);\nuser_pref("browser.tabs.inTitlebar", 1);\n')
    busy=profile/'lock'
    busy.symlink_to('host-123')
    assert surface.browser_frames() and json.loads(prefs.read_text())['browser']['custom_chrome_frame'] and b'inTitlebar", 1' in js.read_bytes()
    busy.unlink();lock.unlink()
    assert not surface.browser_frames()
    assert js.read_bytes()==b'user_pref("other", 1);\nuser_pref("browser.tabs.inTitlebar", 0);\n'
    assert json.loads(prefs.read_text())=={'browser':{'other':3,'custom_chrome_frame':False},'x':'ä'}
    prefs.write_text('{"browser":{"custom_chrome_frame":true}}')
    surface.browser_frames()
    assert json.loads(prefs.read_text())['browser']['custom_chrome_frame']
    print('PASS: native title preference migration, locked profiles, manual override')
    note=surface.Tile('note',api['paint'])
    old_note=surface.read_note()
    note.pages.create()
    key,w=next(iter(note.pages.windows.items()))
    parts=w.get_child().get_children()
    heading,important=parts[0].get_children()
    heading.set_text('Besprechung');important.set_active(True)
    parts[1].get_child().get_buffer().set_text('Erster Punkt')
    w.destroy()
    assert (key,'★ Besprechung') in list(note.pages.rows())
    row=next(b for b in note.view.get_children() if b.get_label()=='★ Besprechung')
    row.clicked()
    assert key in note.pages.windows
    assert note.pages.read(key)==dict(title='Besprechung',important=True,body='Erster Punkt')
    note.pages.windows[key].destroy()
    assert surface.read_note()==old_note
    note.win.destroy()
    timer=surface.ClockTools(tile)
    timer.show()
    with patch.object(surface.time,'monotonic',return_value=10):timer.toggle()
    with patch.object(surface.time,'monotonic',return_value=12.5):timer.toggle()
    assert timer.elapsed==2.5
    timer.reset();timer.win.destroy()
    assert timer.elapsed==0 and timer.win is None
    island.helper.detected(False)
    assert [i for i,*_ in island.buttons()]==[5,6]
    island.helper.detected(True)
    assert [i for i,*_ in island.buttons()]==[2,3,4,5,6]
    view=NS(monitor=(0,0,1024,768))
    surface.launcher(view)
    assert view.launcher_window.get_visible()
    header=view.launcher_window.get_child().get_children()[0]
    reveal=next(child for child in header.get_children() if isinstance(child,Gtk.Revealer))
    assert not reveal.get_reveal_child()
    lens=next(child for child in header.get_children() if child.get_tooltip_text())
    handle=next(child for child in header.get_children() if child.get_name()=='evms-programme-griff')
    assert handle.get_visible()
    drag=Mock()
    assert surface.move_programmes(drag,NS(button=1,type=surface.Gdk.EventType.BUTTON_PRESS,x_root=400,y_root=135,time=42))
    drag.begin_move_drag.assert_called_once_with(1,400,135,42)
    assert not surface.move_programmes(drag,NS(button=3))
    lens.clicked()
    assert reveal.get_child().get_name()=='evms-programme-suche'
    assert reveal.get_reveal_child()
    reveal.get_child().set_text('test')
    lens.clicked()
    assert not reveal.get_reveal_child() and not reveal.get_child().get_text()
    surface.launcher(view)
    assert not view.launcher_window
    item=Mock()
    item.is_minimized.return_value=False
    item.is_active.return_value=True
    surface.Dock.activate(dock,item)
    item.minimize.assert_called_once()
    item.is_minimized.return_value=True
    surface.Dock.activate(dock,item)
    item.unminimize.assert_called_once()
    item.activate.assert_called_once()
    screen=Mock()
    screen.get_windows.return_value=screen.get_windows_stacked.return_value=[item]
    d=NS(screen=screen,monitor=(0,0,1024,768),picker=None,show_desktop=Mock(return_value=[item]))
    corner=surface.DesktopCorner(d)
    corner.update(True)
    item.unminimize.reset_mock()
    corner.peek();corner.leave()
    item.unminimize.assert_called_once()
    item.unminimize.reset_mock()
    corner.peek()
    e=NS(button=1,type=surface.Gdk.EventType.BUTTON_PRESS,x=4,y=4)
    corner.press(None,e);corner.release(None,e);corner.leave()
    item.unminimize.assert_not_called()
    corner.win.destroy()
    item.get_geometry.return_value=(1024,0,1200,900)
    item.is_minimized.return_value=False
    item.is_maximized.return_value=True
    assert not surface.covers_monitor(screen,d.monitor)
    assert surface.covers_monitor(screen,item.get_geometry())
    assert surface.split_bounds((1024,0,1200,900),2)==(1824,0,400,900)
    assert surface.split_bounds((1024,0,1200,900),1)==(1024,0,600,900)
    with patch.object(surface.GLib,'timeout_add'):
        snap=surface.Snap(d,NS(WindowMoveResizeMask=int,WindowGravity=NS(STATIC=10)))
    d.win=NS(get_scale_factor=lambda:1)
    item.is_fullscreen.return_value=item.is_maximized.return_value=False
    snap.place(item,d.monitor,1)
    item.set_geometry.assert_called_once_with(10,15,0,0,512,768)
    snap.place(item,d.monitor,0)
    item.set_fullscreen.assert_called_once_with(True)
    rect=(-1024,30,1024,768)
    assert [surface.snap_target(rect,x,35) for x in (-654,-512,-370)]==[1,0,2]
    assert surface.snap_target(rect,-512,220) is None
    assert surface.snap_target(rect,-900,30) is None
    canvas=cairo.ImageSurface(cairo.FORMAT_ARGB32,446,120)
    surface.snap_glass(cairo.Context(canvas),142,0)
    assert bytes(canvas.get_data()[:4])==bytes(4)
    testdock=object.__new__(surface.Dock)
    testdock.monitor=rect
    testdock.back=testdock.win=Mock(target=(-912,632,800,166))
    testdock.front=Mock()
    testdock.press_at=testdock.picker=testdock.shape=None
    testdock.gap=16
    testdock.edge_blocked=False
    testdock.edge(-940,786,False)
    assert testdock.win is testdock.front
    testdock.edge(-940,797,False)
    assert testdock.win is testdock.front
    testdock.edge(-940,630,False)
    testdock.edge(-512,797,True)
    assert testdock.win is testdock.back
    testdock.edge(-512,797,False)
    testdock.edge(-512,754,False)
    assert testdock.win is testdock.front
    testdock.dismiss()
    testdock.edge(-512,797,False)
    assert testdock.win is testdock.back
    testdock.edge(-512,630,False)
    testdock.edge(-512,797,False)
    assert testdock.win is testdock.front
    testdock.edge(-512,630,False)
    assert testdock.win is testdock.back
    print('PASS: quick pages, stopwatch, conditional media, launcher, toggle, desktop peek, monitor split')

    # Exercise the new GTK entry points with an isolated home, no live location query.
    cal=surface.Tile("calendar",api["paint"])
    day=surface.datetime.date(2028,2,29)
    with patch.object(surface,'EVENTS',Path(h)/'calendar-test.json'):
        sample=surface.appointment('Probe','29.02.2028','09:00','10:00','Ort','Notiz')
        surface.save_events([sample])
        assert surface.events()==[sample[:2]]
        assert surface.event_rows()==[sample]
        cal.open_sheet(day)
        assert cal.sheet.win.get_visible()
        rows=cal.sheet.win.get_child().get_children()
        assert rows[0].get_children()[0].get_text()=='Termine'
        assert [b.get_label() for b in rows[-1].get_children() if isinstance(b,Gtk.Button)][-2:]==['Schließen','Speichern']
        cal.sheet.win.destroy()
        assert cal.sheet is None
    cal.win.destroy()
    assert surface.folder_icon('folder-download',52).get_width()==52
    gallery=surface.settings_gallery()
    assert gallery.get_name()=='evms-launch' and not gallery.get_decorated()
    assert gallery.get_app_paintable() and not gallery.get_skip_taskbar_hint()
    top=gallery.get_child().get_children()[0]
    reveal=next(child for child in top.get_children() if isinstance(child,Gtk.Revealer))
    lens=next(child for child in top.get_children() if child.get_tooltip_text())
    lens.clicked()
    assert reveal.get_reveal_child() and reveal.get_child().get_placeholder_text()=='Einstellungen suchen'
    assert any(child.get_name()=='evms-programme-griff' for child in top.get_children())
    lens.clicked()
    assert not reveal.get_reveal_child()
    strip=next(c for c in top.get_children() if isinstance(c,Gtk.Box))
    assert [b.get_name() for b in strip.get_children()]==['evms-key-hide','evms-key-maximize','evms-key-close']
    gallery.destroy()
    print('PASS: calendar details and settings gallery')

    for v,old,new in [('3.0',surface.PREVIOUS_FRAME3,surface.FRAME_CSS),('4.0',surface.PREVIOUS_FRAME4,surface.FRAME4_CSS)]:
        path=surface.P/('gtk-'+v)/'gtk.css'
        prefix='/* personal */\n.xfce4-panel { padding: 2px; }\n'
        path.write_text(prefix+old)
        surface.install_headerbars();surface.install_headerbars()
        assert path.read_text()==prefix+new
    print('PASS: glass CSS migration, launcher search and move gesture')
