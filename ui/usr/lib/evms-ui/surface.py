"""EVMS 2.3. Desktop components for the private EVMS X11 session."""
import os, json, calendar, math, time, subprocess as sp, shutil, datetime, traceback
from pathlib import Path
import cairo, gi, io, functools
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
gi.require_version("GdkPixbuf","2.0")
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf, Gio
import channel, glass
P=channel.P
BASE=Path('/usr/share/evms')
LAYOUT=P/'widgets-23.json'
NOTE=P/'notiz.txt'
NAMES={'clock':'Große Uhr','calendar':'Kalender','storage':'Speicherplatz','note':'Notizzettel'}
DAYS=['Montag','Dienstag','Mittwoch','Donnerstag','Freitag','Samstag','Sonntag']
MONTHS='Januar Februar März April Mai Juni Juli August September Oktober November Dezember'.split()
ORDER=['start']+[str(i) for i in range(3,13)]
def load():
    try:
        d=json.loads(LAYOUT.read_text())
        if isinstance(d,dict): return d
    except (ValueError,OSError): pass
    return {}
def commit(**options):
    channel.merge_layout(**options)
def enabled(d,key):
    return d.get(key,key!='note') is True
def nowake(age,idle,data):
    # No idle debt from firmware, login, greeting or a previous session.
    return min(max(0,age-data.get('greetingSeconds',5)-2),max(0,idle))
def clamp(n,lo,hi): return max(lo,min(n,hi))
def rects():
    ds=Gdk.Display.get_default()
    ms=[ds.get_monitor(i) for i in range(ds.get_n_monitors())]
    p=ds.get_primary_monitor()
    if p in ms: ms.insert(0,ms.pop(ms.index(p)))
    return [(g.x,g.y,g.width,g.height) for g in [m.get_geometry() for m in ms]]
def primary(rs,side):
    if side=='right': return max(rs,key=lambda r:r[0])
    if side=='left': return min(rs,key=lambda r:r[0])
    return rs[0]
def bound(x,y,w,h,rs):
    def dist(r):
        a,b,W,H=r
        return (x+w/2-clamp(x+w/2,a,a+W))**2+(y+h/2-clamp(y+h/2,b,b+H))**2
    a,b,W,H=min(rs,key=dist)
    return int(clamp(x,a,a+W-w)),int(clamp(y,b+42,b+H-h-88))
def position(key,d,w,h,rs,top):
    r=primary(rs,d.get('side'))
    a,b,W,H=r
    q=d.get('place_'+key)
    if type(q)==list and len(q)==3 and q[0] in ('main','left','right') and all(type(i)==int and 0<=i<=1000 for i in q[1:]):
        x0,y0,rw,rh=primary(rs,q[0])
        x=x0+round(max(0,rw-w)*q[1]/1000)
        y=y0+42+round(max(0,rh-h-130)*q[2]/1000)
        return bound(x,y,w,h,rs)
    xy=d.get('pos_'+key)
    if isinstance(xy,list) and len(xy)==2 and all(type(i)==int for i in xy):
        return bound(*xy,w,h,rs)
    if key=='clock': x,y=a+(W-w)//2,b+top
    else:
        x=a+W-w-36
        y=b+{'calendar':84,'storage':302,'note':436}[key]
        if key=='note' and H<720: x,y=a+120,b+250
    return bound(x,y,w,h,[r])
