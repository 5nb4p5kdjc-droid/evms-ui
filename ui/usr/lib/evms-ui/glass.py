#!/usr/bin/python3
"""Schwebendes Dock für EVMS Desktop 2.2 auf Debian 13 / Xfce."""
import os, json, math, tempfile, subprocess, time, fcntl
from pathlib import Path
import cairo, gi
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
from gi.repository import Gtk, Gdk, GLib, Gio

PROFILE = Path.home()/".config/evms-desktop"
ROOT = PROFILE/"glass-dock"
CSS = PROFILE/"gtk-3.0/gtk.css"
BACKUP = ROOT/"vorher.json"
START = "/* EVMS GLASS DOCK 1 */"
STOP = "/* ENDE EVMS GLASS DOCK 1 */"
KEY = "/panels/panel-1/"
GAPS = [10,16,22]
TONES = ["Graphit","Kristall","Eisblau"]
FAIL = (RuntimeError, ValueError, OSError, subprocess.SubprocessError, GLib.Error, cairo.Error)

def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as t:
        t.write(data if isinstance(data,bytes) else data.encode())
    os.replace(t.name,path)

def prop(key,value=None):
    cmd=["xfconf-query","-c","xfce4-panel","-p",KEY+key]
    if value is not None: cmd+=["-s",str(value)]
    return subprocess.check_output(cmd,text=True,stderr=subprocess.STDOUT,timeout=5).strip()

PANEL_NAME="org.xfce.Panel"
def panel_running():
    """True/False for a reachable session bus; None if it is unavailable."""
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        return bus.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","NameHasOwner",
            GLib.Variant("(s)",(PANEL_NAME,)),GLib.VariantType.new("(b)"),Gio.DBusCallFlags.NONE,1200,None).unpack()[0]
    except GLib.Error:return None

def panel_terminate(restart=False):
    """No graphical xfce4-panel --quit/--restart command: a missing panel is normal."""
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        bus.call_sync(PANEL_NAME,"/org/xfce/Panel",PANEL_NAME,"Terminate",
            GLib.Variant("(b)",(bool(restart),)),None,Gio.DBusCallFlags.NO_AUTO_START,1200,None)
        return True
    except GLib.Error:
        # The panel may already be stopped, especially during a live EVMS update.
        # It can also disappear between the ownership check and this call.
        return False

def restart():
    panel_terminate(True)
    
def check():
    if os.getuid()==0 or os.getenv("EVMS_SESSION")!="1" or os.getenv("XDG_CONFIG_HOME")!=str(PROFILE):
        raise RuntimeError("Öffne das Terminal in deiner EVMS-Sitzung und starte die Datei ohne sudo.")
    if not CSS.is_file() or CSS.is_symlink():
        raise RuntimeError("Die EVMS-Stildatei wurde nicht gefunden.")
    if not prop("position").startswith("p=10;"):
        raise RuntimeError("Die Leiste 1 ist nicht unten mittig verankert. Ihre Position bleibt unverändert.")
    if not Gdk.Screen.get_default().is_composited():
        raise RuntimeError("Für durchsichtiges Glas bitte zuerst das Compositing in Xfce einschalten.")

def outline(c,x,y,w,h,r):
    c.new_path()
    for cx,cy,a in ((x+w-r,y+r,-1),(x+w-r,y+h-r,0),(x+r,y+h-r,1),(x+r,y+r,2)):
        c.arc(cx,cy,r,a*math.pi/2,(a+1)*math.pi/2)
    c.close_path()

def glass(width,gap,tone):
    # Die drei Streifen lassen die Leiste mit der Zahl der Fenster wachsen.
    H=60+gap
    surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,H)
    c=cairo.Context(surf)
    x,y,w,h,r=5,4,width-10,56,21
    for i in range(10,0,-1):
        outline(c,x-i*.48,y+3-i*.32,w+i*.96,h+i*.64,r+i*.48)
        c.set_source_rgba(.015,.021,.048,.026)
        c.fill()
    outline(c,x+.5,y+.5,w-1,h-1,r)
    base=cairo.LinearGradient(0,y,0,y+h)
    colors=[
        [(68,73,86,.88),(34,38,51,.84),(21,24,33,.88),(40,43,54,.85)],
        [(94,102,120,.58),(58,67,86,.53),(32,38,54,.59),(73,84,108,.56)],
        [(59,95,132,.83),(28,58,98,.78),(15,39,75,.86),(35,65,108,.78)]]
    for pos,(red,green,blue,a) in zip((0,.24,.84,1),colors[tone]):
        base.add_color_stop_rgba(pos,red/255,green/255,blue/255,a)
    c.set_source(base)
    c.fill_preserve()
    rim=cairo.LinearGradient(0,y,0,y+h)
    for pos,a in [(0,.75),(.21,.36),(.65,.20),(1,.42)]:
        rim.add_color_stop_rgba(pos,.97,.99,1,a)
    c.set_source(rim)
    c.set_line_width(1)
    c.stroke()
    outline(c,x+2,y+2,w-4,h-4,r-1)
    highlight=cairo.LinearGradient(0,y,0,y+17)
    highlight.add_color_stop_rgba(0,1,1,1,.14)
    highlight.add_color_stop_rgba(1,1,1,1,0)
    c.set_source(highlight)
    c.fill()
    return surf

