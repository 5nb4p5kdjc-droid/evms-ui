import os,runpy,tempfile,io,cairo,json,subprocess
from pathlib import Path
from unittest.mock import patch
with tempfile.TemporaryDirectory() as h:
    p=Path(h)/'.config/evms-desktop';p.mkdir(parents=True)
    os.environ.update(HOME=h,EVMS_SESSION='1',XDG_CONFIG_HOME=str(p))
    api=runpy.run_path(str(Path(__file__).resolve().parents[1]/'ui/usr/lib/evms-ui/evms-center'),run_name='test');Gtk=api['Gtk'];surface=api['surface']
    center=api['Center']();assert center.tabs.get_n_pages()==8;center.tabs.set_current_page(6)
    assert center.tabs.get_tab_label_text(center.tabs.get_nth_page(center.office_index))=='Office'
    with patch.object(surface,'office_command',return_value=None),patch.object(surface.GLib,'get_user_data_dir',return_value=str(Path(h)/'menu')),patch.object(surface.GLib,'get_user_special_dir',return_value=str(Path(h)/'Desktop')):
        center.refresh_office();assert center.note_button.get_sensitive() and not any(b.get_sensitive() for b in center.office_buttons)
        assert surface.office_shortcuts(True)==8 and surface.office_shortcuts(True)==0
        for f in (Path(h)/'Desktop').glob('*.desktop'):subprocess.run(['desktop-file-validate',str(f)],check=True)
    with patch.object(surface,'office_command',return_value='onlyoffice-desktopeditors'):
        center.refresh_office();assert all(b.get_sensitive() for b in center.office_buttons)
    assert center.tabs.get_tab_label_text(center.tabs.get_nth_page(center.software_index))=='Programme'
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
    island=api['Island']();island.advance(8,dict(troll=True,greetingSeconds=5),0);assert island.hit(island.width/2,island.height/2)==0
    with patch.object(Gtk,'MessageDialog') as d,patch.object(api['sp'],'Popen') as launch:
        d.return_value.run.return_value=Gtk.ResponseType.CANCEL;api['quick_action'](None);launch.assert_not_called();d.return_value.run.return_value=Gtk.ResponseType.YES;api['quick_action'](None);launch.assert_called_once_with(['xfce4-session-logout','--halt'])
    window.hide();center.hide();print('PASS: real GTK Office center, shortcut creation, note migration, hierarchy, persistent formatting, undo/redo, checklist, attachments, backup import, HTML export, notch confirmation')