def color(c,col): c.set_source_rgba(*col)
def text(c,s,x,y,n,col=(1,1,1,1),bold=False,center=False,limit=500):
    c.save()
    c.select_font_face("DejaVu Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(n)
    ext=c.text_extents(s)
    if ext.width>limit:
        c.set_font_size(max(8,n*limit/ext.width))
        ext=c.text_extents(s)
    color(c,col)
    c.move_to(x-(ext.width/2+ext.x_bearing if center else 0),y)
    c.show_text(s)
    c.restore()
def panel(c,x,y,w,h,r=22,tone='graphite'):
    for i in (7,5,3):
        glass.outline(c,x-i/2,y+2-i/2,w+i,h+i,r+i/2)
        c.set_source_rgba(0,.01,.05,.058)
        c.fill()
    glass.outline(c,x+.5,y+.5,w-1,h-1,r)
    base=cairo.LinearGradient(x,y,x,y+h)
    top,bot={'graphite':((.23,.26,.33,.79),(.065,.08,.135,.82)),'crystal':((.36,.41,.5,.61),(.10,.15,.22,.64)),'ice':((.23,.37,.53,.85),(.05,.13,.24,.84)),'gold':((.33,.25,.16,.87),(.16,.12,.08,.84))}.get(tone,((.21,.26,.35,.84),(.07,.1,.16,.81)))
    base.add_color_stop_rgba(0,*top)
    base.add_color_stop_rgba(1,*bot)
    c.set_source(base)
    c.fill_preserve()
    border=cairo.LinearGradient(x,y,x,y+h)
    border.add_color_stop_rgba(0,1,1,1,.65)
    border.add_color_stop_rgba(.45,1,1,1,.14)
    border.add_color_stop_rgba(1,1,1,1,.33)
    c.set_source(border)
    c.set_line_width(1)
    c.stroke()
def card(c,key,w,h,day,usage,note):
    panel(c,5,4,w-10,h-11,tone='gold' if key=='note' else 'graphite')
    accent=(.54,.84,1,1)
    faint=(.83,.89,.97,.85)
    if key=='calendar':
        text(c,MONTHS[day.month-1],22,32,17,bold=True,limit=138)
        text(c,str(day.year),w-61,32,13,faint)
        for i,k in enumerate(['Mo','Di','Mi','Do','Fr','Sa','So']):
            text(c,k,31+i*30,57,11,faint,center=True)
        for j,week in enumerate(calendar.Calendar(0).monthdayscalendar(day.year,day.month)):
            for i,k in enumerate(week):
                if not k: continue
                x,y=31+i*30,78+j*21
                if k==day.day:
                    c.arc(x,y-4.5,10,0,math.tau)
                    color(c,accent)
                    c.fill()
                text(c,str(k),x,y,12,(.04,.12,.2,1) if k==day.day else (1,1,1,1) if i<5 else faint,k==day.day,True)
    elif key=='storage':
        total,free=usage
        text(c,'Speicher',22,32,14,faint,True)
        text(c,f'{free/2**30:.1f} GB frei'.replace('.',','),22,64,23,bold=True,limit=w-44)
        for pct,clr in ((1,(1,1,1,.17)),(1-free/max(1,total),accent)):
            if pct<.01:continue
            glass.outline(c,22,82,max(7,(w-44)*pct),7,3)
            color(c,clr)
            c.fill()
    else:
        import textwrap
        text(c,'Notiz',22,33,16,(1,.85,.48,1),True)
        lines=[s for line in note.splitlines() for s in (textwrap.wrap(line,24) or [''])]
        for i,s in enumerate(lines[:5] or ['Doppelklick zum Ändern']):
            text(c,s+(' …' if i==4 and len(lines)>5 else ''),22,59+19*i,14,limit=w-44)
def edit_note(*_):
    dl=Gtk.Dialog(title='Notiz bearbeiten')
    dl.add_buttons('Abbrechen',Gtk.ResponseType.CANCEL,'Speichern',Gtk.ResponseType.OK)
    dl.set_default_size(360,220)
    view=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR,left_margin=12,right_margin=12,top_margin=12)
    scroll=Gtk.ScrolledWindow()
    scroll.add(view)
    dl.get_content_area().pack_start(scroll,True,True,0)
    buf=view.get_buffer()
    if NOTE.exists(): buf.set_text(NOTE.read_text(errors='replace'))
    dl.show_all()
    if dl.run()==Gtk.ResponseType.OK: glass.write(NOTE,buf.get_text(*buf.get_bounds(),True))
    dl.destroy()
def fresh(c):
    c.set_operator(cairo.OPERATOR_CLEAR)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVER)
def newwin(above=False):
    w=Gtk.Window()
    w.set_decorated(False)
    w.set_resizable(True)
    w.set_accept_focus(False)
    w.set_focus_on_map(False)
    w.set_skip_taskbar_hint(True)
    w.set_skip_pager_hint(True)
    w.set_app_paintable(True)
    visual=w.get_screen().get_rgba_visual()
    if visual:w.set_visual(visual)
    w.set_type_hint(Gdk.WindowTypeHint.DOCK if above else Gdk.WindowTypeHint.UTILITY)
    if above:w.set_keep_above(True)
    else:w.set_keep_below(True)
    w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
    return w
def put(w,x,y,width,height):
    t=(x,y,width,height)
    if not w.get_visible() or getattr(w,'target',None)!=t:
        w.target=t
        w.resize(width,height)
        w.move(x,y)
        w.show_all()
        w.move(x,y)
def popup(event,items):
    menu=Gtk.Menu()
    for title,fn in items:
        item=Gtk.MenuItem(label=title)
        item.connect('activate',lambda _,cb=fn:cb())
        menu.append(item)
    menu.show_all()
    menu.popup_at_pointer(event)
    popup.last=menu