def style(gap,tone,zoom):
    if gap not in GAPS or tone not in range(3): raise ValueError("Unbekannter Dock-Stil.")
    H=60+gap
    image=glass(96,gap,tone)
    urls=[]
    for part,offset,sz in [('links',0,36),('rechts',60,36),('mitte',36,24)]:
        tile=cairo.ImageSurface(cairo.FORMAT_ARGB32,sz,H)
        c=cairo.Context(tile)
        c.set_source_surface(image,-offset,0)
        c.paint()
        target=ROOT/f"{part}-{gap}-{tone}.png"
        tile.write_to_png(str(target))
        urls.append('url("'+target.as_uri()+'")')
    # Ein verankerter Streifen erhält die Platzreservierung für maximierte Fenster.
    rules=f"""{START}
.xfce4-panel.background {{
  border: none;
  border-radius: 0;
  box-shadow: none;
  background-color: transparent;
  background-image: {', '.join(urls)};
  background-size: 36px 100%, 36px 100%, calc(100% - 72px) 100%;
  background-position: left center, right center, center center;
  background-repeat: no-repeat;
}}
.xfce4-panel.background button {{
  margin: 6px 4px {gap+2}px;
  padding: 0;
  border: none;
  border-radius: 16px;
  background: transparent;
  box-shadow: none;
  transition: background-color 155ms ease-out, box-shadow 155ms ease-out;
}}
.xfce4-panel.background button:checked {{
  background-color: rgba(215,232,255,.10);
  box-shadow: inset 0 -2px rgba(212,236,255,.85);
}}
.xfce4-panel.background button:hover {{
  background-color: rgba(255,255,255,.14);
  box-shadow: inset 0 1px rgba(255,255,255,.32), inset 0 0 0 1px rgba(255,255,255,.14);
}}
.xfce4-panel.background button image {{
  -gtk-icon-transform: scale(1);
  transition: -gtk-icon-transform 165ms ease-out;
}}
.xfce4-panel.background button:hover image {{
  -gtk-icon-transform: translateY(-3px) scale({1.27 if zoom else 1});
}}
.xfce4-panel.background button:active image {{
  -gtk-icon-transform: scale(.96);
}}
{STOP}"""
    Gtk.CssProvider().load_from_data(rules.encode())
    return rules

def unstyle(css):
    if START not in css and STOP not in css: return css
    if css.count(START)!=1 or css.count(STOP)!=1 or css.index(START)>css.index(STOP):
        raise RuntimeError("Der Dock-Abschnitt in gtk.css wurde verändert. Keine automatische Änderung.")
    before,rest=css.split(START)
    return before.removesuffix("\n")+rest.split(STOP)[1].removeprefix("\n")

def state():
    return dict(css=CSS.read_bytes().decode(),size=int(prop("size")))

def setstate(d):
    if not 16<=int(d["size"])<=256: raise ValueError("Unbekannte Leistengröße.")
    write(CSS,d["css"])
    prop("size",int(d["size"]))
    restart()

def change(gap,tone,zoom,confirm):
    old=state()
    plain=unstyle(old["css"])
    if gap:
        if not BACKUP.exists():
            if START in old["css"]: raise RuntimeError("Sicherung fehlt. Der Dock-Stil bleibt unverändert.")
            write(BACKUP,json.dumps(old))
        new=dict(css=plain+"\n"+style(gap,tone,zoom)+"\n",size=60+gap)
    else:
        if not BACKUP.is_file(): raise RuntimeError("Es gibt noch keine gespeicherte Änderung.")
        new=dict(css=plain,size=json.loads(BACKUP.read_text())["size"])
    keep=False
    try:
        setstate(new)
        keep=not gap or confirm()
    finally:
        if not keep:
            setstate(old)
    if keep and not gap: BACKUP.unlink(missing_ok=True)
    if not keep and START not in old["css"]: BACKUP.unlink(missing_ok=True)
    return keep