def settings():sp.Popen(['/usr/bin/evms-center'])
class Tile:
    def __init__(self,key,paint):
        self.key=key
        self.win=w=newwin()
        self.drag=None
        self.paint=paint
        w.set_title('EVMS · '+NAMES[key])
        w.connect('draw',self.draw)
        w.connect('button-press-event',self.press)
        w.connect('motion-notify-event',self.move)
        w.connect('button-release-event',self.drop)
    def press(self,w,e):
        if e.button==3:
            popup(e,[('Position zurücksetzen',lambda:commit(**{'pos_'+self.key:None})),('Widgets verwalten',settings)])
        elif e.button==1:
            if e.type==Gdk.EventType.DOUBLE_BUTTON_PRESS and self.key=='note':
                self.drag=None
                edit_note()
            else:self.drag=(int(e.x),int(e.y))
        return True
    def move(self,w,e):
        if self.drag is not None and e.state & Gdk.ModifierType.BUTTON1_MASK:
            w.move(int(e.x_root)-self.drag[0],int(e.y_root)-self.drag[1])
        return True
    def drop(self,w,e):
        if self.drag is not None and e.button==1:
            xy=bound(int(e.x_root)-self.drag[0],int(e.y_root)-self.drag[1],*w.get_size(),rects())
            self.drag=None
            commit(**{'pos_'+self.key:list(xy)})
            w.move(*xy)
            w.target=None
        return True
    def update(self,data,d,rs,usage,note):
        k=self.key
        if not (data['clock'] if k=='clock' else enabled(d,k)):
            self.win.hide()
            return
        self.data,self.usage,self.note=data,usage,note
        size=data.get('clockSize',105)
        wh={'clock':(int(size*(5.6 if data.get('seconds') else 3.75)),size+33+32*int(data.get('showDate',False))),
            'calendar':(242,211),'storage':(242,118),'note':(242,165)}[k]
        if self.drag is None:
            xy=position(k,d,*wh,rs,data.get('clockTop',88))
            put(self.win,*xy,*wh)
        self.win.queue_draw()
    def draw(self,w,c):
        W,H=w.get_allocated_width(),w.get_allocated_height()
        fresh(c)
        if self.key=='clock':
            self.paint(c,W,H,0,self.data,False,0,True)
        else:card(c,self.key,W,H,datetime.date.today(),self.usage,self.note)
        return True
def order(d):
    v=d.get('order')
    return v[:] if isinstance(v,list) and all(type(i)==str for i in v) and sorted(v)==sorted(ORDER) else ORDER[:]
def ease(t):
    t=clamp(t,0.,1.)
    return t*t*(3-2*t)
class Spring:
    """A damped spring with bounded time steps, shared by dock and notch."""
    def __init__(self,x=0.):
        self.x=x
        self.v=0.
    def step(self,target,dt,freq=26.,drag=.84):
        dt=clamp(dt,0.,.09)
        steps=max(1,math.ceil(dt*150))
        dt/=steps
        for _ in range(steps):
            self.v+=dt*(freq*freq*(target-self.x)-2*freq*drag*self.v)
            self.x+=dt*self.v
        if abs(target-self.x)<.001 and abs(self.v)<.02:
            self.x=target
            self.v=0.
        return self.x

class Tide:
    def __init__(self):
        self.center=Spring()
        self.power=Spring()
        self.tail=Spring()
        self.last=None
    def advance(self,now,target,active):
        dt=1/60 if self.last is None else now-self.last
        if self.power.x==0 and active:
            self.center=Spring(target)
            self.tail=Spring(target)
        self.last=now
        self.center.step(target,dt,34,.86)
        self.tail.step(target,dt,23,.83)
        self.power.step(float(active),dt,23,.74)
        return bool(self.power.x!=float(active) or (active and
            (self.center.x!=target or self.tail.x!=target)))

def geometry(n,W,H,gap,cursor,level,lift=3):
    # Stable anchors prevent hover feedback and keep click targets fixed.
    pitch=min(55,(W-46)/(n+1.6))
    result=[]
    for i in range(n):
        x=W/2+(i-(n-1)/2)*pitch
        v=level*math.exp(-1.3*((x-cursor)/pitch)**2)
        result.append((x,H-gap-32-lift*v,.77*pitch*(1+.045*v)))
    return result,n*pitch+22

def waterline(c,W,H,gap,width,cursor,level,tail,tone,pitch):
    x0=(W-width)/2
    x1=x0+width
    top=H-gap-63
    base=H-gap
    f=clamp(cursor,x0+pitch/2+11,x1-pitch/2-11)
    drift=clamp(tail-f,-42,42)
    def crest(x):
        return math.exp(-((x-f)/55)**2)
    def wake(x):
        return math.exp(-((x-f-drift*.6)/67)**2)
    def edge(x,above):
        return (top-level*(1.9+13.8*crest(x))) if above else (base+level*(5.6*wake(x)-1.9))
    def path():
        r=21
        c.new_path()
        left,right=x0+r,x1-r
        n=math.ceil((right-left)/4)
        c.move_to(left,edge(left,True))
        for j in range(1,n+1):
            x=left+(right-left)*j/n
            c.line_to(x,edge(x,True))
        yt,yb=edge(right,True),edge(right,False)
        c.curve_to(right+12,yt,x1,yt+8,x1,yt+r)
        c.line_to(x1,yb-r)
        c.curve_to(x1,yb-8,right+12,yb,right,yb)
        for j in range(1,n+1):
            x=right-(right-left)*j/n
            c.line_to(x,edge(x,False))
        yt,yb=edge(left,True),edge(left,False)
        c.curve_to(left-12,yb,x0,yb-8,x0,yb-r)
        c.line_to(x0,yt+r)
        c.curve_to(x0,yt+8,left-12,yt,left,yt)
        c.close_path()
    c.save()
    path()
    for stroke,a in [(11,.034),(7,.05),(4,.08)]:
        c.set_line_width(stroke)
        c.set_source_rgba(0,.01,.04,a)
        c.stroke_preserve()
    topcol,botcol={'graphite':((.23,.26,.33,.79),(.065,.08,.135,.82)),
        'crystal':((.36,.41,.5,.61),(.10,.15,.22,.64)),
        'ice':((.23,.37,.53,.85),(.05,.13,.24,.84))}[tone]
    g=cairo.LinearGradient(0,top-12,0,base)
    g.add_color_stop_rgba(0,*topcol)
    g.add_color_stop_rgba(1,*botcol)
    c.set_source(g)
    c.fill_preserve()
    rim=cairo.LinearGradient(0,top-12,0,base)
    for pos,a in [(0,.9),(.2,.62),(.56,.17),(1,.42)]:
        rim.add_color_stop_rgba(pos,.92,.97,1,a)
    c.set_source(rim)
    c.set_line_width(1.15)
    c.stroke_preserve()
    c.clip()
    glow=cairo.RadialGradient(f,top-12,0,f,top-12,91)
    glow.add_color_stop_rgba(0,.75,.93,1,.46*level)
    glow.add_color_stop_rgba(1,.52,.79,1,0)
    c.set_source(glow)
    c.paint()
    if level>.001:
        # A soft, glassy focus frame trails the pointer and contracts at rest.
        frame=min(54,pitch*.97)
        span=frame+abs(drift)*.63
        height=frame+4-abs(drift)*.11
        cx=f+.31*drift
        y=base-35-height/2
        glass.outline(c,cx-span/2,y,span,height,frame*.3)
        layer=cairo.LinearGradient(cx,y,cx,y+height)
        layer.add_color_stop_rgba(0,1,1,1,.29*level)
        layer.add_color_stop_rgba(.55,.65,.82,1,.13*level)
        layer.add_color_stop_rgba(1,.79,.91,1,.26*level)
        c.set_source(layer)
        c.fill_preserve()
        c.set_source_rgba(.92,.97,1,.65*level)
        c.set_line_width(1.1)
        c.stroke()
    c.restore()
@functools.lru_cache(maxsize=64)
def cached_icon(pix):
    ok,png=pix.save_to_bufferv("png",[],[])
    return cairo.ImageSurface.create_from_png(io.BytesIO(png))
def dockpaint(c,W,H,icons,titles,gap,tone,mouse,level,hovered,held,bounce,tail=None,zoom=True,wave=True,lift=3):
    fresh(c)
    geo,width=geometry(len(icons),W,H,gap,mouse,level if zoom else 0,lift)
    waterline(c,W,H,gap,width,mouse,level if wave else 0,mouse if tail is None else tail,tone,(width-22)/len(icons))
    for i,(x,y,sz) in enumerate(geo):
        if i==held: y-=4
        if bounce and i==bounce[0]:y-=bounce[1]
        pix=icons[i]
        if pix:
            c.save()
            c.translate(x-sz/2,y-sz/2)
            c.scale(sz/pix.get_width(),sz/pix.get_height())
            c.set_source_surface(cached_icon(pix),0,0)
            c.get_source().set_filter(cairo.FILTER_BILINEAR)
            c.paint_with_alpha(.8 if i==held else 1)
            c.restore()
        else:text(c,titles[i][:1],x,y+9,26,bold=True,center=True)
    if hovered is not None and 0<=hovered<len(geo) and held is None:
        x,y,sz=geo[hovered]
        title=titles[hovered][:36]
        box=min(272,30+len(title)*8)
        x=clamp(x,box/2+5,W-box/2-5)
        y=max(6,y-sz/2-55)
        panel(c,x-box/2,y,box,27,12)
        text(c,title,x,y+18,12,center=True,limit=box-14)
    return geo,width
def icon(key):
    try:
        if key.startswith('/'):return GdkPixbuf.Pixbuf.new_from_file_at_scale(key,96,96,True)
        return Gtk.IconTheme.get_default().load_icon(key,96,Gtk.IconLookupFlags.FORCE_SIZE)
    except (GLib.Error,ValueError,TypeError):return None
def pinned():
    result={'start':('Start',icon(str(BASE/'icons/windows.svg')),None)}
    for k in ORDER[1:]:
        rel='xfce4/panel/launcher-'+k+'/'+k+'.desktop'
        file=P/rel
        if not file.is_file():file=BASE/'defaults'/rel
        f=GLib.KeyFile.new()
        f.load_from_file(str(file),GLib.KeyFileFlags.NONE)
        name=f.get_locale_string('Desktop Entry','Name',None)
        app=Gio.DesktopAppInfo.new_from_filename(str(file))
        ico=icon(f.get_string('Desktop Entry','Icon'))
        if not ico:ico=icon({'4':'web-browser','9':'org.xfce.mousepad','10':'org.xfce.terminal','11':'accessories-calculator','12':'preferences-system'}.get(k,'application-x-executable'))
        result[k]=(name,ico,app)
    return result
# Local ONLYOFFICE Desktop Editors integration; no network or elevated actions here.
OFFICE_APPS=(
    ('writer','EVMS Writer','Textdokument · DOCX','word',(.12,.39,.78)),
    ('sheets','EVMS Sheets','Tabelle · XLSX','cell',(.10,.51,.36)),
    ('slides','EVMS Slides','Präsentation · PPTX','slide',(.81,.31,.12)),
)
def office_command():
    return next((name for name in ('onlyoffice-desktopeditors','desktopeditors') if shutil.which(name)),None)
def office_args(kind):
    entry=next((x for x in OFFICE_APPS if x[0]==kind),None)
    if entry is None:raise ValueError('Unbekannte Office-Anwendung.')
    cmd=office_command()
    if not cmd:raise ValueError('ONLYOFFICE fehlt. Öffne EVMS-Zentrale → Office, um es zu installieren.')
    return [cmd,'--new:'+entry[3]]
def office_launch(kind):
    sp.Popen(office_args(kind))
def office_menu():
    sp.Popen(['/usr/bin/evms-center','--office-page'])
def office_icon(kind, size=96):
    # Original EVMS glass-like monograms, inspired by classic desktop icon materials.
    _,_,_,_,rgb=next(x for x in OFFICE_APPS if x[0]==kind)
    surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,size,size)
    c=cairo.Context(surf); c.scale(size/96,size/96)
    def shade(k,add=0): return tuple(max(0,min(1,x*k+add)) for x in rgb)
    def rounded(x,y,w,h,r):glass.outline(c,x,y,w,h,r)
    # Soft layered shadow and thick rounded enamel body.
    for i,alpha in ((5,.04),(3,.08),(1,.15)):
        rounded(7-i,10-i,82+2*i,80+2*i,27+i)
        c.set_source_rgba(0,.015,.045,alpha); c.fill()
    rounded(6,5,84,86,28)
    c.set_source_rgb(*shade(.55)); c.fill()
    rounded(6,4,84,82,28)
    base=cairo.LinearGradient(8,3,85,89)
    base.add_color_stop_rgb(0,*shade(1.05,.30))
    base.add_color_stop_rgb(.26,*shade(1.12,.10))
    base.add_color_stop_rgb(.66,*shade(.91,.02))
    base.add_color_stop_rgb(1,*shade(.62))
    c.set_source(base);c.fill_preserve();c.clip()
    glint=cairo.RadialGradient(25,1,1,28,5,67)
    glint.add_color_stop_rgba(0,1,1,1,.42);glint.add_color_stop_rgba(1,1,1,1,0)
    c.set_source(glint);c.paint()
    c.reset_clip()
    rounded(7,5,82,80,27); c.set_line_width(1.15)
    edge=cairo.LinearGradient(0,5,0,85)
    edge.add_color_stop_rgba(0,1,1,1,.72);edge.add_color_stop_rgba(.48,1,1,1,.16);edge.add_color_stop_rgba(1,0,0,0,.24)
    c.set_source(edge);c.stroke()
    # Luminous inset seal with a raised, tactile monogram; a different geometric silhouette from Microsoft marks.
    c.arc(43,42,26,0,math.tau)
    seal=cairo.LinearGradient(19,15,66,73)
    seal.add_color_stop_rgba(0,1,1,1,.22);seal.add_color_stop_rgba(.6,1,1,1,.035);seal.add_color_stop_rgba(1,0,0,0,.13)
    c.set_source(seal);c.fill_preserve();c.set_source_rgba(1,1,1,.20);c.set_line_width(.9);c.stroke()
    c.set_line_width(7.5);c.set_line_cap(cairo.LINE_CAP_ROUND);c.set_line_join(cairo.LINE_JOIN_ROUND)
    def monogram():
        if kind=='writer':
            c.move_to(21,27);c.line_to(29,55);c.line_to(41,32);c.line_to(53,55);c.line_to(62,27)
        elif kind=='sheets':
            c.move_to(27,26);c.line_to(57,56);c.move_to(57,26);c.line_to(27,56)
        else:
            c.move_to(30,57);c.line_to(30,27);c.line_to(46,27)
            c.curve_to(62,27,62,44,46,44);c.line_to(30,44)
    c.save();c.translate(0,2);c.set_source_rgba(0,.02,.08,.28);monogram();c.stroke();c.restore()
    ink=cairo.LinearGradient(0,25,0,60);ink.add_color_stop_rgb(0,1,1,1);ink.add_color_stop_rgb(1,.83,.94,1)
    c.set_source(ink);monogram();c.stroke()
    # Small secondary badge conveys the file type without sharing the original Office logo geometry.
    rounded(55,56,29,25,9);c.set_source_rgba(.02,.06,.12,.19);c.fill()
    rounded(55,54,29,25,9)
    mini=cairo.LinearGradient(0,54,0,79);mini.add_color_stop_rgb(0,1,1,1);mini.add_color_stop_rgb(1,.83,.90,.96)
    c.set_source(mini);c.fill_preserve();c.set_source_rgba(1,1,1,.8);c.set_line_width(.7);c.stroke()
    c.set_source_rgb(*shade(.80));c.set_line_width(1.8);c.set_line_cap(cairo.LINE_CAP_ROUND)
    if kind=='writer':
        for y,w in ((61,13),(66,13),(71,9)):
            c.move_to(63,y);c.line_to(63+w,y)
        c.stroke()
    elif kind=='sheets':
        for x in (63,69,75):c.move_to(x,60);c.line_to(x,73)
        for y in (60,66,73):c.move_to(63,y);c.line_to(75,y)
        c.stroke()
    else:
        c.move_to(63,71);c.line_to(75,71);c.stroke()
        for x,y in ((64,66),(69,62),(74,64)):
            c.move_to(x,69);c.line_to(x,y)
        c.stroke()
    buf=io.BytesIO();surf.write_to_png(buf);return buf.getvalue()
def office_shortcuts(on_desktop=False):
    cmd=office_command()
    if not cmd:raise ValueError('Bitte zuerst ONLYOFFICE Desktop Editors installieren.')
    icon_dir=P/'office-icons'
    icon_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    menu_dir=Path(GLib.get_user_data_dir())/'applications'
    targets=[menu_dir]
    if on_desktop:
        desktop=GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
        if not desktop or Path(desktop)==Path.home():desktop=str(Path.home()/'Desktop')
        targets.append(Path(desktop))
    def create(path,data,mode):
        # Never overwrite existing user files (including symlinks).
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
        except FileExistsError:return False
        with os.fdopen(fd,'wb') as f:f.write(data)
        return True
    count=0
    for kind,name,desc,flag,_ in OFFICE_APPS:
        asset=icon_dir/(kind+'.png')
        create(asset,office_icon(kind),0o644)
        icon_value=str(asset).replace('\\','\\\\').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')
        data=("[Desktop Entry]\nType=Application\n"+f"Name={name}\nComment={desc} mit ONLYOFFICE\nExec={cmd} --new:{flag}\nTryExec={cmd}\nIcon={icon_value}\nTerminal=false\nCategories=Office;\n").encode('utf-8')
        for target in targets:
            target.mkdir(parents=True,exist_ok=True)
            count+=create(target/('evms-office-'+kind+'.desktop'),data,0o755 if target!=menu_dir else 0o644)
    return count
def panel_cmd(start):
    sp.Popen(['xfce4-panel']+([] if start else ['--quit']),stdout=sp.DEVNULL,stderr=sp.DEVNULL)
def dockdesign():
    try:return channel.validate(channel.read(channel.LAST,{}))['values'].get('dock',{})
    except channel.NETFAIL:return {}
class Dock:
    def __init__(self):
        gi.require_version('Wnck','3.0')
        gi.require_version('GdkX11','3.0')
        from gi.repository import Wnck,GdkX11
        self.x11=GdkX11
        self.screen=Wnck.Screen.get_default()
        self.screen.force_update()
        self.pins=pinned()
        self.win=w=newwin(True)
        w.set_title('EVMS Dock')
        self.ready=self.running=False
        self.items=[]
        self.ids=[]
        self.targets=[]
        self.tide=Tide()
        self.since=0.
        self.lasttarget=0.
        self.mouse=0
        self.hovered=self.press_at=self.held=self.bounce=None
        self.geo=[]
        self.gap=16
        self.shape=None
        self.anim=False
        self.zoom=True
        self.wave=True
        self.lift=3
        self.tone='graphite'
        w.connect('draw',self.draw)
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        w.connect('enter-notify-event',self.motion)
        w.connect('motion-notify-event',self.motion)
        w.connect('leave-notify-event',self.leave)
        w.connect('button-press-event',self.press)
        w.connect('button-release-event',self.release)
    def update(self,d,rs):
        r=primary(rs,d.get('side'))
        if not enabled(d,'dock') or not self.win.get_screen().is_composited():
            if self.running:panel_cmd(True)
            self.win.hide()
            self.running=False
            self.shape=None
            return
        a,b,W,H=r
        design=dockdesign()
        self.gap=design.get('gap',16)
        self.zoom=design.get('zoom',True)
        self.wave=d.get('wave',True) is True
        self.lift=d.get('lift',3) if type(d.get('lift'))==int and 0<=d['lift']<=8 else 3
        self.tone=design.get('color','graphite')
        if self.press_at is not None:return
        self.ids=order(d)
        tasks=[x for x in self.screen.get_windows() if not x.is_skip_tasklist() and x.get_pid()!=os.getpid()]
        self.tasks=tasks
        n=max(1,int(W/42)-len(self.ids)-3)
        self.items=[self.pins[i] for i in self.ids]
        self.items.extend((x.get_name() or 'Fenster',x.get_icon(),x) for x in tasks[:n])
        width=min(W,int(55*(len(self.items)+2.4)+50))
        height=166
        put(self.win,a+(W-width)//2,b+H-height,width,height)
        if not self.running or getattr(self,'lastarea',None)!=(r,self.gap):
            self.lastarea=(r,self.gap)
            self.reserve(a,b,W,H)
        self.win.queue_draw()
    def reserve(self,a,b,W,H):
        win=self.win.get_window()
        if win and b+H==self.win.get_screen().get_height() and shutil.which('xprop'):
            dist=64+self.gap
            values=[0,0,0,dist,0,0,0,0,0,0,a,a+W-1]
            try:xid=self.x11.X11Window.get_xid(win)
            except (TypeError,AttributeError):return
            sp.Popen(['xprop','-id',str(xid),'-f','_NET_WM_STRUT_PARTIAL','32c','-set','_NET_WM_STRUT_PARTIAL',','.join(map(str,values))],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    def draw(self,w,c):
        if not self.items or not self.win.get_visible():return True
        W,H=w.get_allocated_width(),w.get_allocated_height()
        if W<100:return True
        title,icons,_=zip(*self.items)
        bounce=None
        if self.bounce:
            i,t=self.bounce
            q=(time.monotonic()-t)/.43
            if q>=1:self.bounce=None
            else:bounce=(i,math.sin(q*math.pi)*2.5)
        hint=self.hovered if time.monotonic()-self.since>.55 else None
        self.geo,width=dockpaint(c,W,H,icons,title,self.gap,self.tone,self.tide.center.x,self.tide.power.x,hint,self.held,bounce,self.tide.tail.x,self.zoom,self.wave,self.lift)
        mask=(max(0,int((W-width)/2)),H-self.gap-68,int(width),73)
        if mask!=self.shape:
            w.get_window().input_shape_combine_region(cairo.Region(cairo.RectangleInt(*mask)),0,0)
            self.shape=mask
        if not self.running:
            self.running=True
            panel_cmd(False)
        return True
    def animate(self):
        if not self.anim:
            self.anim=True
            GLib.timeout_add(16,self.frame)
    def frame(self):
        if not self.win.get_visible():
            self.anim=False
            return False
        now=time.monotonic()
        target=self.mouse
        active=self.hovered is not None
        if active and self.hovered<len(self.geo):
            anchor=self.geo[self.hovered][0]
            target=anchor+.22*(self.mouse-anchor)
            self.lasttarget=target
        else:target=self.lasttarget
        moving=self.tide.advance(now,target,active)
        self.win.queue_draw()
        self.anim=bool(self.bounce or moving or (active and now-self.since<.62))
        return self.anim
    def hit(self,x):
        if not self.geo:return None
        return min(range(len(self.geo)),key=lambda i:abs(self.geo[i][0]-x))
    def motion(self,w,e):
        self.mouse=e.x
        selected=self.hit(e.x)
        if selected!=self.hovered:self.since=time.monotonic()
        self.hovered=selected
        if self.press_at is not None:
            i,x=self.press_at
            if i<len(self.ids) and abs(x-e.x)>6:
                self.held=i
                j=self.hovered
                if j is not None and j!=i and j<len(self.ids):
                    self.items.insert(j,self.items.pop(i))
                    self.ids.insert(j,self.ids.pop(i))
                    self.press_at=(j,e.x)
                    self.held=j
        self.animate()
        return True
    def leave(self,w,e):
        if self.press_at is None:self.hovered=None
        self.animate()
    def activate(self,task):
        tm=Gtk.get_current_event_time()
        if task.is_active():task.minimize()
        else:
            ws=task.get_workspace()
            if ws and ws!=self.screen.get_active_workspace():ws.activate(tm)
            if task.is_minimized():task.unminimize(tm)
            task.activate(tm)
    def press(self,w,e):
        if e.button==3:
            actions=[('EVMS-Zentrale',settings),('Alle Anwendungen',lambda:sp.Popen(['xfce4-appfinder'])),('EVMS Office',office_menu)]
            if office_command():
                actions.extend((name,lambda k=kind:office_launch(k)) for kind,name,*_ in OFFICE_APPS)
            actions.extend(((t.get_name() or 'Fenster')[:55],lambda t=t:self.activate(t)) for t in self.tasks)
            actions.append(('Abmelden oder ausschalten',lambda:sp.Popen(['xfce4-session-logout'])))
            popup(e,actions)
        elif e.button==1 and self.geo:self.press_at=(self.hit(e.x),e.x)
        return True
    def release(self,w,e):
        if not self.press_at or e.button!=1:return True
        i,_=self.press_at
        self.press_at=None
        if self.held is not None:
            commit(order=self.ids)
            self.held=None
            self.hovered=self.hit(e.x) if 0<=e.y<w.get_allocated_height() and abs(e.x-w.get_allocated_width()/2)<(len(self.items)*55+22)/2 else None
            self.animate()
        elif i==self.hit(e.x) and i<len(self.items):
            self.bounce=(i,time.monotonic())
            self.animate()
            item=self.items[i][2]
            try:
                if i>=len(self.ids):self.activate(item)
                elif self.ids[i]=='start':sp.Popen(['xfce4-appfinder'])
                elif item:item.launch([],None)
                else:raise ValueError('Diese Anwendung fehlt auf dem Rechner.')
            except (OSError,ValueError,GLib.Error) as err:
                m=Gtk.MessageDialog(text=str(err),buttons=Gtk.ButtonsType.OK)
                m.run()
                m.destroy()
        return True
class Desktop:
    def __init__(self,paint):
        self.tiles=[Tile(k,paint) for k in NAMES]
        self.dock=None
        try:self.dock=Dock()
        except Exception:traceback.print_exc()
    def update(self,data,d,rs):
        try:
            if self.dock:self.dock.update(d,rs)
        except Exception:
            traceback.print_exc()
            if self.dock:
                self.dock.win.hide()
                if self.dock.running:panel_cmd(True)
            self.dock=None
        du=shutil.disk_usage(Path.home())
        note=NOTE.read_text(errors='replace')[:1024] if NOTE.exists() else ''
        for t in self.tiles:t.update(data,d,rs,(du.total,du.free),note)
def page(center):
    center.page('Widgets')
    d=load()
    center.note('Klicken und ziehen zum Verschieben. Doppelklick auf die Notiz zum Schreiben. Die Positionen bleiben lokal gespeichert.')
    boxes={}
    for k,name in [('dock','Schwebendes Dock mit Zoom'),('calendar','Kalender'),('storage','Speicherplatz'),('note','Notizzettel')]:
        box=Gtk.CheckButton(label=name)
        box.set_active(enabled(d,k))
        boxes[k]=box
        center.box.add(box)
    dimensions=Gtk.ComboBoxText()
    for px,title in [(0,'Uhr nach Design'),(76,'Kompakt'),(105,'Groß'),(138,'Extra groß')]:
        dimensions.append(str(px),title)
    dimensions.set_active_id(str(d.get('localSize',0)))
    row=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=15)
    row.pack_start(dimensions,True,True,0)
    seconds=Gtk.CheckButton(label='Sekunden')
    seconds.set_active(d.get('seconds',channel.extra().get('seconds',False)))
    row.pack_start(seconds,False,False,0)
    center.box.add(row)
    side=Gtk.ComboBoxText()
    for k,name in [('main','Hauptmonitor'),('left','Linker Bildschirm'),('right','Rechter Bildschirm')]:side.append(k,name)
    side.set_active_id(d.get('side','main'))
    center.box.add(side)
    delay=Gtk.ComboBoxText()
    for minutes_delay in (60,120,300,600,0):
        delay.append(str(minutes_delay),('Augen bleiben wach' if not minutes_delay else 'Einschlafen nach '+str(minutes_delay//60)+' Min. Ruhe'))
    delay.set_active_id(str(d.get('sleep',120)))
    center.box.add(delay)
    def apply():
        options={k:box.get_active() for k,box in boxes.items()}
        if side.get_active_id()!=load().get('side','main'):options.update({'pos_'+k:None for k in NAMES})
        commit(localSize=int(dimensions.get_active_id() or '0'),seconds=seconds.get_active(),side=side.get_active_id(),sleep=int(delay.get_active_id() or '120'),**options)
    center.action('Anwenden',apply)
    center.action('Anordnung zurücksetzen',lambda:commit(order=ORDER,**{'pos_'+k:None for k in NAMES}))
def signalpath():
    token=os.environ.get('EVMS_SPLASH_TOKEN','')
    if not token.isdecimal():return None
    return P/('start-'+token)
def curtain():
    # Bound to this session only. Never take focus, intercept keys or cover a login.
    marker=signalpath()
    if not marker:return
    GLib.timeout_add_seconds(10,lambda:(Gtk.main_quit(),False)[1])
    start=time.monotonic()
    windows=[]
    def draw(w,c):
        c.set_source_rgb(0,0,0)
        c.paint()
        return True
    for a,b,W,H in rects():
        w=Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_accept_focus(False)
        w.set_focus_on_map(False)
        w.set_app_paintable(True)
        w.set_keep_above(True)
        w.connect('draw',draw)
        w.set_default_size(W,H)
        w.move(a,b)
        w.show_all()
        w.get_window().input_shape_combine_region(cairo.Region(),0,0)
        windows.append(w)
    finish=None
    def tick():
        nonlocal finish
        now=time.monotonic()
        if finish is None:
            if marker.exists():finish=now+.25
            elif now-start>8:finish=now
        for w in windows:
            if finish is None:
                if hasattr(w.get_window(),'raise_'):w.get_window().raise_()
            elif now>=finish:
                if now-finish>=.5:
                    marker.unlink(missing_ok=True)
                    Gtk.main_quit()
                    return False
                if w.get_screen().is_composited():w.set_opacity(1-(now-finish)/.5)
        return True
    GLib.timeout_add(32,tick)
    Gtk.main()

