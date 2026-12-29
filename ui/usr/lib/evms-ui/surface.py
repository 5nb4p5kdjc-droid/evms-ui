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
    return int(clamp(x,a,a+max(0,W-w))),int(clamp(y,b,b+max(0,H-h)))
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
    if key=='clock': x,y=a+round((W-w)*.78),b+round(max(0,H-h-88)*.74)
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
        text(c,'‹',24,33,20);text(c,'›',w-33,33,20);text(c,MONTHS[day.month-1]+' '+str(day.year),w/2,32,15,bold=True,center=True,limit=162)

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
        text(c,'Notizen',22,33,16,(1,.85,.48,1),True)
        text(c,'+',w-45,35,23,(1,.85,.48,1))

EVENTS=P/'termine.json'
def event_rows():
    rows=channel.read(EVENTS,[])
    if not isinstance(rows,list):raise ValueError()
    for r in rows:
        if not isinstance(r,list) or len(r) not in (2,3) or not all(isinstance(s,str) for s in r):raise ValueError()
        datetime.datetime.strptime(r[0],'%Y-%m-%d %H:%M')
        if len(r)==3:
            d=json.loads(r[2])
            if not isinstance(d,dict) or not all(isinstance(v,str) for v in d.values()):raise ValueError()
    return sorted(rows)

def events():
    return [r[:2] for r in event_rows()]

def save_events(rows):
    glass.write(EVENTS,json.dumps(sorted(rows),ensure_ascii=False))

def appointment(title,date,start,end,place,notes):
    day=datetime.datetime.strptime(date.strip(),'%d.%m.%Y')
    hm=lambda t:datetime.datetime.strptime(t.strip(),'%H:%M').strftime('%H:%M')
    start=hm(start)
    end=hm(end) if end.strip() else ''
    if not title.strip() or (end and end<=start):raise ValueError()
    row=[day.strftime('%Y-%m-%d ')+start,title.strip()]
    if end or place or notes:row.append(json.dumps(dict(end=end,place=place,notes=notes),ensure_ascii=False))
    return row

def place_labels(data):
    labels=[]
    for feature in data['features'][:6]:
        p=feature['properties']
        fields=[p.get('name'),' '.join(filter(None,[p.get('street'),p.get('housenumber')])),
                ' '.join(filter(None,[p.get('postcode'),p.get('city') or p.get('town')])),p.get('country')]
        label=', '.join(dict.fromkeys(filter(None,fields)))
        if label and label not in labels:labels.append(label)
    return labels

def focus_image(shot):
    if not shot:return None
    # Average the source area, then interpolate twice to suppress the sampling grid.
    w,h=shot.get_width(),shot.get_height()
    for scale in (12,20,3):
        shot=shot.scale_simple(max(1,w//scale),max(1,h//scale),GdkPixbuf.InterpType.BILINEAR)
    return shot

def command(label,fn):
    button=Gtk.Button(label=label)
    button.connect('clicked',lambda *_:fn())
    return button

def local_style(widget,css):
    provider=Gtk.CssProvider()
    provider.load_from_data(css.encode())
    widget.get_style_context().add_provider(provider,800)

class CalendarSheet:
    def __init__(self,tile,day):
        import urllib.parse,threading,urllib.request
        self.tile=tile
        self.win=w=Gtk.Window(title='Termine')
        self.original=None
        self.serial=0
        self.alive=True
        box=tool_box(w)
        box.set_border_width(6);box.set_spacing(7)
        box.set_halign(Gtk.Align.CENTER);box.set_valign(Gtk.Align.CENTER)
        local_style(box,'box {background:rgba(34,40,52,0.94);border:1px solid rgba(255,255,255,.32);border-radius:21px;padding:16px;box-shadow:0 12px 30px rgba(0,0,0,.32);}')
        def line():
            row=Gtk.Box(spacing=8)
            box.pack_start(row,False,False,0)
            return row
        def label(parent,text):
            l=Gtk.Label(label=text,xalign=0,ellipsize=3,max_width_chars=52)
            local_style(l,'label {color:#ebf1ff;}')
            parent.pack_start(l,True,True,0)
            return l
        head=line()
        heading=label(head,'Termine')
        heading.set_markup('<span size="xx-large" weight="bold">Termine</span>')
        scroll=Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(44)
        items=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
        scroll.add(items);box.pack_start(scroll,True,True,0)
        def entry(parent,hint,n,value=''):
            field=Gtk.Entry(placeholder_text=hint,width_chars=n,text=value)
            field.set_tooltip_text(hint)
            parent.pack_start(field,True,True,0)
            return field
        title=entry(line(),'Termin?',18)
        times=line()
        date=entry(times,'TT.MM.JJJJ',10,day.strftime('%d.%m.%Y'))
        start=entry(times,'Beginn',5,'09:00')
        end=entry(times,'Ende',5)
        location=line()
        place=entry(location,'Standort oder Adresse',16)
        status=label(line(),'')
        status.set_no_show_all(True)
        status.connect('notify::label',lambda widget,*_:widget.set_visible(bool(widget.get_text())))
        status.set_max_width_chars(43)
        status.set_line_wrap(True);status.set_ellipsize(0)
        suggestions=Gtk.Popover.new(place)
        suggestions.set_modal(False)
        choices=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        suggestions.add(choices)
        w.connect('destroy',lambda *_:suggestions.destroy())
        def select(s):
            place.handler_block(change_id)
            place.set_text(s)
            place.handler_unblock(change_id)
            suggestions.popdown()
        online=Gtk.CheckButton(label='Ortsvorschläge online · Photon / OpenStreetMap')
        local_style(online.get_child(),'label {color:white;}')
        line().add(online)
        online.set_tooltip_text('Suchtext an Photon senden · © OpenStreetMap-Mitwirkende')
        def deliver(token,labels):
            if self.alive and token==self.serial:
                for s in labels:
                    b=command(s,lambda s=s:select(s))
                    b.get_child().set_max_width_chars(55)
                    b.get_child().set_ellipsize(3)
                    b.set_tooltip_text(s);choices.add(b)
                if labels:
                    choices.show_all();suggestions.popup()
                status.set_text('Vorschlag auswählen · © OpenStreetMap' if labels else 'Keine Treffer oder offline. Freie Eingabe möglich.')
            return False
        def search(token,q):
            if not self.alive or token!=self.serial:return False
            def worker():
                try:
                    url='https://photon.komoot.io/api/?'+urllib.parse.urlencode(dict(q=q,lang='de',limit=6))
                    req=urllib.request.Request(url,headers={'User-Agent':'EVMS-Desktop/2.7 (calendar)'})
                    with urllib.request.urlopen(req,timeout=5) as res:labels=place_labels(json.loads(res.read(262144)))
                except (OSError,ValueError,TypeError,KeyError,AttributeError):labels=[]
                GLib.idle_add(deliver,token,labels)
            threading.Thread(target=worker,daemon=True).start()
            return False
        def changed(*_):
            self.serial+=1;suggestions.popdown()
            for item in choices.get_children():item.destroy()
            q=place.get_text().strip()
            if online.get_active() and len(q)>=3:
                GLib.timeout_add(650,search,self.serial,q)
        change_id=place.connect('changed',changed);online.connect('toggled',changed)
        def navigate():
            q=place.get_text().strip()
            if q:sp.Popen(['xdg-open','https://www.google.com/maps/dir/?api=1&'+urllib.parse.urlencode({'destination':q})])
        location.add(command('Route',navigate))
        notes=entry(line(),'Notizen zum Termin',20)
        fields=[title,date,start,end,place,notes]
        def edit(row=None):
            self.original=row
            online.set_active(False);changed()
            meta=json.loads(row[2]) if row and len(row)>2 else {}
            stamp=datetime.datetime.strptime(row[0],'%Y-%m-%d %H:%M') if row else datetime.datetime.combine(day,datetime.time(9))
            for f,v in zip(fields,[row[1] if row else '',stamp.strftime('%d.%m.%Y'),stamp.strftime('%H:%M')]+[meta.get(k,'') for k in ('end','place','notes')]):f.set_text(v)
            delete.set_sensitive(bool(row));delete.set_label('Löschen')
            title.grab_focus()
        def save(remove=False):
            if remove and delete.get_label()=='Löschen':delete.set_label('Wirklich löschen?');return
            try:new=None if remove else appointment(*(f.get_text() for f in fields))
            except ValueError:status.set_text('Titel, Datum und Uhrzeiten prüfen. Ende muss nach Beginn liegen.');return
            try:
                rows=event_rows()
                if self.original:rows.remove(self.original)
                if new and new not in rows:rows.append(new)
                save_events(rows)
            except (ValueError,TypeError,OSError):status.set_text('Termine geändert oder nicht lesbar. Bitte erneut öffnen.');return
            if new:tile.day=datetime.date.fromisoformat(new[0][:10])
            tile.win.queue_draw();w.destroy()
        actions=line()
        actions.add(command('Neu',edit))
        delete=command('Löschen',lambda:save(True));actions.add(delete)
        actions.pack_start(Gtk.Box(),True,True,0)
        actions.add(command('Schließen',w.destroy))
        actions.add(command('Speichern',save))
        try:
            for r in event_rows():
                if r[0][:10]!=day.isoformat():continue
                b=command(r[0][-5:]+'    '+r[1],lambda r=r:edit(r))
                b.get_child().set_ellipsize(3);b.get_child().set_xalign(0)
                items.pack_start(b,False,False,0)
        except (ValueError,OSError,TypeError):status.set_text('Termine konnten nicht gelesen werden.')
        def close(*_):
            self.alive=False;tile.sheet=None
        w.connect('destroy',close)
        w.connect('key-press-event',lambda _,e:(w.destroy(),True)[1] if e.keyval==Gdk.KEY_Escape else False)
        QuickPages.focus(self,w)
        if not items.get_children():scroll.set_no_show_all(True)
        box.set_size_request(min(488,max(260,w.get_default_size()[0]-70)),-1)
        w.show_all();w.present();edit()



def read_note():
    return NOTE.read_text() if NOTE.exists() else ''

def fresh(c):
    c.set_operator(cairo.OPERATOR_CLEAR)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVER)
def newwin(above=False,overlay=False):
    # The notch is an independent override-redirect surface, not a panel.
    w=Gtk.Window(type=Gtk.WindowType.POPUP if overlay else Gtk.WindowType.TOPLEVEL)
    w.set_decorated(False)
    w.set_resizable(True)
    w.set_accept_focus(False)
    w.set_focus_on_map(False)
    w.set_skip_taskbar_hint(True)
    w.set_skip_pager_hint(True)
    w.set_app_paintable(True)
    visual=w.get_screen().get_rgba_visual()
    if visual:w.set_visual(visual)
    w.set_type_hint(Gdk.WindowTypeHint.DOCK if above else Gdk.WindowTypeHint.NORMAL)
    if above:w.set_keep_above(True)
    else:w.set_keep_below(True)
    w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
    return w
def alpha_region(image):
    """One visible span per scanline; retain every nonzero-alpha edge pixel.

    This is the X11 *bounding* shape, not merely a mouse/input mask, so the
    compositor cannot paint the unused host rectangle. ARGB32 is native endian.
    """
    import sys
    image.flush()
    pixels=memoryview(image.get_data())
    stride=image.get_stride(); width=image.get_width()
    alpha=3 if sys.byteorder=='little' else 0
    region=cairo.Region()
    for y in range(image.get_height()):
        start=y*stride+alpha
        row=bytes(pixels[start:start+width*4:4])
        visible=row.strip(b'\0')
        if visible:
            x=len(row)-len(row.lstrip(b'\0'))
            region.union(cairo.RectangleInt(x,y,len(visible),1))
    return region

def draw_shaped(w,c,image,interactive=False,outline_key=None):
    """Paint ARGB content and clip the actual native window to its silhouette."""
    native=w.get_window()
    # The opaque notch shell does not change while the eyes move.
    if outline_key is not None and getattr(w,'outline_key',None)==outline_key:
        region=w.visible_shape
    else:
        region=alpha_region(image)
        if native is not None:w.outline_key=outline_key
    if native is not None and getattr(w,'visible_shape',None)!=region:
        native.shape_combine_region(region,0,0)
        if interactive:native.input_shape_combine_region(region,0,0)
        w.visible_shape=region
    fresh(c)
    c.set_source_surface(image,0,0)
    c.paint()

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
def clock_layout(data,d,rs):
    data=dict(data)
    for key in ('seconds','showDate','flip'):
        if type(d.get(key)) is bool:data[key]=d[key]
    ink=d.get('dialInk')
    if isinstance(ink,str) and len(ink)==7 and ink[0]=='#' and all(ch in '0123456789abcdefABCDEF' for ch in ink[1:]):
        data['clockColor']=ink
    opacity=d.get('dialOpacity',94)
    data['clockOpacity']=clamp(opacity,20,100) if type(opacity)==int else 94
    _,_,W,H=primary(rs,d.get('side'))
    height=d.get('dialHeight',0)
    if type(height)!=int or not 48<=height<=520:height=round(H*.29)
    ratio=2.68 if data.get('seconds') else 1.73
    extra=32 if data.get('showDate') else 0
    height=max(1,min(height,(W-24)/ratio,(H-140-extra)/1.06))
    return data,(math.ceil(height*ratio)+4,math.ceil(height*1.06)+4+extra)

def photo_clock():
    commit(dialHeight=0,dialOpacity=94,dialInk='#fffaf7',flip=True,seconds=False,showDate=False,pos_clock=None,place_clock=None)

def tool_button(label,callback):
    button=Gtk.Button(label=label)
    button.connect('clicked',lambda *_:callback())
    return button

def tool_box(w):
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
    box.set_border_width(18)
    w.add(box)
    return box

class QuickPages:
    def __init__(self,tile):
        self.tile=tile
        self.folder=P/'quick-pages'
        self.windows={}
        tile.view=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        tile.scroll(tile.view)
        css=Gtk.CssProvider()
        css.load_from_data(b"""
        .evms-tile button.page-row {background:transparent; color:white; border:none; box-shadow:none; text-shadow:none; padding:5px 8px; border-radius:9px;}
        .evms-tile button.page-row:hover, .evms-tile button.page-row:focus {background:rgba(255,255,255,.17);}
        .note-sheet {background:rgba(36,30,39,.78); border:1px solid rgba(255,226,164,.48); border-radius:24px; padding:24px;}
        .note-sheet label, .note-sheet entry, .note-sheet textview, .note-sheet text, .note-sheet button {color:white; text-shadow:none;}
        .note-sheet textview, .note-sheet text, .note-sheet scrolledwindow, .note-sheet entry {background:transparent; border:none; box-shadow:none; font-size:17px;}
        .note-sheet entry {font-weight:bold; font-size:23px; color:#ffe29e;}
        .note-sheet button {background:rgba(255,255,255,.12); border:none; box-shadow:none; border-radius:12px; padding:7px 14px;}
        .note-sheet button:hover, .note-sheet button:checked {background:rgba(255,209,111,.35);}
        """)
        Gtk.StyleContext.add_provider_for_screen(tile.win.get_screen(),css,710)
        self.reload()
    def rows(self):
        rows=[]
        for path in sorted(self.folder.glob('*.json'),reverse=True):
            if path.stem=='first':continue
            try:page=self.read(path.stem)
            except (OSError,ValueError):continue
            rows.append((path.stem,page))
        try:
            page=self.read('first')
            page['body']=self.tile.saved
            if page['title']=='Schnellnotiz':page['title']=''
            if page['title'].strip() or page['body'].strip():rows.append(('first',page))
        except (OSError,ValueError):pass
        for key,page in sorted(rows,key=lambda pair:not pair[1]['important']):
            title=page['title'].strip() or page['body'].strip() or 'Ohne Titel'
            yield key,('★ ' if page['important'] else '')+title.splitlines()[0]
    def reload(self):
        view=self.tile.view
        for child in view.get_children():child.destroy()
        from gi.repository import Pango
        for key,name in self.rows():
            button=Gtk.Button(label=name)
            button.get_style_context().add_class('page-row')
            label=button.get_child()
            label.set_xalign(0)
            label.set_ellipsize(Pango.EllipsizeMode.END)
            label.set_max_width_chars(23)
            button.set_tooltip_text(name)
            button.connect('clicked',lambda _,k=key:self.open(k))
            view.pack_start(button,False,False,0)
        view.show_all()
    def create(self):
        self.open(str(time.time_ns()),True)
    def focus(self,w):
        screen=w.get_screen()
        monitor=screen.get_monitor_at_window(self.tile.win.get_window()) if self.tile.win.get_window() else 0
        others=[]
        w.connect('destroy',lambda *_:[v.destroy() for v in others])
        def paint(win,c,pix):
            if pix:
                c.save()
                c.scale(win.get_allocated_width()/pix.get_width(),win.get_allocated_height()/pix.get_height())
                Gdk.cairo_set_source_pixbuf(c,pix,0,0)
                c.get_source().set_filter(cairo.FILTER_BILINEAR)
                c.paint();c.restore()
            c.set_source_rgba(.04,.05,.1,.48 if pix else 1)
            c.paint()
            return False
        for i in range(screen.get_n_monitors()):
            g=screen.get_monitor_geometry(i)
            win=w if i==monitor else Gtk.Window()
            if win!=w:
                others.append(win)
                win.set_accept_focus(False)
                win.connect('delete-event',lambda *_: (w.close(),True)[1])
            try:
                shot=Gdk.pixbuf_get_from_window(screen.get_root_window(),g.x,g.y,g.width,g.height)
                pix=focus_image(shot)
            except (GLib.Error,RuntimeError):pix=None
            win.set_app_paintable(True)
            win.set_decorated(False)
            win.set_keep_above(True)
            win.set_skip_taskbar_hint(win!=w)
            win.move(g.x,g.y)
            win.set_default_size(g.width,g.height)
            win.connect('draw',paint,pix)
            win.fullscreen_on_monitor(screen,i)
            if win==w:
                w.get_child().set_size_request(min(680,max(260,g.width-80)),min(490,max(180,g.height-100)))
        for win in others:win.show_all()
        signal=screen.connect('monitors-changed',lambda *_:w.close())
        w.connect('destroy',lambda *_:screen.disconnect(signal))
    def read(self,key):
        page={'title':'Schnellnotiz','important':False,'body':''}
        path=self.folder/(key+'.json')
        if key!='first' or path.exists():page=json.loads(path.read_text())
        if not isinstance(page,dict) or not all(isinstance(page.get(k),str) for k in ('title','body')) or type(page.get('important'))!=bool:
            raise ValueError('Notizformat')
        return page
    def open(self,key,new=False):
        if self.windows:
            next(iter(self.windows.values())).present()
            return
        page=dict(title='',important=False,body='') if new else self.read(key)
        if key=='first' and page['title']=='Schnellnotiz':page['title']=''
        w=self.windows[key]=Gtk.Window(title=page['title'] or 'Neue Notiz')
        box=tool_box(w)
        box.set_border_width(0)
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.get_style_context().add_class('note-sheet')
        line=Gtk.Box(spacing=8)
        title=Gtk.Entry(placeholder_text='Überschrift',text=page['title'])
        pin=Gtk.ToggleButton(label='★ Wichtig')
        pin.set_active(page['important'])
        line.pack_start(title,True,True,0);line.add(pin)
        box.pack_start(line,False,False,0)
        body=Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        body.set_pixels_below_lines(4)
        if key=='first':body.set_buffer(self.tile.buf)
        else:body.get_buffer().set_text(page['body'])
        sw=Gtk.ScrolledWindow()
        sw.add(body);box.pack_start(sw,True,True,0)
        status=Gtk.Label(xalign=0)
        footer=Gtk.Box(spacing=8)
        footer.pack_start(status,True,True,0)
        footer.add(tool_button('Fertig',w.close))
        box.pack_end(footer,False,False,0)
        title.connect('activate',lambda *_:body.grab_focus())
        def escape(_,event):
            if event.keyval==Gdk.KEY_Escape:
                w.close()
                return True
            return False
        w.connect('key-press-event',escape)
        def save(*args):
            buf=body.get_buffer()
            label=title.get_text()
            info=dict(title=label,important=pin.get_active(),body='' if key=='first' else buf.get_text(*buf.get_bounds(),True))
            if new and not any(info.values()) and not (self.folder/(key+'.json')).exists():return False
            try:
                glass.write(self.folder/(key+'.json'),json.dumps(info,ensure_ascii=False))
                if key=='first' and getattr(self.tile,'error',False):raise OSError()
            except OSError:
                status.set_text('Speichern fehlgeschlagen · Bitte Text sichern')
                return True
            status.set_text('Lokal gespeichert')
            w.set_title(label or 'Neue Notiz')

            page.update(info)
            return False
        title.connect('changed',save);pin.connect('toggled',save)
        if key!='first':body.get_buffer().connect('changed',save)
        w.connect('delete-event',save)
        w.connect('destroy',lambda *_:(self.windows.pop(key,None),self.reload()))
        self.focus(w)
        w.show_all();w.present()
        (body if page['title'] else title).grab_focus()

class ClockTools:
    def __init__(self,tile):
        self.tile=tile
        self.elapsed=0.
        self.started=None
        self.win=None
    def show(self):
        if self.win:
            self.win.present()
            return
        w=self.win=glass_window(Gtk.Window(title='Uhr · Stoppuhr'))
        w.set_position(Gtk.WindowPosition.MOUSE)
        w.set_default_size(330,-1)
        w.connect('destroy',self.closed)
        box=tool_box(w)
        self.face=Gtk.Label()
        box.add(self.face)
        row=Gtk.Box(spacing=8,homogeneous=True)
        self.go=tool_button('Pause' if self.started is not None else 'Start',self.toggle)
        row.add(self.go)
        row.add(tool_button('Zurücksetzen',self.reset))
        box.add(row)
        if hasattr(self.tile,'helper'):
            row=Gtk.Box(spacing=8)
            mins=Gtk.SpinButton.new_with_range(1,180,1);mins.set_value(5)
            row.add(mins)
            row.add(tool_button('Min. starten',lambda:self.tile.helper.timer(mins.get_value_as_int())))
            row.add(tool_button('Stopp',lambda:self.tile.helper.timer(0)))
            box.add(row)
        box.add(Gtk.Label(label='Größe der Desktop-Uhr',xalign=0))
        slider=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,48,520,1)
        slider.set_value(load().get('dialHeight') or self.tile.win.get_size()[1]/1.06)
        slider.connect('button-release-event',lambda *_:commit(dialHeight=round(slider.get_value())))
        slider.connect('key-release-event',lambda *_:commit(dialHeight=round(slider.get_value())))
        box.add(slider)
        box.add(tool_button('Automatische Größe',lambda:commit(dialHeight=0)))
        self.tick()
        self.source=GLib.timeout_add(100,self.tick)
        w.show_all()
    def closed(self,*args):
        self.win=None
        GLib.source_remove(self.source)
    def toggle(self):
        if self.started is None:self.started=time.monotonic()
        else:
            self.elapsed+=time.monotonic()-self.started
            self.started=None
        self.go.set_label('Pause' if self.started is not None else 'Weiter')
        self.tick()
    def reset(self):
        self.elapsed=0.;self.started=None
        self.go.set_label('Start');self.tick()
    def tick(self):
        t=self.elapsed+(time.monotonic()-self.started if self.started is not None else 0)
        m,s=divmod(int(t*10),600)
        remaining=self.tile.helper.remaining() if hasattr(self.tile,'helper') else ''
        self.face.set_markup(f'<span font="Monospace 26">{m:02}:{s//10:02},{s%10}</span>'+('\nTimer   '+remaining if remaining else ''))
        return True

class Tile:
    def __init__(self,key,paint):
        self.key=key
        self.win=w=newwin()
        self.drag=None
        self.paint=paint
        self.clock_stamp=None
        self.clock_previous=None
        self.clock_started=0.
        self.clock_animating=False
        w.set_title('EVMS · '+NAMES[key])
        w.connect('draw',self.draw)
        w.connect('button-press-event',self.press)
        w.connect('motion-notify-event',self.move)
        w.connect('button-release-event',self.drop)
        self.day=datetime.date.today()
        self.editing=False
        if key=='clock':self.tools=ClockTools(self)
        if key in ('note','calendar'):
            w.set_accept_focus(True)
            self.box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
            self.box.set_margin_top(43)
            self.box.set_margin_bottom(20)
            self.box.set_margin_start(20)
            self.box.set_margin_end(20)
            w.add(self.box)
            css=Gtk.CssProvider()
            css.load_from_data(b'window.evms-tile textview, window.evms-tile text, window.evms-tile viewport, window.evms-tile scrolledwindow {background: transparent; color: white; font-size: 14px;} window.evms-tile entry, window.evms-tile button {padding: 3px; min-height:22px; min-width:20px; font-size:13px;}')
            w.get_style_context().add_class('evms-tile')
            Gtk.StyleContext.add_provider_for_screen(w.get_screen(),css,700)
            if key=='note':
                self.buf=Gtk.TextBuffer()
                self.saved=read_note()
                self.buf.set_text(self.saved)
                self.buf.connect('changed',self.write_note)
                self.pages=QuickPages(self)

            else:
                self.box.set_no_show_all(True)
                self.box.hide()
    def scroll(self,child):
        sw=Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        sw.add(child)
        self.box.pack_start(sw,True,True,0)
    def write_note(self,buf):
        value=buf.get_text(*buf.get_bounds(),True)
        if value==self.saved:return
        try:
            if read_note()!=self.saved:raise OSError()
            glass.write(NOTE,value)
            self.saved=value
            self.error=False
        except OSError:self.error=True
        self.win.queue_draw()
    def open_sheet(self,day):
        if getattr(self,'sheet',None):self.sheet.win.present();return
        self.day=day
        self.sheet=CalendarSheet(self,day)
    def agenda(self,day):
        self.day=day
        self.editing=True
        for child in self.box.get_children():child.destroy()
        line=Gtk.Box(spacing=3)
        self.when=Gtk.Entry(width_chars=5,max_width_chars=5,max_length=5,text='09:00')
        self.title=Gtk.Entry(width_chars=5,max_width_chars=9,placeholder_text='Termin')
        add=Gtk.Button(label='+')
        add.set_tooltip_text('Termin speichern')
        add.connect('clicked',self.add_event)
        self.title.connect('activate',self.add_event)
        for widget in (self.when,self.title,add):line.pack_start(widget,widget==self.title,True,0)
        self.box.pack_start(line,False,False,0)
        items=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        self.scroll(items)
        try:rows=events()
        except (ValueError,OSError,TypeError):
            rows=[]
            self.title.set_placeholder_text('Lesefehler')
        for row in rows:
            stamp,title=row
            if stamp[:10]!=day.isoformat():continue
            line=Gtk.Box(spacing=3)
            label=Gtk.Label(label=stamp[-5:]+'  '+title,xalign=0,ellipsize=3,max_width_chars=18)
            label.override_color(Gtk.StateFlags.NORMAL,Gdk.RGBA(1,1,1,1))
            label.set_tooltip_text(title)
            line.pack_start(label,True,True,0)
            remove=Gtk.Button(label='×')
            remove.set_tooltip_text('Termin löschen')
            remove.connect('clicked',self.remove_event,row)
            line.pack_end(remove,False,False,0)
            items.pack_start(line,False,False,0)
        self.box.set_no_show_all(False)
        self.box.show_all()
        self.title.grab_focus()
        self.win.queue_draw()
    def add_event(self,*_):
        title=self.title.get_text().strip()
        if not title:self.title.grab_focus();return
        try:hm=datetime.datetime.strptime(self.when.get_text(),'%H:%M').strftime('%H:%M')
        except ValueError:
            self.when.grab_focus();self.when.select_region(0,-1);return
        row=[self.day.isoformat()+' '+hm,title]
        try:
            rows=event_rows()
            if row not in rows:save_events(rows+[row])
        except (ValueError,OSError,TypeError):
            self.error=True;self.win.queue_draw();return
        self.error=False
        self.agenda(self.day)
    def remove_event(self,button,row):
        if button.get_label()=='×':button.set_label('Löschen?');return
        try:
            rows=event_rows()
            rows.remove(row)
            save_events(rows)
        except (ValueError,OSError,TypeError):
            button.set_label('Fehler');return
        self.agenda(self.day)
    def press(self,w,e):
        if e.button==3:
            items=[('Position zurücksetzen',lambda:commit(**{'pos_'+self.key:None,'place_'+self.key:None})),('Widgets verwalten',settings)]
            if self.key=='clock':items.insert(0,('Bahnhofsuhr wie auf dem Foto',photo_clock))
            popup(e,items)
        elif e.button==1 and e.type==Gdk.EventType.BUTTON_PRESS:
            if self.key=='note' and e.y<40 and e.x>w.get_allocated_width()-90:
                self.pages.create();return True
            if self.key=='note' and e.y>=40:
                return False
            if self.key=='calendar':
                if self.editing and e.x<55 and e.y<42:
                    self.editing=False;self.box.hide();self.box.set_no_show_all(True);w.queue_draw();return True
                if not self.editing and e.y<42 and (e.x<50 or e.x>192):
                    first=self.day.replace(day=1)
                    self.day=(first+datetime.timedelta(days=-1 if e.x<50 else 32)).replace(day=1)
                    w.queue_draw();return True
                if e.y>=42:
                    if not self.editing:
                        i,j=int((e.x-16)//30),int((e.y-63)//21)
                        weeks=calendar.Calendar().monthdayscalendar(self.day.year,self.day.month)
                        if 0<=i<7 and 0<=j<len(weeks) and weeks[j][i]:self.open_sheet(self.day.replace(day=weeks[j][i]))
                    return False
            self.origin=(e.x_root,e.y_root)
            self.drag=(int(e.x),int(e.y))
        return True
    def move(self,w,e):
        if self.drag is not None and e.state & Gdk.ModifierType.BUTTON1_MASK:
            w.move(int(e.x_root)-self.drag[0],int(e.y_root)-self.drag[1])
        return True
    def drop(self,w,e):
        if self.drag is not None and e.button==1:
            if self.key=='clock' and math.hypot(e.x_root-self.origin[0],e.y_root-self.origin[1])<5:
                self.drag=None
                w.target=None
                self.tools.show()
                return True
            xy=bound(int(e.x_root)-self.drag[0],int(e.y_root)-self.drag[1],*w.get_size(),rects())
            self.drag=None
            commit(**{'pos_'+self.key:list(xy),'place_'+self.key:None})
            w.move(*xy)
            w.target=None
        return True
    def update(self,data,d,rs,usage,note):
        k=self.key
        if not (data['clock'] if k=='clock' else enabled(d,k)):
            self.win.hide()
            return
        self.data,self.usage,self.note=data,usage,note
        if k=='note' and not getattr(self,'error',False) and self.saved!=note:
            self.saved=note
            self.buf.set_text(note)
            self.pages.reload()
        if k=='clock':self.data,wh=clock_layout(data,d,rs)
        else:wh={
            'calendar':(242,211),'storage':(242,118),'note':(298,207)}[k]
        if self.drag is None:
            xy=position(k,d,*wh,rs,data.get('clockTop',88))
            put(self.win,*xy,*wh)
        if k=='clock':
            stamp=time.strftime('%H:%M:%S' if self.data.get('seconds') else '%H:%M')
            if stamp!=self.clock_stamp:
                self.clock_previous,self.clock_stamp=self.clock_stamp,stamp
                self.clock_started=time.monotonic()
                if self.data.get('flip',True) and self.clock_previous is not None and not self.clock_animating:
                    self.clock_animating=True
                    GLib.timeout_add(33,self.clock_frame)
        if k=='clock':
            visual=(wh,self.clock_stamp,self.data,datetime.date.today())
        elif k=='storage':
            visual=(usage[0],round(usage[1]/2**30,1))
        elif k=='calendar':
            visual=(self.day,self.editing,file_stamp(EVENTS))
        else:
            visual=(self.saved,getattr(self,'error',False))
        if visual!=getattr(self,'visual',None):
            self.visual=visual
            self.win.queue_draw()
    def clock_frame(self):
        self.clock_animating=self.win.get_visible() and time.monotonic()-self.clock_started<.42
        self.win.queue_draw()
        return self.clock_animating
    def draw(self,w,c):
        W,H=w.get_allocated_width(),w.get_allocated_height()
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        ctx=cairo.Context(image)
        if self.key=='clock':
            data=dict(self.data,_clockStamp=self.clock_stamp,_clockPrevious=self.clock_previous,
                      _clockProgress=ease((time.monotonic()-self.clock_started)/.42))
            self.paint(ctx,W,H,0,data,False,0,True)
        elif self.key=='calendar' and self.editing:
            panel(ctx,5,4,W-10,H-11)
            text(ctx,'‹   '+self.day.strftime('%d.%m.%Y'),22,32,16,bold=True)
        else:
            card(ctx,self.key,W,H,self.day,self.usage,self.note)
            if self.key=='calendar':
                try:days={r[0][:10] for r in events()}
                except (ValueError,OSError,TypeError):days=set()
                for j,week in enumerate(calendar.Calendar().monthdayscalendar(self.day.year,self.day.month)):
                    for i,k in enumerate(week):
                        if k and self.day.replace(day=k).isoformat() in days:
                            ctx.set_source_rgb(1,.72,.26);ctx.arc(31+i*30,82+j*21,2,0,math.tau);ctx.fill()
        if getattr(self,'error',False):text(ctx,'Speicherfehler',W-108,32,12,(1,.5,.5,1))
        draw_shaped(w,c,image)
        if w.get_child() and w.get_child().get_visible():w.propagate_draw(w.get_child(),c)
        return True
OFFICE_PINS={'5':'writer','6':'sheets','7':'slides'}

def pin_valid(key):
    if not isinstance(key,str):return False
    if key in ORDER:return True
    if key.startswith('app:'):
        return key.endswith('.desktop') and '/' not in key and chr(0) not in key
    if key.startswith('local:'):
        parts=key.split(':',2)
        return len(parts)==3 and len(parts[1])==64 and parts[2].startswith('/') and parts[2].endswith('.desktop') and chr(0) not in key
    return False

def order(d):
    local=d.get('dockPins')
    if isinstance(local,list) and all(pin_valid(i) for i in local) and len(local)==len(set(local)):
        return local[:]
    v=d.get('order')
    if isinstance(v,list) and all(type(i)==str and i in ORDER for i in v) and len(v)==len(set(v)):return v[:]
    return ['start']

def pin_move(ids,keys,index):
    # Move existing links instead of creating duplicates.
    keys=list(dict.fromkeys(keys))
    index-=sum(k in keys for k in ids[:index])
    rest=[k for k in ids if k not in keys]
    return rest[:index]+keys+rest[index:]

def local_entry(path,expected=None):
    import hashlib
    if not path.is_file() or path.suffix!='.desktop' or path.stat().st_size>1048576:
        raise ValueError('Bitte ziehe eine App-Verknüpfung (.desktop) in die Leiste.')
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if expected and expected!=digest:raise ValueError('Verknüpfung geändert. Bitte erneut anheften.')
    f=GLib.KeyFile.new()
    f.load_from_bytes(GLib.Bytes.new(raw),GLib.KeyFileFlags.NONE)
    if f.get_string('Desktop Entry','Type')!='Application':
        raise ValueError('Wähle eine Anwendung.')
    app=Gio.DesktopAppInfo.new_from_keyfile(f)
    if not app:raise ValueError('Die Anwendung ist nicht verfügbar.')
    return app,digest

def app_pin(app,pins):
    command=app.get_commandline()
    for key in ORDER:
        if key in pins and pins[key][2] and command and pins[key][2].get_commandline()==command:return key
    aid=app.get_id()
    if command=='/usr/bin/evms-center --office-notes':return 'app:evms-office-note.desktop'
    for key,kind in OFFICE_PINS.items():
        if aid=='evms-office-'+kind+'.desktop' or command=='/usr/bin/evms-center --office-launch '+kind:return key
    browser=pin_key('',app.get_name(),app)
    if browser in BROWSERS:
        for key,(title,_,existing) in pins.items():
            if pin_key(key,title,existing)==browser:return key
    if aid and pin_valid('app:'+aid):return 'app:'+aid
    raise ValueError('Diese App hat keine installierte Verknüpfung.')

def drop_pin(uri,pins):
    file=Gio.File.new_for_uri(uri)
    if not file.is_native() or not file.get_path():raise ValueError('Bitte eine lokale App auswählen.')
    path=Path(file.get_path()).resolve(strict=True)
    app,digest=local_entry(path)
    for installed in Gio.AppInfo.get_all():
        if installed.get_id() and installed.get_commandline() and installed.get_commandline()==app.get_commandline():
            return app_pin(installed,pins)
    # Standalone launchers must already be executable and owned by this user
    # or the system. Pinning never executes them or changes permissions.
    if path.stat().st_uid not in (0,os.getuid()) or not os.access(path,os.X_OK) or path.stat().st_mode & 0o022:
        raise ValueError('Diese Verknüpfung ist nicht freigegeben. Wähle die App über „App hinzufügen …“.')
    return 'local:'+digest+':'+str(path)

def resolve_pin(key):
    if key.startswith('app:'):return Gio.DesktopAppInfo.new(key[4:])
    _,digest,path=key.split(':',2)
    return local_entry(Path(path),digest)[0]

def app_item(key):
    try:
        app=resolve_pin(key)
        if app:
            pix=None
            if app.get_icon():
                info=Gtk.IconTheme.get_default().lookup_by_gicon(app.get_icon(),96,Gtk.IconLookupFlags.FORCE_SIZE)
                if info:
                    try:pix=info.load_icon()
                    except GLib.Error:pass
            return app.get_display_name(),pix or icon('application-x-executable'),app
    except (OSError,ValueError,TypeError,GLib.Error):pass
    return 'Nicht verfügbar · erneut anheften',icon('dialog-warning'),None

def office_pin(kind,opened=False):
    return cached_office_pin(kind,bool(opened))

@functools.lru_cache(maxsize=8)
def cached_office_pin(kind,opened):
    name=next(row[1] for row in OFFICE_APPS if row[0]==kind)
    loader=GdkPixbuf.PixbufLoader.new_with_type('png')
    loader.write(office_icon(kind,opened=opened));loader.close()
    return name,loader.get_pixbuf(),None

OLD_OFFICE_NAMES={'writer':'EVMS Write','sheets':'EVMS XSheet','slides':'EVMS Present'}

def replace_factory_link(target,old,new):
    if target.is_symlink() or not target.is_file() or target.stat().st_size!=len(old):return False
    if target.read_bytes()!=old:return False
    mode=target.stat().st_mode & 0o777
    glass.write(target,new)
    target.chmod(mode)
    return True

# Xfwm reads the theme from the user's data directory. The choice of theme
# and all settings below are confined to the private EVMS Xfconf session.
FRAME_NAME='EVMS-Graphit-1'
FRAME_CSS="""/* EVMS WINDOW KEYS 1 */
window headerbar.titlebar {
  background-image: none; background-color: #303033; color: #f5f5f6;
  min-height: 42px; padding-top: 0; padding-bottom: 0; padding-right: 0;
}
window headerbar.titlebar button.titlebutton {
  background-image: none; background-color: transparent; color: #f5f5f6;
  border: none; border-radius: 0; box-shadow: none; margin: 0;
  min-width: 48px; min-height: 42px; padding: 0;
  transition: background-color 100ms ease;
}
window headerbar.titlebar button.titlebutton:hover { background-color: #49494c; }
window headerbar.titlebar button.titlebutton:active { background-color: #606064; }
window headerbar.titlebar button.titlebutton.close:hover { background-color: #e81123; color: white; }
window headerbar.titlebar button.titlebutton.close:active { background-color: #ba1020; color: white; }
/* END EVMS WINDOW KEYS 1 */"""
LEGACY_FRAME_CSS=FRAME_CSS
FRAME_CSS=FRAME_CSS.replace('headerbar.titlebar button.titlebutton','headerbar button.titlebutton')
FRAME4_CSS=FRAME_CSS.replace(
    'headerbar button.titlebutton','windowcontrols.end button').replace(
    '/* END EVMS WINDOW KEYS 1 */','windowcontrols.end { margin: 0; padding: 0; }\nwindowcontrols.end button > image { background: transparent; padding: 0; }\n/* END EVMS WINDOW KEYS 1 */')

# Keep the known previous blocks for exact upgrades. User CSS outside them is not rewritten.
PREVIOUS_FRAME3=FRAME_CSS
PREVIOUS_FRAME4=FRAME4_CSS
EXTERNAL_GLASS="""
/* EVMS material on native application chrome only. Preserve editor and media canvases. */
window.background:not(.xfce4-panel) headerbar.titlebar {
  background-color:#303a49;
  background-image:linear-gradient(to bottom,#4b586a,#303a49);
  box-shadow:inset 0 1px rgba(255,255,255,.32),inset 0 -1px rgba(15,21,34,.34);
  color:#f8fbff;
}
window.background:not(.xfce4-panel) headerbar.titlebar button:not(.titlebutton):not(.suggested-action):not(.destructive-action) {
  background-color:rgba(255,255,255,.09);
  background-image:linear-gradient(to bottom,rgba(255,255,255,.10),rgba(255,255,255,.02));
  color:#fafcff; border-color:rgba(235,246,255,.24); border-radius:9px;
  box-shadow:inset 0 1px rgba(255,255,255,.10); text-shadow:none;
}
window.background:not(.xfce4-panel) headerbar.titlebar button:not(.titlebutton):hover {
  background-color:rgba(162,210,255,.32);
}
window.background:not(.xfce4-panel) toolbar,
window.background:not(.xfce4-panel) .toolbar,
window.background:not(.xfce4-panel) menubar,
window.background:not(.xfce4-panel) notebook > header {
  background-image:linear-gradient(to bottom,rgba(210,228,250,.15),rgba(87,125,174,.07));
  box-shadow:inset 0 1px rgba(255,255,255,.23),inset 0 -1px rgba(30,60,98,.12);
}
window.background:not(.xfce4-panel) toolbar button,
window.background:not(.xfce4-panel) .toolbar button,
window.background:not(.xfce4-panel) headerbar entry {
  border-radius:9px;
}
"""
def with_glass(style,gtk4=False):
    # GTK4 draws the shared window buttons in a separate windowcontrols node.
    extra=EXTERNAL_GLASS
    if gtk4:extra=extra.replace('headerbar.titlebar button','headerbar.titlebar > box > button')
    return style.replace('/* END EVMS WINDOW KEYS 1 */',extra+'/* END EVMS WINDOW KEYS 1 */')
FRAME_CSS=with_glass(PREVIOUS_FRAME3)
FRAME4_CSS=with_glass(PREVIOUS_FRAME4,True)

EVMS_GLASS="""
window.evms-glass {
 background-color:#222c3b;
 background-image:linear-gradient(147deg,#303a49 0%,#384961 25%,#202c40 65%,#263449 100%);
 color:#f6f9ff;
 box-shadow:inset 0 1px rgba(255,255,255,.14);
}
.evms-glass label, .evms-glass checkbutton, .evms-glass radiobutton,
.evms-glass combobox cellview, .evms-glass expander {color:#f0f5ff; text-shadow:none;}
.evms-glass notebook, .evms-glass viewport, .evms-glass scrolledwindow, .evms-glass stack,
.evms-glass flowbox, .evms-glass flowboxchild {background:transparent; border:none;box-shadow:none;}
.evms-glass notebook > header {
 background:rgba(14,24,40,.44);border:1px solid rgba(220,237,255,.21);
 border-radius:15px;padding:4px;
}
.evms-glass notebook > header tab {
 padding:6px 9px;border-radius:11px;box-shadow:none;border:1px solid transparent;
}
.evms-glass notebook > header tab:hover,.evms-glass row:hover {background:rgba(188,220,255,.13);}
.evms-glass notebook > header tab:checked,.evms-glass row:selected {
 background:linear-gradient(135deg,#446c97,#30517d);border-color:#85bcf6;
 box-shadow:inset 0 1px rgba(255,255,255,.2);
}
.evms-glass button:not(.titlebutton) {
 background:linear-gradient(to bottom,rgba(243,250,255,.16),rgba(210,228,255,.075));
 border:1px solid rgba(218,236,255,.24);border-radius:11px;color:#f8fbff;
 box-shadow:inset 0 1px rgba(255,255,255,.11),0 2px 4px rgba(7,14,26,.14);
 padding:6px 9px;text-shadow:none;
}
.evms-glass button:not(.titlebutton):hover {background-color:rgba(155,205,255,.19);border-color:#99c9fa;}
.evms-glass button:not(.titlebutton):checked,.evms-glass button:not(.titlebutton):active {
 background:linear-gradient(135deg,#47709b,#24548a);border-color:#98ccff;
}
.evms-glass button:not(.titlebutton):focus {border-color:#a6d9ff;}
.evms-glass button:disabled,.evms-glass label:disabled {opacity:.58;}
.evms-glass entry,.evms-glass spinbutton {
 background:#1b293e;color:#f7fbff;caret-color:#ffffff;border:1px solid rgba(205,229,255,.38);
 border-radius:10px;padding:6px 10px;box-shadow:inset 0 2px 4px rgba(0,0,0,.12);
}
.evms-glass entry:focus,.evms-glass spinbutton:focus {border-color:#a1d6ff;box-shadow:0 0 0 2px rgba(102,185,255,.25);}
.evms-glass list,.evms-glass treeview.view,.evms-glass menu,.evms-glass popover {
 background:#253449;color:#f7fbff;border-radius:12px;
}
.evms-glass row {padding:5px;border-radius:8px;}
.evms-glass menuitem:hover,.evms-glass treeview.view:selected {background:#315c89;color:white;}
.evms-glass textview,.evms-glass textview text {background:#f8fafd;color:#162338;caret-color:#174c95;}
.evms-glass selection {background:#3167ad;color:white;}
.evms-glass separator {background:rgba(218,234,255,.20);}
"""
@functools.lru_cache(maxsize=1)
def glass_provider():
    provider=Gtk.CssProvider()
    provider.load_from_data(EVMS_GLASS.encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,720)
    return provider

def glass_window(win):
    glass_provider()
    win.get_style_context().add_class('evms-glass')
    return win


def install_headerbars():
    for version,style in (('3.0',FRAME_CSS),('4.0',FRAME4_CSS)):
        folder=P/('gtk-'+version)
        if folder.is_symlink():continue
        css=folder/'gtk.css'
        if not css.is_symlink():
            old=css.read_text() if css.exists() else ''
            previous=PREVIOUS_FRAME3 if version=='3.0' else PREVIOUS_FRAME4
            new=old.replace(previous,style).replace(LEGACY_FRAME_CSS,style)
            if '/* EVMS WINDOW KEYS 1 */' not in new:new+='\n'+style+'\n'
            if new!=old:glass.write(css,new)
        settings=folder/'settings.ini'
        if settings.is_symlink():continue
        old=settings.read_text() if settings.exists() else ''
        lines=old.splitlines(keepends=True)
        if any(line.partition('=')[0].strip()=='gtk-decoration-layout' for line in lines):continue
        value='gtk-decoration-layout=menu:minimize,maximize,close\n'
        for i,line in enumerate(lines):
            if line.strip()=='[Settings]':
                lines.insert(i+1,'\n'+value)
                break
        else:lines.append('\n[Settings]\n'+value)
        glass.write(settings,''.join(lines))

FRAME_RC="""active_text_color=#f5f5f6
inactive_text_color=#bbbbbf
button_offset=0
button_spacing=0
full_width_title=true
frame_border_top=0
maximized_offset=0
show_app_icon=true
title_horizontal_offset=8
title_shadow_active=false
title_shadow_inactive=false
title_vertical_offset_active=0
title_vertical_offset_inactive=0
shadow_opacity=27
shadow_delta_height=1
shadow_delta_width=-4
shadow_delta_x=-4
shadow_delta_y=-5
"""

def frame_xpm(part,state):
    inactive=state=='inactive'
    bg='#38383b' if inactive else '#303033'
    ink='#bbbbbf' if inactive else '#f7f7f8'
    if state in ('prelight','pressed'):
        bg=('#e81123' if state=='prelight' else '#ba1020') if part=='close' else ('#49494c' if state=='prelight' else '#606064')
        ink='#ffffff'
    width,height=48,42
    if part in ('left','right','bottom'):width=height=4
    elif part.startswith('top-'):width=9
    elif part.startswith('bottom-'):width=height=9
    elif part.startswith('title-'):width=4
    elif part=='menu':width=30
    rows=[['.']*width for _ in range(height)]
    def rect(x,y,w,h):
        for i in range(w):rows[y][x+i]=rows[y+h-1][x+i]='+'
        for i in range(h):rows[y+i][x]=rows[y+i][x+w-1]='+'
    if part=='hide':rows[21][18:30]=['+']*12
    elif part=='maximize':rect(18,15,12,12)
    elif part=='maximize-toggled':
        rect(21,15,9,9)
        for y in range(18,27):rows[y][18:27]=['.']*9
        rect(18,18,9,9)
    elif part=='close':
        for i in range(12):
            rows[15+i][18+i]=rows[15+i][29-i]='+'
            if 0<i<11:rows[15+i][19+i]=rows[15+i][28-i]='*'
    elif part.startswith(('bottom-','top-')):
        for y in range(9):
            for x in range(9):
                if (8.5-x)**2+(8.5-y)**2>81:
                    rows[y if part.startswith('top') else height-1-y][x if part.endswith('left') else width-1-x]=' '
    palette=[f'{width} {height} 4 1','  c None','. c '+bg,'+ c '+ink,'* c #b9b9bd']
    return '/* XPM */\nstatic char * pixmap[] = {\n'+',\n'.join('"'+line+'"' for line in palette+[''.join(row) for row in rows])+'};\n'

def frame_assets():
    assets={'themerc':FRAME_RC}
    for part in ('left','right','bottom','top-left','top-right','bottom-left','bottom-right',
                 'title-1','title-2','title-3','title-4','title-5','menu','hide','maximize','maximize-toggled','close'):
        states=('active','inactive','prelight','pressed') if part in ('menu','hide','maximize','maximize-toggled','close') else ('active','inactive')
        for state in states:assets[part+'-'+state+'.xpm']=frame_xpm(part,state)
    return assets

def firefox_title(raw):
    import re
    key=b'browser.tabs.inTitlebar'
    entry=b'user_pref("browser.tabs.inTitlebar", 0);'
    if key not in raw:return raw.rstrip(b'\n')+b'\n'+entry+b'\n'
    return re.sub(rb'(?m)^user_pref\("browser\.tabs\.inTitlebar",\s*[012]\);$',entry,raw)

def chrome_title(raw):
    def unique(pairs):
        obj=dict(pairs)
        if len(obj)!=len(pairs):raise ValueError('duplicate browser setting')
        return obj
    obj=json.loads(raw,object_pairs_hook=unique)
    if type(obj)!=dict:return raw
    browser=obj.setdefault('browser',{})
    if type(browser)!=dict or browser.get('custom_chrome_frame') is False:return raw
    browser['custom_chrome_frame']=False
    result=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    if json.loads(result)!=obj:raise ValueError('browser settings')
    return result

def title_profile(path,convert,busy):
    # Only migrate an existing local profile, once. Never follow a link or
    # replace a file changed while we were preparing the new preference.
    import hashlib,tempfile
    done=P/'native-frames'/hashlib.sha256(os.fsencode(path)).hexdigest()
    if done.exists() or path.is_symlink() or not path.is_file():return False
    if busy():return True
    stat=path.stat()
    if stat.st_uid!=os.getuid() or stat.st_nlink!=1 or not 0<stat.st_size<16777216:return False
    raw=path.read_bytes()
    new=convert(raw)
    if new!=raw:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
            tmp=Path(out.name)
            try:
                out.write(new)
                out.flush()
                os.fsync(out.fileno())
                if path.is_symlink() or not os.path.samestat(stat,path.stat()) or path.read_bytes()!=raw or busy():return True
                os.replace(tmp,path)
            finally:tmp.unlink(missing_ok=True)
    glass.write(done,'1')
    return False

def browser_frames():
    import configparser,fcntl,re
    retry=False
    for name in ('google-chrome','chromium','google-chrome-beta','google-chrome-unstable'):
        root=P/name
        if not root.is_dir() or root.is_symlink():continue
        for profile in root.iterdir():
            if profile.is_symlink() or not re.fullmatch(r'Default|Profile [0-9]+',profile.name):continue
            try:
                retry|=title_profile(profile/'Preferences',chrome_title,
                                     lambda:os.path.lexists(root/'SingletonLock'))
            except (OSError,ValueError,RecursionError):continue
    for root in (Path.home()/'.mozilla/firefox',P/'mozilla/firefox'):
        ini=root/'profiles.ini'
        if not ini.is_file() or ini.is_symlink() or root.resolve()!=root:continue
        cfg=configparser.ConfigParser(interpolation=None)
        try:cfg.read(ini,encoding='utf-8')
        except (ValueError,configparser.Error):continue
        defaults={cfg.get(k,'Default',fallback='') for k in cfg if k.startswith('Install')}
        for section in cfg:
            if not section.startswith('Profile') or cfg.get(section,'IsRelative',fallback='')!='1':continue
            name=cfg.get(section,'Path',fallback='')
            if not name or Path(name).name!=name or name in ('.','..'):continue
            if name not in defaults and cfg.get(section,'Default',fallback='')!='1':continue
            profile=root/name
            if profile.is_symlink() or not (profile/'prefs.js').is_file():continue
            try:
                override=profile/'user.js'
                if override.is_symlink() or (override.exists() and b'browser.tabs.inTitlebar' in override.read_bytes()):continue
                if os.path.lexists(profile/'lock'):
                    retry=True
                    continue
                with open(profile/'.parentlock','ab',opener=lambda p,f:os.open(p,f|os.O_NOFOLLOW,0o600)) as lock:
                    fcntl.lockf(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    retry|=title_profile(profile/'prefs.js',firefox_title,lambda:os.path.lexists(profile/'lock'))
            except BlockingIOError:retry=True
            except OSError:continue
    return retry

# Use the existing Xfce daemons, not another background idle loop. The
# confirmed 60-minute profile is applied once; local edits afterwards win.
POWER_STATUS=P/'power-status.txt'
POWER_DONE=P/'.power-profile-265'
POWER_MODE=P/'power-mode.txt'
POWER_MODES=('display','lock','standby')
POWER_MANAGER='xfce4-power-manager'
POWER_PLUGGABLE='xfce4-screensaver'
POWER_PREFIX='/xfce4-power-manager/'
POWER_MINUTES=60

def power_status():
    try:return POWER_STATUS.read_text()[:600]
    except OSError:return 'Das 60-Minuten-Energieprofil wird bei der nächsten EVMS-Anmeldung geprüft.'

def power_mode():
    try:mode=POWER_MODE.read_text().strip()
    except OSError:mode=''
    # Resume failed on the target Mac mini. Use a display-only profile
    # until the owner explicitly chooses hardware suspend again.
    return mode if mode in POWER_MODES else 'display'

def power_button_guard():
    """Read-only proof of Xfce's low-level power-key inhibitor."""
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
        rows=bus.call_sync('org.freedesktop.login1','/org/freedesktop/login1',
             'org.freedesktop.login1.Manager','ListInhibitors',None,None,
             Gio.DBusCallFlags.NO_AUTO_START,2000,None).unpack()[0]
        for what,who,why,mode,uid,pid in rows:
            if 'handle-power-key' not in what.split(':') or mode!='block' or uid!=os.getuid():continue
            try:
                if Path(os.readlink(f'/proc/{pid}/exe')).name=='xfce4-power-manager':return True
            except OSError:continue
    except (OSError,ValueError,TypeError,GLib.Error):pass
    return False

def power_bus_names():
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    names=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus',
                        'ListNames',None,None,Gio.DBusCallFlags.NO_AUTO_START,2000,None).unpack()[0]
    return set(names)

def power_locker(names):
    if 'org.xfce.ScreenSaver' in names:return 'xfce'
    # Debian Xfce can use Light Locker instead of xfce4-screensaver.
    # Do not compete with another registered lock service.
    if 'org.freedesktop.ScreenSaver' in names:
        try:
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            pid=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus',
                'GetConnectionUnixProcessID',GLib.Variant('(s)',('org.freedesktop.ScreenSaver',)),
                None,Gio.DBusCallFlags.NO_AUTO_START,2000,None).unpack()[0]
            exe=Path(os.readlink(f'/proc/{pid}/exe')).name
            if exe=='light-locker' and Path('/usr/bin/light-locker-command').is_file():return 'light'
            if exe=='xfce4-screensaver':return 'xfce'
        except (OSError,ValueError,GLib.Error):pass
        return 'other'
    if 'org.gnome.ScreenSaver' in names or 'org.mate.ScreenSaver' in names:return 'other'
    return 'none'

def power_missing(names=None):
    if names is None:
        try:names=power_bus_names()
        except (OSError,GLib.Error):names=set()
    missing=[]
    if not Path('/usr/bin/xfce4-power-manager').is_file():missing.append(POWER_MANAGER)
    if power_locker(names)=='none' and not Path('/usr/bin/xfce4-screensaver').is_file():
        missing.append(POWER_PLUGGABLE)
    return missing

def power_can_suspend():
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
        result=bus.call_sync('org.freedesktop.login1','/org/freedesktop/login1',
             'org.freedesktop.login1.Manager','CanSuspend',None,None,
             Gio.DBusCallFlags.NO_AUTO_START,2000,None).unpack()[0]
        # Never schedule an operation that needs an unattended auth prompt.
        return result=='yes'
    except (OSError,GLib.Error,ValueError):return False

def power_setting(channel,prop,kind,value):
    args=['/usr/bin/xfconf-query','-c',channel,'-p',prop]
    expected=str(value).lower() if isinstance(value,bool) else str(value)
    old=sp.run(args,capture_output=True,text=True,timeout=4)
    if old.returncode or old.stdout.strip()!=expected:
        sp.run([*args,'-n','-t',kind,'-s',expected],check=True,capture_output=True,text=True,timeout=4)
        actual=sp.check_output(args,text=True,timeout=4).strip()
        if actual!=expected:raise ValueError('Energieeinstellung nicht bestätigt: '+prop)

def power_wait(test):
    for _ in range(12):
        if test(power_bus_names()):return True
        time.sleep(.25)
    return False

def power_setup(force=False,mode=None):
    import fcntl
    # Called only by the EVMS session (or its System page), without root.
    if os.environ.get('EVMS_SESSION')!='1' or os.environ.get('XDG_CONFIG_HOME')!=str(P) or os.getuid()==0:
        return 'Nur innerhalb einer normalen EVMS-Sitzung verfügbar.'
    if mode is not None and mode not in POWER_MODES:raise ValueError('Unbekannter Energiemodus.')
    selected=mode or power_mode()
    def status(msg,done=False):
        glass.write(POWER_STATUS,msg)
        if done:
            glass.write(POWER_MODE,selected)
            glass.write(POWER_DONE,'1')
        return msg
    try:
        P.mkdir(mode=0o700,parents=True,exist_ok=True)
        with (P/'.power-profile.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return 'Energieprofil wird bereits eingerichtet.'
            if POWER_DONE.exists() and not force:return power_status()
            names=power_bus_names()
            missing=power_missing(names)
            if POWER_MANAGER not in missing:
                # Disable the previous automatic suspend first, even if the
                # locker is missing. Arm a new suspend only after lock checks.
                power_setting(POWER_MANAGER,POWER_PREFIX+'inactivity-on-ac','uint',0)
                # A short press while the system is awake must not power off.
                power_setting(POWER_MANAGER,POWER_PREFIX+'power-button-action','uint',0)
                power_setting(POWER_MANAGER,POWER_PREFIX+'logind-handle-power-key','bool',False)
            if missing:
                return status('Noch nicht aktiviert · benötigt: '+', '.join(missing)+'. In der Zentrale → System → Energieversorgung installieren.')
            locker=power_locker(names)
            if locker=='other':
                return status('Vorhandene andere Bildschirmsperre erkannt. Automatische Standby-Aktion deaktiviert, keine neue Bildschirmsperre eingerichtet.')
            # Configure the lock before enabling an automatic sleep action.
            if locker in ('none','xfce'):
                for path,kind,value in (
                    ('/saver/enabled','bool',True),('/saver/idle-activation/enabled','bool',True),
                    ('/saver/idle-activation/delay','int',POWER_MINUTES),
                    ('/lock/enabled','bool',True),('/lock/saver-activation/enabled','bool',True),
                    ('/lock/saver-activation/delay','int',0),('/lock/sleep-activation','bool',True)):
                    power_setting('xfce4-screensaver',path,kind,value)
                if locker=='none':
                    sp.Popen(['/usr/bin/xfce4-screensaver'],stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True)
                    if not power_wait(lambda names:power_locker(names)=='xfce'):
                        return status('Bildschirmsperre konnte nicht bestätigt werden. Standby wurde nicht aktiviert.')
                locker='xfce'
            # The signed update only modifies the private EVMS profile, not
            # global logind, ACPI or other accounts. Light Locker follows the
            # native X11 blank timer and Xfce's lock-before-suspend request.
            can_sleep=selected=='standby' and power_can_suspend()
            screen_off=selected!='lock'
            for prop,kind,value in (
                ('lock-screen-suspend-hibernate','bool',True),
                ('dpms-enabled','bool',screen_off),('blank-on-ac','int',POWER_MINUTES),
                ('dpms-on-ac-sleep','uint',0),('dpms-on-ac-off','uint',POWER_MINUTES if screen_off else 0),
                ('inactivity-sleep-mode-on-ac','uint',1), # XFPM_DO_SUSPEND
                ('inactivity-on-ac','uint',POWER_MINUTES if can_sleep else 0)):
                power_setting(POWER_MANAGER,POWER_PREFIX+prop,kind,value)
            if 'org.xfce.PowerManager' not in names:
                sp.Popen(['/usr/bin/xfce4-power-manager'],stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True)
                if not power_wait(lambda names:'org.xfce.PowerManager' in names):
                    return status('Energieprofil gespeichert; Xfce-Energieverwaltung konnte nicht bestätigt werden. Erneut anmelden.')
            guard=('Kurzes Drücken des Einschaltknopfs wird von Xfce abgefangen.' if power_button_guard()
                   else 'Schutz des Einschaltknopfs noch nicht bestätigt; zum Ausschalten die Notch verwenden.')
            if can_sleep:message='60 Minuten · Sperren und Standby konfiguriert. Aufwecken am Gerät testen.'
            elif selected=='lock':message='60 Minuten · Nur sperren, kein Standby und keine DPMS-Monitorabschaltung.'
            elif selected=='standby':message='60 Minuten · Bildschirm aus; Standby nicht freigegeben oder nicht unterstützt.'
            else:message='60 Minuten · Sperren und Bildschirme aus. Rechner bleibt bewusst eingeschaltet.'
            if locker=='light':message+=' Vorhandene Light-Locker-Sperre am Gerät prüfen.'
            return status(message+' '+guard,True)
    except (OSError,ValueError,sp.SubprocessError,GLib.Error) as err:
        return status('Energieprofil nicht vollständig bestätigt · '+str(err)[:240])

def power_usb_status():
    # Report the USB endpoint and controller chain. No changes to sysfs;
    # some Mac firmware cannot resume from deep sleep despite enabled flags.
    devices={}
    state={'enabled':'aktiviert','disabled':'nicht aktiviert'}
    for interface in Path('/sys/bus/usb/devices').glob('*:*'):
        try:
            if (interface/'bInterfaceClass').read_text().strip()!='03':continue
            proto=(interface/'bInterfaceProtocol').read_text().strip()
            parent=interface.resolve().parent
            wake=(parent/'power/wakeup').read_text().strip()
            kind={'01':'Tastatur','02':'Maus'}.get(proto,'HID-Gerät')
            upstream=[]
            for host in parent.parents:
                if host==Path('/sys/devices'):break
                try:value=(host/'power/wakeup').read_text().strip()
                except OSError:continue
                if value in state:upstream.append(host.name+': '+state[value])
            devices[(kind,parent.name)]=(state.get(wake,'nicht auslesbar'),upstream)
        except OSError:continue
    rows=[kind+' ('+port+'): '+wake+(' · Verbindung: '+', '.join(upstream) if upstream else '')
          for (kind,port),(wake,upstream) in sorted(devices.items())]
    try:sleep=Path('/sys/power/mem_sleep').read_text().strip()
    except OSError:sleep='nicht auslesbar'
    return ('USB-Wecken: '+('; '.join(rows) if rows else 'keine auslesbare USB-Maus/Tastatur')+
            '. Schlafmodus: '+sleep+'. Firmware-Unterstützung muss am Rechner getestet werden.')


def install_frames():
    folder=Path(GLib.get_user_data_dir())/'themes'/FRAME_NAME/'xfwm4'
    if not (folder/'themerc').is_file():
        for filename,content in reversed(list(frame_assets().items())):
            glass.write(folder/filename,content)
    for channel_name,prop,kind,value in (
        ('xfwm4','theme','string',FRAME_NAME),
        ('xfwm4','button_layout','string','O|HMC'),
        ('xfwm4','title_alignment','string','left'),
        ('xfwm4','title_font','string','Sans 10'),
        ('xfwm4','titleless_maximize','bool','false'),
        ('xfwm4','double_click_action','string','maximize'),
        ('xsettings','Gtk/DecorationLayout','string','menu:minimize,maximize,close'),
        ('xsettings','Gtk/TitlebarDoubleClick','string','toggle-maximize')):
        path='/general/'+prop if channel_name=='xfwm4' else '/'+prop
        sp.run(['/usr/bin/xfconf-query','-c',channel_name,'-p',path,'-n','-t',kind,'-s',value],
               check=True,timeout=4,capture_output=True)
    install_headerbars()

def desktop_icons():
    # The EVMS session has a private Xfconf profile. Leave trash, volumes,
    # normal desktop files and their positions untouched.
    for key in ('show-filesystem','show-home'):
        prop='/desktop-icons/file-icons/'+key
        sp.run(['/usr/bin/xfconf-query','-c','xfce4-desktop','-p',prop,'-n','-t','bool','-s','false'],
               check=True,timeout=4,capture_output=True)

def file_launcher():
    # Keep an original menu entry; never replace an edited or third-party file.
    folder=Path(GLib.get_user_data_dir())/'applications'
    folder.mkdir(parents=True,exist_ok=True)
    file=folder/'evms-files.desktop'
    original='[Desktop Entry]\nType=Application\nName=Ordner System\nExec=/usr/bin/evms-center --files\nIcon=system-file-manager\nTerminal=false\nCategories=Utility;FileManager;\nStartupWMClass=evms-files\n'
    current=original.replace('Name=Ordner System','Name=Dateien')
    try:
        with file.open('x') as out:out.write(current)
    except FileExistsError:replace_factory_link(file,original.encode(),current.encode())
    return file

def files_factory(original):
    # Parse the factory entry only; retain its existing icon and metadata.
    f=GLib.KeyFile.new()
    data=original.decode('utf-8')
    f.load_from_data(data,len(original),GLib.KeyFileFlags.NONE)
    f.set_string('Desktop Entry','Name','Dateien')
    f.set_string('Desktop Entry','Exec','/usr/bin/evms-center --files')
    f.set_string('Desktop Entry','StartupWMClass','evms-files')
    return f.to_data()[0].encode()

def migrate_panel_office():
    folder='xfce4/panel/launcher-3/3.desktop'
    default=BASE/'defaults'/folder
    if default.is_file():
        orig=default.read_bytes()
        new=files_factory(orig)
        for previous in (orig,orig.replace(b'Name=Dateien',b'Name=Ordner System'),new.replace(b'Name=Dateien',b'Name=Ordner System')):
            if replace_factory_link(P/folder,previous,new):break
    # Only replace unmodified EVMS factory links in this user's Xfce profile.
    for key,kind in OFFICE_PINS.items():
        rel='xfce4/panel/launcher-'+key+'/'+key+'.desktop'
        target=P/rel
        default=BASE/'defaults'/rel
        source=Path(GLib.get_user_data_dir())/'applications'/('evms-office-'+kind+'.desktop')
        if not source.is_file() or not target.is_file() or target.is_symlink() or not default.is_file():continue
        if b'go.microsoft.com/fwlink' not in default.read_bytes():continue
        name=next(row[1] for row in OFFICE_APPS if row[0]==kind)
        f=GLib.KeyFile.new()
        for field,value in [('Type','Application'),('Name',name),('Icon',str(P/'office-icons'/(kind+'-classic.png'))),('Exec','/usr/bin/evms-center --office-launch '+kind)]:
            f.set_string('Desktop Entry',field,value)
        new=f.to_data()[0].encode()
        old=new.replace(('Name='+name).encode(),('Name='+OLD_OFFICE_NAMES[kind]).encode())
        previous=new.replace(b'-classic.png',b'.png')
        older=old.replace(b'-classic.png',b'.png')
        for original in (previous,older,default.read_bytes()):
            if replace_factory_link(target,original,new):break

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
    # Convert once directly, instead of compressing and decoding PNG data.
    image=cairo.ImageSurface(cairo.FORMAT_ARGB32,pix.get_width(),pix.get_height())
    ctx=cairo.Context(image)
    Gdk.cairo_set_source_pixbuf(ctx,pix,0,0)
    ctx.paint()
    return image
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
def glossy_icon(name,folder=False):
    import hashlib
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,72,72)
    c=cairo.Context(surface)
    def rounded(x,y,w,h,r):
        c.new_sub_path()
        for i,(a,b) in enumerate(((x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r))):
            c.arc(a,b,r,(i-1)*math.pi/2,i*math.pi/2)
        c.close_path()
    def shade(top,bottom,y=4):
        gradient=cairo.LinearGradient(0,y,0,66)
        gradient.add_color_stop_rgb(0,*top);gradient.add_color_stop_rgb(1,*bottom)
        c.set_source(gradient);c.fill()
    if folder:
        rounded(3,10,30,20,5);c.set_source_rgb(1,.70,.16);c.fill()
        rounded(3,16,64,45,5);shade((1,.78,.28),(.9,.56,.05))
        rounded(8,21,54,30,3);c.set_source_rgb(1,1,.97);c.fill()
        rounded(3,26,64,37,4);shade((1,.94,.62),(1,.73,.11),26)
    else:
        colors=[(.12,.48,.97),(.48,.25,.92),(.96,.27,.25),(.05,.68,.48),(.96,.52,.06),(.28,.34,.43)]
        base=colors[hashlib.sha256(name.encode()).digest()[0]%len(colors)]
        for r in range(3,0,-1):
            rounded(5-r,7-r,62+2*r,62+2*r,16+r);c.set_source_rgba(0,0,0,.065);c.fill()
        rounded(5,3,62,62,16)
        shade(tuple(.36+.64*x for x in base),tuple(.82*x for x in base))
        rounded(6,4,60,60,15);c.set_line_width(1);c.set_source_rgba(1,1,1,.35);c.stroke()
    # Rasterized EVMS glyphs, usable even with only the built-in PNG loader.
    masks={
        'display':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAPpJREFUaIHt2TEOgkAQBdC/xoo7WFhS68k4iFfhIvSUFtzB9tuQSNhlFwLLgPmvMXE1mQ+7kMwAIiKW3PgLkncALwC3/cuJ6gBUzrl39Fckax5XPa73EshwtCs/5NV2TfzhA6DNU8tsJYBiajEVoHXOPbetZxmSDYDH1HpoC52KAlhTAGsKYE0BrCmANQWwpgDWFMCaAlhTAGuprkTZdwUslbHFVIACkZbGEYS2ULd7FfN5tYXuQNV/rm0xDjtqW3T4Ovxqy49kM2jKZjtHp38KKYA1b0KTwvkTnKWHeN4EZi3mneB4E5iU02+h1Js4ZKv3xNi+z3mRP/EFJfou1LQwQEsAAAAASUVORK5CYII=',
        'xfdesktop':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAnhJREFUaIHtmD1rFEEYx/8TEoukC7YpLhYaU1golnZWWug32NLCa4Jfw4AgppL7ACInWKewv8YiBAS1OMRGFEGD4MvPInN3k7nZ3dnZu9sL7A+O3Z2XZ///2ee5fZFaWlpamsSMdoCOpH1JW83JiWIoac8Y81GSVp2OfUn3GpFUjet2e1+SVpyOZV95l7HW1ZwBJ5KOF6Mlmh1J635jnoFjY8yN+eqpBjDQJH3GrATGnitaA03TmAGgA/SBgf317b2oEnlFvAj8+86Z//dYzn0KNXkF9ux2dFMaOm3R1DYAbEt6bA8fGWPex8yzzzKV0iVELQPAhqTXkq7apmvATWPMl7rCYqlbA081ES9JHUkvgQs140aTbADIJGWBrluSnqTGrUqSAWBXp6vv8s/ZfwB0I2Nt23tAH7iUomcUaMCEQcG4DeCIs/SArtf2B7hTck4/1gfgYpK+CgZ6ntAjW8wCnnl93+3Vio0F8IZADc3EAJB5J/vhCgTWgENvzDtgMyKWy8HMDQC7VrBLFhi3aUW7HAJrJbH+esddL266AXLyfirIZPxl4Js3/nlRLEpqqK6Bnhd8nPcFJm4Dv715D4tiUVBDyQYoyfsSE/6q+mkSXUNJBojM+xITB+QzFYv8GnpbyQAV877AQGhVC2MBV5iuIZcoAz1vUmneFwjyVzW1hqIN/PImROd9gaDRK2T0qyPTNRRtwCerI74OhGuokoHKeT9LCNdQtIHkvJ8lnNbQ55CBvMfpE0mvJN01xvxciMoCjDFfJX0K9RW9Um5JegHMRVQCO6HGPAPrCnxIXUbcFBo2pqI6Y63uFfC/0ywrSd+PWlpaWubDfw1jfqe3x1CpAAAAAElFTkSuQmCC',
        'keyboard':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAASlJREFUaIHtmDEOgkAQRf8QKw5gYmFBSa0H0QN4CQ9i7S3wEnb0lhYW3sDK5FsgETdGYN3ssjivIctkk/nw+ZsBUBRFUf4ZIZkB2AGYh26mJxcAWyFZAFiF7saSQ4L4nnyT+cS4cQNwCtFJD3IAab0wBZxEZOm3n36QLAEs6nUSsBcnqIDQtAogmZEsSB5JbnzXWyFZ8kX5oV406neSM5/1tn6jt5AZo5/YPq9TAHsRuXquf6fNQkNjdBbqLGCwadTVQkNJo9FZqEsK1QwzjTSFAtPHQm/Q3SxdzbYiZ5vN1gJQNe9ilq6Hk7XN5v+1EF6p4cRCtputBTw9a/XaXRK9hVRAaMxvII/gNM6bC1NAisZPoxhIUMVYrFwmcJfnvvnp/FAURVHGwQOQO7VNM1wyFQAAAABJRU5ErkJggg==',
        'mouse':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAq1JREFUaIHtmT1v00AYx59DNGlFYaQUKkFSyncgCDIAM+KTVCnwJQplYmHqyxeIYEaoVYGpO0ht0gFURMckUpMy/BjOkS4X2/Gl57io/kmWzs7z9rfvIvs5kZyci43yGQyYEZEnIlIVkXkRWQh++iUiRyKyIyKflFJdn3nPDFAGtoAOo+kAm0Ap67oFKAJvgV6Cwm16wBpQzKr4G8C3mALbwPfgaMfYfQXmsij+MKSYfWAFWAzxWQReAAchfs2JiUBPG/vOnwDLwFQC/wJQA7ohTyL96YSe8yZ/gPshdiWgHhxDCxaoAMdWrNdpF19mcMGehBUf2NYNu3qETcV6Et0wsT4FbFl3bDnGds+w24uxq1kxN9IqfobB//kGUPAgYAq9+Pu0gemkdV1y0PBURK4Y5++UUqcO/qEopf6KyHvj0qyIPE7q7yLgoXX+0cF3FB+s82pSRxcBC8a4pZRqOPjGopTaF5GOcelWUl8XATeN8W8Hv6QcReSKxUWAOf87kVbj0zbGV5M6uQg4l6Qp4GfE2CuX0wosIisRY6+kJkApdSgiz9OK3ydfA1mTC8iaXEDWXCgB5vtP4ncVB64Z41ZSJxcBY70tOjAfkSuWcQXMAncdfGMB7on+EgvLFYuLgB3r/JmD7yjsWNseY2vQDa2W8fHdxEMjCt3oOhj3o9412abVAql5iPnSirnuo9aoZHcYbESdAo/OEM9ubPWAss+aw5KuWXfsGKiMEecBw63F1TRqthMX0Y1Yky66Kx3Z6DL8C+gutb2nsJvE3wvAHHoR2zSCOb0U4rMEvApsbJrA9YkUb4n4ElJMnw7wIzjitp52J168IaIIvGG415+ELrDKpKbNCCElYIP4raQ+bWAduO0jt+9t1mnRjdmq6Pcle5t1W0Q+n7tt1pyc/5h/90tKROtZlncAAAAASUVORK5CYII=',
        'editor':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAQhJREFUaIHt2EEOgkAMBdBiXHkHFyy9HgfxKlyEO7jgIHUzJloZsM2nzWBfYpwQUxjTIT8lSimlpjFzz8xj+fTRz6NWHvxl9L7/CVDjWlm7QGwg1FleKH18p9//zdvSRUOdLTMRDV3XPVZ/JXpaawLVqfk6Y8drISIayremhS6AOlvmt5o4zDwttZCX5lsIsYG5snaxdAa0hsr6mDiz06eIQwzNTs2/hRBZSMuanVyykJY2O2UWQrBmp32ykBaDs1PzLRSxAWh2QmQhrdjsxJllsCxnIHQOJDX/FrJkIa85kLRLFtp7DiRlFiLymwNJmCzEwXMgqfkWsmwgdA4kWbLQf82BUkpp1RNgk3bufA+ffgAAAABJRU5ErkJggg==',
        'session':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAA11JREFUaIHtmM1LVUEYxt9jKiUqJbqyIGtRizaR9GGFUQlRSbaMCKpF0Caiba3qj4i2YQVRKlkRWVFEi1IQTJIoEmmVpCmmhOL9tbhjTe+de++Z86EQPnBh5t55n49zzp0zMyLL+E8BNACd5tOw1H68YYwvoDMtnZK0iEVkXZ52okgzwKJgOcBSwzsAsDnJ2UXNVpvi8hUTawMmw8wuQJ81rq/AOHu2mgTafDyFvgPAFRHpEJFqHwFPVItIB3A5UVbgIrn4UOgR8rgDDYZL40JS5k8CGUV+H6gqUhcqgBlbBXQojXngRFzzG4FpRXwdCELUhg5gxgfADaX1s9BdDkPYowi7gBUh670CmJoS4K7SfBHmgrnITiuij8Aqj3rvAKauAviktE/5mg/49481D+z15IgUwNQ2Gc0FDHndBeCIugLtPgbiBjD1t5WHQz7FD1Tx1ggG4gbYpjyEW5ID5cCUVfjaV9zwxApgON5YHJNAmR7jehPvFpFKq/8winhCeGy1q0Vkux7gCtCk+k+TdOSJHtXfowe4Ati7p4yIDEYU/5qn7YMBEcHq5+zsSh1Fa632aBAEcxHFL+Vph0YQBL+AMRGpdXgTEXeAWqs9GkXYiA+LyPGo9Ra+yV9PdfpH1yM0Y7VXJmAgLuy3/7T+0RVgymoXXHEuEmwPU/pHV4Bxq10HVCRuKSSAShGpsb76oce4AvRb7VIRaUzYlw8aRcRe/fbrAa4Ab1VfvxcWEztV/13RCrOUmLFe4QPpeCsO4L3lYwYoD1vYrhZSO1L26vLQpDzc9CluVsVdKXrN56FbeQi/HyG7oRlSBOHX4zFB7n5kEN9tJdCqSD4Da1LybOvWAF+U9uGoZPo2viLsHymaXhnwLLHHl+yh07givJVGCLKz3x2lNQasj0vcAswp4ufA6mSs/znYeqI0ZoEDSQmcJxcjQGsC3McMl40McC4J77bQWXNVNLqBfRH49gOPHHyzwJlEzVuiLcCEQxRgALgKHMRxbgpUm/prZKdFFyaAllTMW0bqyR7uFsM02UdjhNzzVRfuAfWpmldBWoHeEMaKoRc4umjGHUF2kV07jXmYHjM1erXpDf9T3zwASkRki4g0i8gGye5jF/ay381nWEReishgEASZpLSXsYwY+A1tp8+Y1g20DgAAAABJRU5ErkJggg==',
        'panel':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAQFJREFUaIHt2T0OgkAQBeC3xorCG1hYUmvrpTiBJ/AqnsAb2FOayB1sn4UYEVZWw88s+r6GxNFkngyEXQAREUuu/gHJFYA9gOX47bQqAGTOuXPrt0geGK9Dvd+ZJ0Ns/3xVo7d54AdXAPkwvXwsBZC8K4YC5M65Tb/9fIfkCcD6Xd03QpOiANYUwJoCWFMAawpgTQGsKYC10HogLZ/HLaVtxVCABC2LiRj8/AhpTdyV1sR1JFe8b34dSW77rndG8lTZCWvcQvm6c3fpu/5tP5MfodBF7JOVxwWA3QD1bkKnbGx/P0J6Fhqab4SK0bv4XKM33xl43CVie9FR4NmbiEgkbrMbWLh40U4+AAAAAElFTkSuQmCC',
        'terminal-settings':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAO9JREFUaIHt2F8KgkAYBPD5olMEPQjpQ7foSkLX6Coeoc4RQQ/9oVtMDyqErbFqtavMD4LA2J1ZDT4EREREHEgmJIvqswqdp7MqeO1GMgudyWXm+bsFgH2sJZxIptXJcwx3wqkqcW2UeJBch87mTSVioRKxUIlYqEQsplIio3vsSENn89ZSovj1vr7T6LSN+hEa9Z9Y4UNR+FAUPhSFD2UM4a3tAssx4IDyrVztDmBjZkffDUgmAHYAlj0z1i4AcjM7+25cNE6+11s5xzpDvE23vtNo55P/l/mHa/nL962ZnXruUa/zlUdo4BoiIjIxT60ZCLBcPOevAAAAAElFTkSuQmCC',
        'accessibility':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAsJJREFUaIHtmD1rVEEUht+TmEJEiy0lIlsZBE1iIBgUf4BN/oJYpDRioYiNROsIQbDTwt78BEWUxBhBIhis8tHYiWwjJJrH4k7C3bmzn5m9s8U+MLA7c++c98w9c+Yw0oC0WC8mBSYl3ZZ02XVtSHptZmu9sBcNYAR4AuxT5AB4AYyk1tkQ4GlAuM9Cap1BgMnAym8B217fPjCRWm8B4Lkn9CFgbuy+N7aUWm8B4F1O4PaheDdmwG5u/G0su0OxJvIxM3o1d56YDnzL/T4PPHArb5IeSTrX4Nn+AJh2qTLPjmt59oDx1HqDkOX5VvRnGpWODrIFwgfZHvAYOBHTZq9KiQnVlxJfJb00s43YtgoOAFVJi5JOSlqTtCpp1cx+xTbeDKAi6apr05L+SLpnZlutXlwOfP4DYBN4BcwBl4DhiGKH3ZxzzsZmICEALPvvthuPJmnMtVuurwasSVpRh1/JW90ZZSt8pk0tBWH+5FVJS5JudDgpkn4oc2bFte9u7KITOuNEXwjZbkJN0ntJd/wQajiJC5EYhqUIC2Fm/0IPd5SFYn76HDVlyaLjUJSOmUbdVxqTNCXpmqTr7n+zEuWnpA+SPkr6IumTme0fR0dUgApwk/oSYsf1VVLraxtgPefAeq/s9KycLouBA6kZOBDCpdd8xqnErJ16DjAfKMTmU+tqC2AUqAUcqAGjqfW1pEE5fsib1PqaAsx6gnepvw8CmE2tMwhwiuwqsU6sKyF8p06n1lsAeNYoXAJhtZhSawFgnPqbiLoNC5wFfufG/wJTKTUfAQwBq94KF1ImcNd7Zp1+OBvaFdauo6XSaWi0CrXS6WZz0mSzlwpdpkcapNsyNEcT0a3z0YgRBt2EXxSAK2Sb9ZCuNiLFoq+csyGwcl2nQopld+HuMzqeA8c6jMgudT+X7UDVObFMdo/aV/MNKJv/lI7XXeWZqgcAAAAASUVORK5CYII=',
        'default-applications':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAjRJREFUaIHtmb2LFDEYxn+viMh1giAcWJwfJ2urnYUr2vsBgt1hY2V1hViIhWftH6CFpXZ7jY0ggmC3/aFyXLGeiIhiI34Uj8WOmMnOV2Zmd0bIr1nyJpM8zybzJtmFSCQS6RLzA5JWgAfA4cXLKWQCrJvZTmErSSP1l5Gvd0+Gh7598y4z2vaWPPAd2JqPlsoMgKW8yjIDW2Z2ul09YUgaA6fy6rOW0H9FNNA10UDXdG5A0hFNN8+RpqeAIMrS6FyRdBB4Dhx1wpdD+uhsBiTtBzZJiw+mEwOSDHgMnHHCX4HboX11NQP3gGtO+Tdw1czehHa0cAOS1oA7Xvimmb2o01+wAUkrTtY4FvjsEHjohe+bmR+rj6Sxc/4eZ9S794VdSasV+z0h6Yt3vn+SvA+19TRdQsvAyzITSbp8Bhxwwq+B62amJgLqGLgFfHDKhSZy0uU2cMnMftQYP0WwATN7BwyBXSe8DLySdNJtmyyPR6TT5Tfgopl9DlZbhbI157Q7Lum9t6Y/uiYkbXj1vySdn4eeWg8UmZC0plluhIifu4Gk/aqm2cg38dOLbYSKr6Kn8UZmZm+Bc6Rf7EPAPqf8FLjbdKwsWtmJc0z8pZV0mUdrR4nExJB0dtoBrrSRLvNo9SyUpNizTPP+JnDBzD61OYZP6xcaM9sm8FLShM6vlE2JBrqm7B0YVNr95sugqLLMwBIFP6z2gawlNFm4iurMaMuagfXks29/dEz4py0SiUR6wh9/clAWnT2dwgAAAABJRU5ErkJggg==',
        'workspaces':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAN5JREFUaIHtmDEOgzAQBPeiVPwhRUrXyct4SL7CR9JTUvCHtJeGSFFiyYexfULsNEgIxixYslmAkGMjvydU9QrgAeCS6ZwB9CIytfD+oaqDbmdo5T1FMuS+oZSjivecuOEFYDTKA4DOeG0xbyrAKCJ3yyiq+gRwMz5UMW9sCu0KBvCGAbxhAG8YwJvUShyWldBCWDFuMW8qQAf79mANxbyxKTQX8MYcVbyxL9Avx00/Hg29hBwathLW9qCWl63EF2wlcry7340ygDcM4A0DeMMA3rCVyIStxAe2EoTsnDdJrnHeBVbOgQAAAABJRU5ErkJggg==',
        'xfwm4':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAQ9JREFUaIHt2DFuwkAUhOH/ISoOkC4FpesgcY1wgFyCg1DnFrkAbbr0lBQucoO0k8aYFfJKXsB5K/K+xsi20IzX65UNIYQQ/jM7/ZC0BHbAs1+cUVpga2ZHgHlyYAe8ukQq89JtNwCz5EDtVz7VZ51nTvgBDn+TZbQGWFzuzBU4mNlq2jxlJH1xvn16s4Fzc3+wlPQh6VPS213T3SA3AkPSSb6WtDez7wkyFRk9ArUqGYFtt30C3mu4+lBQoFs4NhNmuUquQNPN+po0QztzBRYMPLJq9LCTOFbie7t5Ja5VFPAWBbxFAW9RwFsU8BYFvEUBb/FO7C29hVq3FOX6rOkInD5c1f6ZveWcNYQQnP0CV1I5Q7+FifMAAAAASUVORK5CYII=',
        'appearance':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAA8lJREFUaIHtmU9sFVUUxr9jCYiUukZgV9oa/4SEJmo1JOxwYQA1QdFAomHDyhBgg2GBiTGyMnFhiBpFo0AA40Z3ipGCCd2p1BZ30rimRVq07c/FTMN5992ZN/N6X42h3+qeM+fe830zd+6de0ZaxjLubViqgYAHJD0taVBSv6T1krrzy7ckTUgakzQiadjMbqfK3TaALuB54GvgDtVxJ++zC+j6L4gbsA+4XoN0EcaBV4Fks6EV+QFguAWpf4BZZ8/mvjL8CPR1mvweYCqSfB64BLwBbAZWAiPu+kju2wy8VyJiEnipU+SP5EQ95oDPgEci8Q0CnP8r55+OjDkPHO4E+RDXgCdL+hQJCJ/MEPBbZPw0IsimTXiXzgBrWvSrJCD3dQPnIk9i92LJD9A85z8A7qvQt7KA3N9L9g54TAKbyvIUEiFb1j7S3c1Iks5KOmBm860EtIETktYGvrWSPqRkiS27k3slDTl7VNJrHSIvSRsL/Fsl7SnqFBVAtju+6Vzzysj/1Ta9epiUhLOPUbBjFz2BHZJ6nf2Fmf2UiFwVXJd0xtl9kp6LBRYJ2OfaSHonDa9aeDuw98aCmgTky+N257psZr8mJFYJZvazJP/UnwVWh3GxJzAkaaWzzyXmVgfnXft+NS4qkuICBgP7YkJCdfFdYIfcogIGXHtW0rWUjGriF0lzzu4PA2IC1rn2hJn9nZpVVeS5J5zroTAmJsDvvJOpSbUBzyHcqUt34v8FYgKmXLtnqYiU4EHXngovxgT86drrgVXJKVVEntvP+4kwJiZgzLVXSHo4Ma86eFSS/wYaDwNiAkYCe1tKRjUR5r4aBsQEDEvyS+eLKRnVhM89I+lyGNAkIK+YfetcTxE5tHcawOOSnnCub8xsJowrWkY/dW2TdDQht6oIc56q3JOsZDgeHLCbPqRajFH3TOz9N2ksJIwWncOjTjObk/SWd0n6GOiOxXcAPWosPB8vOsqW7cSfS7rk7H5Jn1SpSLSJPwr8FyWdbmtEoC9S6ji5hGWVm0BvPEOGUiJmNi5pvxoP2PslnQWaPqzaBdAj6V01fqwh6XUz+z1FgsM0Ywx4pqRP1dLiVhoXjAUcXDTxiIhYIfZL4LEaAnxxd6ZgzLTkXfLdkXm6gCvAIWAL8fL6qvza+wX9IZvzL3SEvBOxCfihhARkPzTCHxyzBbEL+J4WL2xKEQa8QvYeLBajwMss1S+mQEgXsBO4QPazoiqmgfPADha5r6T8zbpaWd1mUFkpcIPuLotTkm4o+56/KumKmU2nyr2MZdzL+Bf2NdBGBk8HlwAAAABJRU5ErkJggg==',
        'color':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAA+dJREFUaIHtmcFvVEUcx78/Ii0E9WgBOYC0yL9Am8gBORFioifjH0Eo4tl4RNSLF09QiHrSRM9GICA3vUpDWzlYGnrs1nRXk348zFuZnTfz3sx2Sw/uN9nk7Xvz/f1+M2/ezOftSmON9f+WjTIYcFDS25LOSjoi6Vh16U9Ja5LuSfrJzLZGmXfHAt4AbgGbtGsTWABO7HXdAiaBz4FeRuGhesBnwOReFX8YeNhQ4Abwe/XpNLT7BZjai+L/iBTzGJgHTkY808AVYCniW3lhncBNm3Dkt4BLwP4M/wRwGehG7sTuTyfgiyDxM+DMEHFmgfUg1vXdqNlPeiIYua1hivfinQni9WLTb2TCLZW+Lo0g5nwQ8+YISo0mOsjgOr8MTIwg7n7cw99XBziQ699XkOu8pEPe9y/N7O8Cf1Rm9o+kr7xTL0s6l+sv6cBbwfcfC7xt+iH4fjbX+FJBkqPe8bakT4Ai1qGZlbb1fEBfL6irXTjWWSRPNdahjJUAHjEKVmI0rLOrrJTEaeCwpO8lpdb5jqTV6viY3MNXolz/Q0nvmtmz7MikWcfXdOBpYp2+oqwEnGrJlc9KpFlnITh3JeF/BViLFLEKREcZuBq0XWBYViLBOtQ3siUiG1nE76vGOji4W/badIADDMNKuNXCf+AGWIf6Xbic4fdHskuwuuCmna8b3rXZNn/YgUbWwcFcLwg42+SngXWAuUi840HOPFaiPkUeE+F73NLma70aqaif9BSZoz5FrkXyRf2xDlwMgs0nOjqJe6B8dYHbKT/wYXDtNvW94T4JOIz4L8QaXQ8aJbkcmMItbU066bWfaWm7ArzWkC/01+6UgG+8BhupYEEnHjQUtYlDgkc0I8T9puK9fP4PA1/HGtz1Giy2Baw8k8Cn1NfsHHWBa2S+UzDIYnf6532cJnGclJn1zOyqpNOSsjpdaVHSaTP7aKfvFD5Or3nHR0qCmNkT4DdJb1antiV9q0Fcfl/PB+xXM3tSWKuP80/7B34HVr3jV4FpM1sqSOD790n6uO8HTkn6ING2VZXfx5D//P4Uuhf43ilJ0uIPY90tjN3urx7IDe9BWaHgh6aUH7cR+YRa9NJe5KeFdTKS1fw0sE5mzHw/LayTkSzmb2SdlnitrBQzRVmnIGno91XfQZuLb2WlmDHFOvNkbDoM8UIT+Cdw7JPNSrEgKdZZroLPRDwzuDerJkYa1p9kpaaX+ilJ30maSzT5S26DktyGdSjRLqVc/wNJ75nZemH8kbHOC2Glto4cB27S/FdRXx3gBt5qsVN/k4r+ZsVtIOfkfho8qkHWeSq3Q/5sZt3d8I811lh1/Qt7Is0HJwUihAAAAABJRU5ErkJggg==',
        'mousepad':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAQxJREFUaIHtmTEOwjAMRb8RU+/AwNgZDgJX6UG4Si/SvSND78BqBlokkKrGcRJT6rd0sRP/xvJXU8Bxtg0tBTDzEcANwCF/OR8MABoiuqtWYeaW7WiX6tsFaCj95kV774ULPgD0cbUEUwOoQoOlAnoiOgtzRDBzB+AUGh/SQj+NC7DGBVgjnUJvEjq0ynGjBeBV/EWRPzGNzGtM8nZbCEAzPpO0UGxytICxZ6OOPSWrbyEXYI37gCJ/wn0gFveBFKy+hVyANSV9IM1N2xclfUA17+fYbgtB7gOqeT+H+4A1LsAaF2CNdArV4/19TmpJsFRABcHPhxKEtNCQvQrF3iEnkOrLS0oW53acf+MJYJW0AQiaMlUAAAAASUVORK5CYII=',
        'thunar':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAVJJREFUaIHtmDFKA0EUhr8XrFLaBASLFAbW1gNovIFXCXgL8So5gKCgbfqAUSzWgCew/S12EydLlrjZ2YzF+5odHrtv3r/zz4MZcBzHcRwnHbYaSBoC98Dpnrly4NbM3mIU1hhJU7VnKWl0yLp7wXjfPx9yAjxLOo+Q608c1cS/gXmDPEPguBwPgAdJYzN7bVNcIyTNAivMGn57JumzYqevQ6xEb/cruzGzBTAGlkF4ADx2LaLOQo0xs4Wka+CJYi9AIeJF0keseSi63cTMNnO2sVAlz6jsRl0yXc0XxUIh5ca9YtNOsVl3zGgWCintdAncEac9A2RAvxrsRACAmb0DN7Hylba+qMajW+jQuIDUuIDUuIDUuIDUuIDUuIDUuIDUuIDU1J3IsjYH+47ItgXrBPTZcnz7j4QWypNV0Zx1reEKTMpnrFuErsj5rdVxHCcxPwZ+IWjfFcpxAAAAAElFTkSuQmCC',
        'go-down':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAARtJREFUaIHtmEEKwjAQRQePIbgo1S68fI/QC/QWVfAW4yaBOiRtJulkos6DgoUm/79E0AbA+FEQsUPE0V2ddh82rrhnlMo5SU0MAJfI50ORFKiCCWhjAtqYgDYmoI0JaGMC2piANiagjQloExUgpwrXmqVcfl90qkFOFZ6IODDHz6vxM3Ps4DJ3TzVSv0JnAJi4Ejm4jMllFk10I6vA2omcHQisvM/sSyQeZMIXIt6PFijJEpmYIyBWviQgVUC8fG5QikC18jmBewLVy3ODtwTUynMKxATUy6cWCQk0Uz5Fggo0V34lEfv1XFb3S+QZ8b8mSURWdwv9ladEdiJEOytPSZBot7xnQ6L98p6AxPeU9+DnK2H1V1LD+BfeIRch4GoHOroAAAAASUVORK5CYII=',
        'text-x-generic':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAX5JREFUaIHtmb1KA0EQgL8RK0ubQMAiRQRtfYLzCfRVAr6Eha/iAwgW1ukFFSzOiJWl7Vh4xr2TI7s3E/YC+zUXlv37spOZPQKFvMimDqo6A26AI+e1a+BKRF6c522jqre6PVaqemzZ315EH+9vPmQKPKjq6dAJ9hP7fwGPQxcLmAGHzecJcKeqlYg8OczdRlWXwZEvneacq+pbJ5w+hpxETAi5IyLPQAWsguYJcJ8qkUUA/CSyCYCPRFYBsEtkFwCbxCgEYC1xDrwHzb8pdt43bjQCAE0dqGhLTIHrvjGjEoCWxGfQ3HsbGJ0ArCVeY/qOUiCFIpCbnRdIvU7/w+GNrQYWIhL1o+1iFuBn8xeG8WfN83LI4BJCwKJ5mkJo6OJmgSZ2Bx2/BzsfQkUgN6UOUOqAjVIHSh0wUgRyk6MOmPJ+lxx1wJT3u5QQIr0OmPJ+l1IHcpN6Aide/5PFrBXTKVXggL8sMgpiQqje+i4207uHmBOw3jatuGatgjffxiXvW8Fv0PkAAAAASUVORK5CYII=',
        'audio-x-generic':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAnJJREFUaIHtmT1rFFEUhp8jFrqCrSKuRrRJY6GlCAomaQQR1Jj8DCGV6WxjCn9BrDaWVpIouJB2G7UyBKKYVIKN4EfhvhZz1cndOzuzu3dmCueBhcvsmfec9953vxJoaPi/sboH8JFkwEVgFrgO/AQemNluqP5whbNlIukkycAz7nEiUHY7dG8tBiQdBa4AN9zjEsPT0M56ohIDXixmgKvAkRjapRkoGIuB24B3wEvgDnA274ZoBsaIxR8+A13gFfDCzD45vWtUYUDSOeAJydBFYvED2CLZ5U3grZlp3P4xTmAVuDnk+XQsNoEtM/seoS8Qx0DoHSIYizKI/SLeJXm/nigWoxDbwBczexNZcyiHqmxWBo2BumkM1E1joG4aA3VT209KSS2Srx2zwBRwzCuZLqJT10/K+8Bj4NSkWpVHSNIy0CHC8FDxCUiaBx55l/vADvDVuz4NtPI0cw3EyqrTWfUud4AlM9sP1PeAy3m6Qw3EzCrJJqR1Oma2OKlo5msgdlaBudS6DyzFEA2eQBlZBc6k1juh2IzDgIGysjoGx1Nrf9P+EopQMKsRduxjan1B0umsQklt4HzGvQcIGSglq8CG13fF/ckxxIo320ZG3SCSuvrH+wL1vVR9b0hdS9K+DrKePglJbUnPvJo9F+vSDGyn6l/n1M5L6nsD/nIa226dpi/pbuHhXZOnnvjQrHpN1wroLwdMhOhLejjS8K7Boie0roysavC4Fwr2uKckGlnsjbzzKfFKsur6LEhaUxLbrlsvjKKTJV5+VstGZWe1ClRmViOR+x8Ul8dbJB9wU+7yB5IPl+dm9q2s4RoaGvL5DQ6ZubopyIzsAAAAAElFTkSuQmCC',
        'video-x-generic':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAghJREFUaIHtmM9qE1EUxn9f6aLkGZpFVzZ0JWoR1GcQl9r6EHbT7owrtYI+hLYui68gCrYEXBXrykX6BoXQ3eciMzKdzDTXTjo36P1ByDA559zz3T/knAuJRCKR+J9R/mB7BXgLdFsaewhsSfo1k2i2D9w+B03zXig8tzXzRYLHtH3X9qdsolfy94s19iPgR9PsaugBnVBj213gFfCYwpYHHpUNB4WlHcwi05qEgsax3bG9bfusYuv98atbgWjYFrABvASWp9nPlQDbd4B3wL1Qn4XpJteP7a7tPeCQyeRHwAvguMo3toAl233gBHjCxUNqYB9YldQHzqsCxN5Ca9mnzAB4JunLtACxV6DMKfAUWA9JHuKvQM4IeAPsShr9jWNsAQY+AjuShlcJEFvAd0kbTQLEPgNuGiC2gMYkAbGJLUDTTS4ntoCbtveymv9KxBYgxjXQie2+7eBGJye2gJwO8Bz4aXsz6wmCmBcBOcvAe+DI9v0Qh9gCjhnX+uX65zbwOeR8xBZwntX6q4xr/+I/84XzASxVBYgtAABJw6wmWge+ln7Oz0dV3zAfAnIkDYAHjHuC0xCfuRIAIMmSPgA3gB3g7DL7unK6d413Q70Qo6yxeW17n8mLrcneoXTh1BbBk+SAq8UhcCs04IwI7sIkfQMelt8XBWxl361er7c0ViKRSCT+UX4Dt62/5WIoH18AAAAASUVORK5CYII=',
        'user-home':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAgpJREFUaIHtlzFLHEEYht85JEoQ0lpEEIMEIU0QqzQBxSZFfoFgk1qwyZVpQ0hjfoTYWAppFKIQAiKBgEWuSGEnSXNwjR73pLg93Zubu93xbnYK54GFvd2Z+Z5vZ2e+WymRSAQBWAIOsmMpto8XwCpwxR3/gFexvUoBrANNBmkBb2L7jQTYAm4c8j1ugK3Ynk6AOtCxhH9mR54OUI/tewtggE+Op30MPAFmga+O+1+AWmz5R8CeQ+4AmPFtV7W815Mtmqmq5eeAc0ukA3wo0XebwbXyC3hagboEPAMalkAbeOcxxiZwbY3xB3ge0t1VoOCe+zvuehGu4IUIOMkHUhQo2JRP4pUsChB80THGpjBq0BqwyyBHBNj26Ba9I0e8XXwLHjAN7DsGuwCmJy1vxb1wxN0vHZfhBQrgLJR8Lv7ZkNjHrpmvWZ3nJH2TtBFa9B68lnSKtfZuEwAWJX2X9DJ3vy2pWYXdEJqZQ48Xkk4yV0n9M/BZ0kLud0vSW0mNgIJFNDKHVu7agrqukqxXKMdfSWvGmMNgaiXJHNbUdRpgKne+kzt/b4z5HVLMB2PMD7oV/2N2aWdU+z6sXaHqXagwXtwvogmQEohNSiA2KYHYpARikxKITUogNlPFTfpYruAf6bJPY98EHkta8ewTlDKv0GVwizFil5mB3tfP/Hgu3lzK58srkXig/Aeqb4AwBRNNLwAAAABJRU5ErkJggg==',
        'xfwm4-tweaks':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAQhJREFUaIHt2EEOgkAMBdBiXHkHFyy9HgfxKlyEO7jgIHUzJloZsM2nzWBfYpwQUxjTIT8lSimlpjFzz8xj+fTRz6NWHvxl9L7/CVDjWlm7QGwg1FleKH18p9//zdvSRUOdLTMRDV3XPVZ/JXpaawLVqfk6Y8drISIayremhS6AOlvmt5o4zDwttZCX5lsIsYG5snaxdAa0hsr6mDiz06eIQwzNTs2/hRBZSMuanVyykJY2O2UWQrBmp32ykBaDs1PzLRSxAWh2QmQhrdjsxJllsCxnIHQOJDX/FrJkIa85kLRLFtp7DiRlFiLymwNJmCzEwXMgqfkWsmwgdA4kWbLQf82BUkpp1RNgk3bufA+ffgAAAABJRU5ErkJggg==',
        'image-x-generic':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAnhJREFUaIHtmD1rFEEYx/8TEoukC7YpLhYaU1golnZWWug32NLCa4Jfw4AgppL7ACInWKewv8YiBAS1OMRGFEGD4MvPInN3k7nZ3dnZu9sL7A+O3Z2XZ///2ee5fZFaWlpamsSMdoCOpH1JW83JiWIoac8Y81GSVp2OfUn3GpFUjet2e1+SVpyOZV95l7HW1ZwBJ5KOF6Mlmh1J635jnoFjY8yN+eqpBjDQJH3GrATGnitaA03TmAGgA/SBgf317b2oEnlFvAj8+86Z//dYzn0KNXkF9ux2dFMaOm3R1DYAbEt6bA8fGWPex8yzzzKV0iVELQPAhqTXkq7apmvATWPMl7rCYqlbA081ES9JHUkvgQs140aTbADIJGWBrluSnqTGrUqSAWBXp6vv8s/ZfwB0I2Nt23tAH7iUomcUaMCEQcG4DeCIs/SArtf2B7hTck4/1gfgYpK+CgZ6ntAjW8wCnnl93+3Vio0F8IZADc3EAJB5J/vhCgTWgENvzDtgMyKWy8HMDQC7VrBLFhi3aUW7HAJrJbH+esddL266AXLyfirIZPxl4Js3/nlRLEpqqK6Bnhd8nPcFJm4Dv715D4tiUVBDyQYoyfsSE/6q+mkSXUNJBojM+xITB+QzFYv8GnpbyQAV877AQGhVC2MBV5iuIZcoAz1vUmneFwjyVzW1hqIN/PImROd9gaDRK2T0qyPTNRRtwCerI74OhGuokoHKeT9LCNdQtIHkvJ8lnNbQ55CBvMfpE0mvJN01xvxciMoCjDFfJX0K9RW9Um5JegHMRVQCO6HGPAPrCnxIXUbcFBo2pqI6Y63uFfC/0ywrSd+PWlpaWubDfw1jfqe3x1CpAAAAAElFTkSuQmCC',
        'user-desktop':'iVBORw0KGgoAAAANSUhEUgAAADAAAAAwCAYAAABXAvmHAAAABHNCSVQICAgIfAhkiAAAAPpJREFUaIHt2TEOgkAQBdC/xoo7WFhS68k4iFfhIvSUFtzB9tuQSNhlFwLLgPmvMXE1mQ+7kMwAIiKW3PgLkncALwC3/cuJ6gBUzrl39Fckax5XPa73EshwtCs/5NV2TfzhA6DNU8tsJYBiajEVoHXOPbetZxmSDYDH1HpoC52KAlhTAGsKYE0BrCmANQWwpgDWFMCaAlhTAGuprkTZdwUslbHFVIACkZbGEYS2ULd7FfN5tYXuQNV/rm0xDjtqW3T4Ovxqy49kM2jKZjtHp38KKYA1b0KTwvkTnKWHeN4EZi3mneB4E5iU02+h1Js4ZKv3xNi+z3mRP/EFJfou1LQwQEsAAAAASUVORK5CYII=',
    }
    if name:
        import base64
        symbol=cairo.ImageSurface.create_from_png(io.BytesIO(base64.b64decode(masks.get(name.split('.')[-1],masks['editor']))))
        if folder:
            rounded(37,34,33,35,7);c.set_source_rgba(1,1,1,.95);c.fill()
            c.set_source_rgb(.08,.44,.79);c.translate(39,37)
        else:
            c.set_source_rgb(1,1,1);c.translate(14,12)
        scale=(29 if folder else 44)/48
        c.scale(scale,scale);c.mask_surface(symbol,0,0)
    buf=io.BytesIO();surface.write_to_png(buf)
    loader=GdkPixbuf.PixbufLoader.new_with_type('png')
    loader.write(buf.getvalue());loader.close()
    return loader.get_pixbuf()

def settings_entries():
    result=[]
    for app in Gio.AppInfo.get_all():
        categories=(app.get_categories() or '').split(';') if hasattr(app,'get_categories') else []
        if 'X-XFCE-SettingsDialog' in categories and app.get_executable()!='xfce4-settings-manager':
            result.append(app)
    return sorted(result,key=lambda a:a.get_display_name().casefold())


def settings_gallery():
    return launcher(None)

@functools.lru_cache(maxsize=24)
def folder_icon(ico,size):
    keys={'folder':'','folder-download':'go-down','folder-documents':'text-x-generic','folder-videos':'video-x-generic','folder-pictures':'image-x-generic','folder-music':'audio-x-generic','user-desktop':'user-desktop','user-home':'user-home'}
    if ico not in keys:return None
    return glossy_icon(keys[ico],True).scale_simple(size,size,GdkPixbuf.InterpType.BILINEAR)

def pinned():
    result={'start':('Start',icon(str(BASE/'icons/windows.svg')),None)}
    for k in ORDER[1:]:
        if k in OFFICE_PINS:
            result[k]=office_pin(OFFICE_PINS[k])
            continue
        rel='xfce4/panel/launcher-'+k+'/'+k+'.desktop'
        file=P/rel
        if not file.is_file():file=BASE/'defaults'/rel
        f=GLib.KeyFile.new()
        f.load_from_file(str(file),GLib.KeyFileFlags.NONE)
        name=f.get_locale_string('Desktop Entry','Name',None)
        try:
            if k=='3' and file==BASE/'defaults'/rel:
                # The stock fallback is still the old file manager link.
                app=Gio.DesktopAppInfo.new_from_filename(str(file_launcher()))
            else:app=Gio.DesktopAppInfo.new_from_filename(str(file))
        except (TypeError,OSError):app=None
        ico=icon(f.get_string('Desktop Entry','Icon'))
        if not ico:ico=icon({'4':'web-browser','9':'org.xfce.mousepad','10':'org.xfce.terminal','11':'accessories-calculator','12':'preferences-system'}.get(k,'application-x-executable'))
        result[k]=(name,ico,app)
    return result
# Local ONLYOFFICE Desktop Editors integration; no network or elevated actions here.
OFFICE_APPS=(
    ('writer','Schreiben','Textdokument · DOCX','word',(.08,.33,.79)),
    ('sheets','Tabelle','Tabelle · XLSX','cell',(.08,.52,.25)),
    ('slides','Präsentieren','Präsentation · PPTX','slide',(.83,.23,.08)),
    ('note','EVMS Note','Lokale Notizen',None,(.55,.16,.71)),
)
# Only definitions shipped in the signed EVMS UI can add software sources.
# Downloads are unprivileged; neither system APT configuration nor packages are changed.
SOFTWARE={
    'onlyoffice': dict(name='ONLYOFFICE Desktop Editors',package='onlyoffice-desktopeditors',
        url='https://download.onlyoffice.com/repo/debian',suite='squeeze',component='main',
        key='https://download.onlyoffice.com/GPG-KEY-ONLYOFFICE',key_id='8320CA65CB2DE8E5',
        architectures=('amd64',),limit=1024**3),
}
SOFTWARE_ROOT=P/'software-cache'
SOFTWARE_PAUSE=P/'.software-pause'
def software_dir(key):
    if key not in SOFTWARE:raise ValueError('Unbekanntes EVMS-Programm.')
    return SOFTWARE_ROOT/key
def software_state(key):
    try:
        data=json.loads((software_dir(key)/'status.json').read_text())
        if isinstance(data,dict):return data
    except (OSError,ValueError):pass
    return {}
def software_status(key,state,message,**fields):
    glass.write(software_dir(key)/'status.json',json.dumps(dict(state=state,message=message,time=int(time.time()),**fields),ensure_ascii=False))
def software_receipt(key):
    try:
        data=json.loads((software_dir(key)/'receipt.json').read_text())
        if (type(data)==dict and isinstance(data.get('version'),str) and
            isinstance(data.get('sha256'),str) and __import__('re').fullmatch('[a-f0-9]{64}',data['sha256']) and
            type(data.get('size'))==int and 0<data['size']<=SOFTWARE[key]['limit'] and
            isinstance(data.get('architecture'),str) and (software_dir(key)/'package.deb').stat().st_size==data['size']):
            return data
    except (OSError,ValueError):pass
    return None
def software_hash(path):
    import hashlib
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def software_installed(package):
    result=sp.run(['/usr/bin/dpkg-query','-W','-f=${db:Status-Status}|${Version}',package],capture_output=True,text=True,timeout=10)
    return result.stdout.split('|',1)[1].strip() if result.returncode==0 and result.stdout.startswith('installed|') else ''
def software_newer(version,installed):
    return not installed or sp.run(['/usr/bin/dpkg','--compare-versions',version,'gt',installed],timeout=10).returncode==0
def software_package_info(path):
    return dict((field.lower(),sp.check_output(['/usr/bin/dpkg-deb','-f',str(path),field],text=True,timeout=15).strip()) for field in ('Package','Version','Architecture'))
def software_verified_package(key):
    receipt=software_receipt(key)
    path=software_dir(key)/'package.deb'
    if not receipt or software_hash(path)!=receipt['sha256']:
        raise ValueError('Kein unverändertes, geprüftes Installationspaket. Bitte erneut laden.')
    fields=software_package_info(path)
    if fields!=dict(package=SOFTWARE[key]['package'],version=receipt['version'],architecture=receipt['architecture']):
        raise ValueError('Die Paketdaten stimmen nicht überein.')
    arch=sp.check_output(['/usr/bin/dpkg','--print-architecture'],text=True,timeout=10).strip()
    if fields['architecture'] not in (arch,'all') or not software_newer(fields['version'],software_installed(fields['package'])):
        raise ValueError('Das Paket passt nicht zum Rechner oder ist bereits installiert.')
    return path,fields['version']
def software_key(spec,root):
    import urllib.request
    url=spec['key']
    if not url.startswith('https://'):raise ValueError('Keine sichere Schlüsselquelle.')
    with urllib.request.build_opener(channel.NoRedirect()).open(url,timeout=25) as response:
        if response.geturl()!=url or response.status!=200:raise ValueError('Schlüsselquelle nicht erreichbar.')
        data=response.read(65537)
    if len(data)>65536:raise ValueError('Schlüsseldatei zu groß.')
    home=root/'gnupg';home.mkdir(mode=0o700)
    key=root/('vendor.asc' if data.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----') else 'vendor.gpg')
    key.write_bytes(data)
    info=sp.check_output(['/usr/bin/gpg','--batch','--no-options','--homedir',str(home),'--with-colons','--show-keys',str(key)],stderr=sp.DEVNULL,text=True,timeout=25)
    ids=[line.split(':')[4] for line in info.splitlines() if line.startswith('pub:')]
    if ids!=[spec['key_id']]:raise ValueError('Der Herstellerschlüssel hat sich geändert. EVMS-Update erforderlich.')
    return key
def software_apt_config(root,spec,key,arch):
    # APT_CONFIG is read first; disable host configuration, hooks, sources and trust roots.
    for directory in ('lists/partial','cache/archives/partial','download','empty'):
        (root/directory).mkdir(parents=True,exist_ok=True)
    (root/'status').touch()
    (root/'source.sources').write_text(f"Types: deb\nURIs: {spec['url']}\nSuites: {spec['suite']}\nComponents: {spec['component']}\nArchitectures: {arch}\nSigned-By: {key}\n")
    options={
        'Dir::Etc':str(root),'Dir::Etc::parts':str(root/'empty'),'Dir::Etc::main':'-','Dir::Etc::netrc':'-','Dir::Etc::netrcparts':str(root/'empty'),'Dir::Etc::sourcelist':str(root/'source.sources'),
        'Dir::Etc::sourceparts':str(root/'empty'),'Dir::Etc::trusted':'-','Dir::Etc::trustedparts':str(root/'empty'),
        'Dir::Etc::preferences':'-','Dir::Etc::preferencesparts':'-',
        'Dir::State':str(root),'Dir::State::lists':str(root/'lists'),'Dir::State::status':str(root/'status'),
        'Dir::Cache':str(root/'cache'),'Dir::Cache::pkgcache':'','Dir::Cache::srcpkgcache':'',
        'Dir::Log':str(root),'APT::Architecture':arch,'APT::Get::AllowUnauthenticated':'false',
        'Acquire::AllowInsecureRepositories':'false','Acquire::AllowDowngradeToInsecureRepositories':'false',
        'Acquire::Check-Valid-Until':'true','Acquire::Languages':'none','Acquire::Retries':'1',
        'Acquire::https::Timeout':'30','Acquire::https::AllowRedirect':'false',
        'APT::Update::Error-Mode':'any','APT::Get::List-Cleanup':'false',
    }
    config=root/'apt.conf'
    config.write_text(''.join(f'{k} {json.dumps(v)};\n' for k,v in options.items()))
    return dict(os.environ,APT_CONFIG=str(config),LC_ALL='C')
def software_candidate(env,package,arch):
    import re
    policy=sp.check_output(['/usr/bin/apt-cache','policy',package],text=True,env=env,timeout=45)
    match=re.search(r'^\s*Candidate:\s*(\S+)',policy,re.M)
    if not match or match[1]=='(none)':raise ValueError('Kein passendes Herstellerpaket verfügbar.')
    version=match[1]
    result=sp.check_output(['/usr/bin/apt-cache','show',package+'='+version],text=True,env=env,timeout=45)
    for paragraph in result.split('\n\n'):
        fields=dict(line.split(': ',1) for line in paragraph.splitlines() if ': ' in line and not line.startswith(' '))
        if (fields.get('Package')==package and fields.get('Version')==version and fields.get('Architecture') in (arch,'all') and
            re.fullmatch('[a-f0-9]{64}',fields.get('SHA256','')) and re.fullmatch('[0-9]+',fields.get('Size',''))):
            return dict(version=version,architecture=fields['Architecture'],sha256=fields['SHA256'],size=int(fields['Size']))
    raise ValueError('Keine verifizierbaren Paketmetadaten.')
def software_download(key,force=False):
    import tempfile,fcntl
    if os.getuid()==0 or SOFTWARE_PAUSE.exists():return
    spec=SOFTWARE[key];folder=software_dir(key)
    folder.mkdir(parents=True,mode=0o700,exist_ok=True)
    with (folder/'lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        state=software_state(key)
        if not force and isinstance(state.get('time'),(int,float)) and time.time()-state['time']<(3600 if state.get('state') in ('error','checking','downloading') else 86400):return
        software_status(key,'checking','Geprüfte Herstellerquelle wird abgefragt …')
        try:
            if not all(Path('/usr/bin',n).is_file() for n in ('apt-get','apt-cache','gpg','dpkg-deb')):
                raise ValueError('APT oder GnuPG fehlt. Bitte über die System-Paketverwaltung installieren.')
            arch=sp.check_output(['/usr/bin/dpkg','--print-architecture'],text=True,timeout=10).strip()
            if arch not in spec['architectures']:raise ValueError('Für diese Rechnerarchitektur ist kein Paket hinterlegt.')
            with tempfile.TemporaryDirectory(prefix='apt-',dir=folder) as temp:
                root=Path(temp)
                env=software_apt_config(root,spec,software_key(spec,root),arch)
                sp.run(['/usr/bin/apt-get','update'],env=env,check=True,timeout=240,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                receipt=software_candidate(env,spec['package'],arch)
                if not software_newer(receipt['version'],software_installed(spec['package'])):
                    for name in ('receipt.json','package.deb'):(folder/name).unlink(missing_ok=True)
                    software_status(key,'current','Installierte Version ist aktuell.');return
                old=software_receipt(key)
                if old==receipt and software_hash(folder/'package.deb')==receipt['sha256']:
                    software_status(key,'ready','Geprüftes Paket ist bereit.',version=receipt['version']);return
                if not 0<receipt['size']<=spec['limit'] or shutil.disk_usage(folder).free<receipt['size']+256*1024**2:
                    raise ValueError('Zu wenig Speicherplatz oder Paketgröße außerhalb des Limits.')
                if SOFTWARE_PAUSE.exists():
                    software_status(key,'idle','Automatischer Abruf pausiert.');return
                software_status(key,'downloading',f"Herstellerpaket wird geladen ({receipt['size']/1024**2:.0f} MiB) …")
                sp.run(['/usr/bin/apt-get','download',spec['package']+'='+receipt['version']],env=env,cwd=root/'download',check=True,timeout=7200,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
                packages=list((root/'download').glob('*.deb'))
                if len(packages)!=1:raise ValueError('Unerwartete Download-Dateien.')
                path=packages[0]
                if (path.stat().st_size!=receipt['size'] or software_hash(path)!=receipt['sha256'] or
                    software_package_info(path)!=dict(package=spec['package'],version=receipt['version'],architecture=receipt['architecture'])):
                    raise ValueError('Paketprüfung fehlgeschlagen.')
                os.replace(path,folder/'package.deb')
                glass.write(folder/'receipt.json',json.dumps(receipt))
                software_status(key,'ready','Geprüftes Paket ist bereit.',version=receipt['version'])
        except (OSError,ValueError,sp.SubprocessError, __import__('http.client',fromlist=['HTTPException']).HTTPException) as err:
            software_status(key,'error','Abruf nicht möglich. '+(str(err) if isinstance(err,ValueError) else 'Herstellerquelle oder Verbindung prüfen.'))
# The root package is a separate, explicitly administrator-approved installation.
# It is never executed or updated by the unprivileged signed UI channel.
SYSTEM_PACKAGE='evms-system-automation'
SYSTEM_VERSION='1.0.0-1'
SYSTEM_TIMER='evms-system-automation.timer'
DEVICE_PROFILE=channel.device_profile()
SYSTEM_ROOT=P/'system-automation'
if DEVICE_PROFILE:SYSTEM_ROOT=SYSTEM_ROOT/DEVICE_PROFILE
SYSTEM_URL='https://raw.githubusercontent.com/5nb4p5kdjc-droid/evms-ui/updates/system-automation.json'
SYSTEM_IDENTITY='https://github.com/5nb4p5kdjc-droid/evms-ui/.github/workflows/release.yml@refs/heads/main'
if DEVICE_PROFILE:
    SYSTEM_URL=f'https://raw.githubusercontent.com/5nb4p5kdjc-droid/evms-ui/updates-{DEVICE_PROFILE}/system-automation.json'
    SYSTEM_IDENTITY=f'https://github.com/5nb4p5kdjc-droid/evms-ui/.github/workflows/device-release.yml@refs/heads/devices/{DEVICE_PROFILE}'
def system_installed():
    try:return software_installed(SYSTEM_PACKAGE)
    except (OSError,sp.SubprocessError):return ''
def system_timer_active():
    try:return sp.run(['/usr/bin/systemctl','is-active','--quiet',SYSTEM_TIMER],timeout=3,stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode==0
    except (OSError,sp.SubprocessError):return False
def system_state():
    try:
        value=json.loads(Path('/var/lib/evms-system-automation/status.json').read_text())
        if type(value)==dict and isinstance(value.get('message'),str):return value['message'][:240]
    except (OSError,ValueError):pass
    return 'Erster Systemabruf steht aus.'
def system_preparation():
    try:return (SYSTEM_ROOT/'status.txt').read_text()[:240]
    except OSError:return 'Systempaket muss einmalig eingerichtet werden.'
def system_package_ready():
    try:
        receipt=json.loads((SYSTEM_ROOT/'receipt.json').read_text())
        path=SYSTEM_ROOT/'system.deb'
        return (receipt['version']==SYSTEM_VERSION and receipt['sha256']==software_hash(path)
                and software_package_info(path)==dict(package=SYSTEM_PACKAGE,version=SYSTEM_VERSION,architecture='all'))
    except (OSError,ValueError,TypeError,KeyError,sp.SubprocessError):return False
def system_fetch(url,limit):
    import urllib.request
    req=urllib.request.Request(url,headers={'User-Agent':'EVMS-Desktop','Cache-Control':'no-cache'})
    with urllib.request.build_opener(channel.NoRedirect()).open(req,timeout=25) as response:
        if response.status!=200 or response.geturl()!=url:raise ValueError('Quelle nicht erreichbar.')
        data=response.read(limit+1)
    if len(data)>limit:raise ValueError('Datei ist zu groß.')
    return json.loads(data)
def system_package_prepare():
    import base64,hashlib,fcntl,tempfile,http.client
    if os.getuid()==0 or system_installed():return
    SYSTEM_ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (SYSTEM_ROOT/'lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        glass.write(SYSTEM_ROOT/'status.txt','Systempaket wird geladen und signaturgeprüft …')
        try:
            repo=system_fetch('https://api.github.com/repos/5nb4p5kdjc-droid/evms-ui',131072)
            if repo['id']!=1510708887 or repo['owner']['id']!=373318680 or repo['full_name']!='5nb4p5kdjc-droid/evms-ui':
                raise ValueError('Unbekannte EVMS-Projektquelle.')
            env=system_fetch(SYSTEM_URL,512*1024)
            if set(env)!=set(('payload','bundle')) or any(type(v)!=str for v in env.values()):raise ValueError('Ungültiger Signaturnachweis.')
            with tempfile.TemporaryDirectory(dir=SYSTEM_ROOT) as d:
                stage=Path(d)
                for name in ('payload','bundle'):(stage/(name+'.json')).write_text(env[name],encoding='utf-8')
                sp.run(['/usr/bin/cosign','verify-blob','--bundle','bundle.json','--certificate-identity',SYSTEM_IDENTITY,
                    '--certificate-oidc-issuer','https://token.actions.githubusercontent.com','payload.json'],
                    cwd=stage,check=True,timeout=90,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,
                    env={'HOME':str(Path.home()),'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'})
                data=json.loads(env['payload'])
                expected={'schema','product','version','issued','sha256','deb'}
                if DEVICE_PROFILE:expected.add('device')
                if (set(data)!=expected or data['schema']!=(2 if DEVICE_PROFILE else 1)
                    or (DEVICE_PROFILE and data.get('device')!=DEVICE_PROFILE)
                    or data['product']!=SYSTEM_PACKAGE or data['version']!=SYSTEM_VERSION or type(data['issued'])!=int
                    or not -900<=time.time()-data['issued']<=45*86400):raise ValueError('Systempaketversion oder Signaturalter nicht freigegeben.')
                binary=base64.b64decode(data['deb'],validate=True)
                if not 0<len(binary)<=256*1024 or hashlib.sha256(binary).hexdigest()!=data['sha256']:raise ValueError('Paketprüfsumme stimmt nicht.')
                path=stage/'system.deb';path.write_bytes(binary)
                if software_package_info(path)!=dict(package=SYSTEM_PACKAGE,version=SYSTEM_VERSION,architecture='all'):
                    raise ValueError('Paketidentität stimmt nicht.')
                os.replace(path,SYSTEM_ROOT/'system.deb')
                glass.write(SYSTEM_ROOT/'receipt.json',json.dumps(dict(version=SYSTEM_VERSION,sha256=data['sha256'])))
                glass.write(SYSTEM_ROOT/'status.txt','Signatur geprüft · Systempaket bereit zur einmaligen Installation.')
        except (OSError,ValueError,KeyError,TypeError,sp.SubprocessError,http.client.HTTPException):
            glass.write(SYSTEM_ROOT/'status.txt','Systempaket konnte nicht sicher geladen werden. Bitte erneut versuchen.')
def system_package_schedule():
    sp.Popen(['/usr/bin/evms-center','--system-package'],stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True)

def software_check(force=False):
    if not SOFTWARE_PAUSE.exists():
        installed=system_installed()
        # Stage the tiny signed system installer automatically, but never start it as root.
        if not installed and not system_package_ready():
            try:recent=time.time()-(SYSTEM_ROOT/'status.txt').stat().st_mtime<3600
            except OSError:recent=False
            if force or not recent:system_package_prepare()
        for key in SOFTWARE:
            if key=='onlyoffice' and installed:continue
            software_download(key,force)
def software_schedule(force=False):
    if not SOFTWARE_PAUSE.exists():
        cmd=['/usr/bin/evms-center','--software-check']+(['--now'] if force else [])
        if not force:
            # CPU and disk priority apply to checks, downloads and their child
            # processes only; application processes keep their normal priority.
            if Path('/usr/bin/nice').is_file():cmd=['/usr/bin/nice','-n','10',*cmd]
            if Path('/usr/bin/ionice').is_file():cmd=['/usr/bin/ionice','-c','2','-n','7',*cmd]
        try:sp.Popen(cmd,stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True)
        except OSError:pass
    return True

# Local, non-privileged audio controls. No package installation, root access or uploads.
def audio_cmd(*args,timeout=4):
    exe=shutil.which(args[0])
    if not exe:raise ValueError(args[0]+' ist nicht installiert.')
    result=sp.run([exe,*args[1:]],text=True,capture_output=True,timeout=timeout,check=True,
        env=dict(os.environ,LC_ALL='C'))
    return result.stdout.strip()
def audio_pulse_outputs(raw,default):
    import re
    rows=[]
    for sink in raw if isinstance(raw,list) else []:
        if not isinstance(sink,dict):continue
        name=sink.get('name')
        description=sink.get('description')
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_.:+-]{1,250}',name):continue
        properties=sink.get('properties')
        if name=='auto_null' or (isinstance(properties,dict) and properties.get('device.class')=='abstract'):continue
        values=[]
        volume=sink.get('volume',{})
        for channel in volume.values() if isinstance(volume,dict) else []:
            percent=channel.get('value_percent','') if isinstance(channel,dict) else ''
            match=re.fullmatch(r'\s*(\d{1,3})%\s*',str(percent))
            if match:values.append(int(match[1]))
        row=dict(id=name,label=str(description or name)[:160],default=name==default,
            muted=sink.get('mute') is True,volume=max(values) if values else None)
        # Match an actual internal speaker port on a PCI analog output, never HDMI/USB.
        ports=sink.get('ports',[])
        if isinstance(ports,dict):ports=[dict(v,name=k) for k,v in ports.items() if isinstance(v,dict)]
        if name.startswith('alsa_output.pci-') and 'analog' in name and isinstance(ports,list):
            for port in ports:
                if not isinstance(port,dict):continue
                portname=port.get('name','')
                if (isinstance(portname,str) and re.fullmatch(r'analog-output-speaker(?:-[a-zA-Z0-9_-]+)?',portname)
                    and str(port.get('availability','unknown')).lower() not in ('not available','no','unavailable')):
                    row['speaker_port']=portname;break
        rows.append(row)
    return rows
def audio_wire_outputs(raw):
    import re
    rows=[];section=False
    for line in raw.splitlines():
        # WirePlumber prints a Unicode tree. Only read the Audio/Sinks section.
        line=re.sub(r'^[\s│├└─┌┐┬┼]+','',line).strip()
        if line=='Sinks:':section=True;continue
        if section and line.endswith(':'):break
        if not section:continue
        match=re.fullmatch(r'(\*)?\s*(\d+)\.\s+(.+?)\s+\[vol:\s*([0-9.]+)([^\]]*)\]',line)
        if not match:continue
        name=match[3]
        if 'dummy output' in name.lower() or 'auto_null' in name.lower():continue
        try:volume=round(float(match[4])*100)
        except ValueError:continue
        rows.append(dict(id=match[2],label=name[:160],default=bool(match[1]),
            muted='MUTED' in match[5].upper(),volume=volume))
    return rows
def audio_snapshot():
    backend=None
    try:
        raw=json.loads(audio_cmd('pactl','-f','json','list','sinks'))
        rows=audio_pulse_outputs(raw,audio_cmd('pactl','get-default-sink'))
        if rows:return 'pactl',rows
        backend='pactl'
    except (OSError,ValueError,sp.SubprocessError,TypeError):pass
    try:
        rows=audio_wire_outputs(audio_cmd('wpctl','status'))
        if rows:return 'wpctl',rows
        backend=backend or 'wpctl'
    except (OSError,ValueError,sp.SubprocessError):pass
    return backend,[]
def audio_activate(backend,device):
    actual,rows=audio_snapshot()
    if actual!=backend or not any(row['id']==device for row in rows):
        raise ValueError('Das Ausgabegerät ist nicht mehr verfügbar. Bitte erneut prüfen.')
    if backend=='pactl':
        audio_cmd('pactl','set-default-sink',device)
        audio_cmd('pactl','set-sink-volume',device,'35%')
        audio_cmd('pactl','set-sink-mute',device,'0')
    elif backend=='wpctl':
        audio_cmd('wpctl','set-default',device)
        audio_cmd('wpctl','set-volume',device,'35%')
        audio_cmd('wpctl','set-mute',device,'0')
    else:raise ValueError('Kein kompatibler Audiodienst vorhanden.')
def audio_activate_internal():
    backend,rows=audio_snapshot()
    candidates=[row for row in rows if row.get('speaker_port')]
    if backend!='pactl' or len(candidates)!=1:
        raise ValueError('Kein eindeutiger interner Lautsprecher erkannt. Wähle die interne Analog-Ausgabe manuell oder kopiere die Tondiagnose.')
    target=candidates[0]
    audio_cmd('pactl','set-sink-port',target['id'],target['speaker_port'])
    audio_activate(backend,target['id'])
    return target['id']

def audio_test(backend):
    import wave,struct,tempfile
    if backend=='pactl' and shutil.which('paplay'):cmd='paplay'
    elif shutil.which('pw-play'):cmd='pw-play'
    elif shutil.which('aplay'):cmd='aplay'
    else:raise ValueError('Kein Audioplayer für den Testton vorhanden.')
    # Short, deliberately quiet diagnostic signal with a smooth fade.
    with tempfile.TemporaryDirectory(prefix='evms-audio-') as tmp:
        path=Path(tmp)/'test.wav'
        rate=22050;duration=.7;n=int(rate*duration)
        with wave.open(str(path),'wb') as sound:
            sound.setnchannels(1);sound.setsampwidth(2);sound.setframerate(rate)
            signal=b''.join(struct.pack('<h',int(2500*min(1,i/(rate*.05),(n-i)/(rate*.05))*math.sin(2*math.pi*523*i/rate))) for i in range(n))
            sound.writeframes(signal)
        audio_cmd(cmd,str(path),timeout=6)
def audio_services():
    states={}
    for service in ('pipewire.service','pipewire-pulse.service','wireplumber.service','pulseaudio.service'):
        try:
            load=audio_cmd('systemctl','--user','show','-p','LoadState','--value',service,timeout=2)
            if load!='loaded':continue
            state=audio_cmd('systemctl','--user','show','-p','ActiveState','--value',service,timeout=2)
            states[service]=state
        except (OSError,ValueError,sp.SubprocessError):pass
    return states
def audio_start_services():
    # A conscious click starts installed user services only. Never replace a working
    # PulseAudio server with PipeWire or install conflicting sound packages.
    states=audio_services()
    pulse='pulseaudio.service';bridge='pipewire-pulse.service'
    core=('pipewire.service','wireplumber.service')
    if states.get(pulse)=='active':
        return 'PulseAudio ist bereits aktiv. Bitte prüfe Ausgabegerät und Hardware.'
    if states.get(bridge)=='active' and all(states.get(k)=='active' for k in core):
        return 'PipeWire ist bereits aktiv. Bitte prüfe Ausgabegerät und Hardware.'
    if pulse in states and bridge in states and states.get(bridge)!='active':
        raise ValueError('PulseAudio und PipeWire-Pulse sind beide eingerichtet. Bitte zuerst die Diagnose prüfen; EVMS wählt nicht automatisch zwischen ihnen.')
    if all(k in states for k in core) and (bridge in states or pulse not in states):
        units=[*core]+([bridge] if bridge in states else [])
    elif pulse in states:units=[pulse]
    else:raise ValueError('Kein vollständiger Audiodienst gefunden. Die Hardware- und Paketdiagnose hilft bei der Einrichtung.')
    audio_cmd('systemctl','--user','start',*units,timeout=12)
    return 'Installierte Audiodienste wurden gestartet. Ausgabegeräte werden erneut geprüft.'
def audio_diagnostic():
    backend,rows=audio_snapshot()
    lines=['EVMS-Tondiagnose','Audiodienst: '+(backend or 'nicht erreichbar')]
    for row in rows:
        lines.append(('Standard: ' if row['default'] else 'Ausgabe: ')+row['label']+
            (' · stumm' if row['muted'] else '')+(' · '+str(row['volume'])+' %' if row['volume'] is not None else ''))
    if not rows:lines.append('Keine echte Audioausgabe erkannt.')
    for service,state in audio_services().items():lines.append(service+': '+state)
    try:lines+=['','ALSA-Geräte:',audio_cmd('aplay','-l')]
    except (OSError,ValueError,sp.SubprocessError):lines+=['','ALSA-Geräte konnten nicht abgefragt werden.']
    try:
        hardware=[x for x in audio_cmd('lspci','-nn').splitlines() if 'audio' in x.lower() or 'multimedia' in x.lower()]
        if hardware:lines+=['','Audio-Hardware:',*hardware]
    except (OSError,ValueError,sp.SubprocessError):pass
    return '\n'.join(lines)

def office_command():
    return next((name for name in ('onlyoffice-desktopeditors','desktopeditors') if shutil.which(name)),None)
def office_args(kind):
    entry=next((x for x in OFFICE_APPS if x[0]==kind),None)
    if entry is None:raise ValueError('Unbekannte Office-Anwendung.')
    if kind=='note':return ['/usr/bin/evms-center','--office-notes']
    cmd=office_command()
    if not cmd:raise ValueError('ONLYOFFICE fehlt. Öffne EVMS-Zentrale → Office, um es zu installieren.')
    return [cmd,'--new:'+entry[3]]
def office_launch(kind):
    sp.Popen(office_args(kind))
def office_menu():
    sp.Popen(['/usr/bin/evms-center','--office-page'])
@functools.lru_cache(maxsize=24)
def office_icon(kind,size=96,opened=False):
    """Render the launcher and its document variant from the same pen paths."""
    import io
    rgb={'writer':(.04,.32,.72),'sheets':(.07,.49,.19),'slides':(.97,.32,.035),'note':(.55,.12,.62)}[kind]
    surf=cairo.ImageSurface(cairo.FORMAT_ARGB32,size,size)
    c=cairo.Context(surf)
    c.scale(size/96,size/96)
    def tint(value):
        return tuple(v*(1-value)+value if value>=0 else v*(1+value) for v in rgb)
    def gradient(y,end,stops):
        fill=cairo.LinearGradient(0,y,0,end)
        for level,color in stops:fill.add_color_stop_rgb(level,*color)
        c.set_source(fill)
    def rect(x,y,w,h,color):
        c.rectangle(x,y,w,h);c.set_source_rgb(*color);c.fill()
    def sheet():
        c.move_to(18,4);c.line_to(71,4);c.line_to(92,25);c.line_to(92,92);c.line_to(18,92);c.close_path()
    if opened:
        c.save();c.translate(0,2);sheet();c.set_source_rgba(0,.04,.12,.28);c.fill();c.restore()
        sheet()
        gradient(4,92,[(0,(1,1,1)),(.58,(.955,.97,1)),(1,(.83,.87,.94))])
        c.fill_preserve();c.set_source_rgb(.55,.61,.7);c.set_line_width(1.7);c.stroke()
        c.move_to(70,5);c.line_to(70,27);c.line_to(91,27);c.close_path()
        c.set_source_rgba(.15,.23,.37,.22);c.fill()
        c.move_to(71,5);c.line_to(71,25);c.line_to(91,25);c.close_path()
        gradient(5,25,[(0,(.72,.79,.87)),(1,(1,1,1))]);c.fill_preserve()
        c.set_source_rgb(.61,.67,.76);c.set_line_width(1);c.stroke()
        if kind=='writer':
            rect(56,35,27,22,(.45,.75,.98))
            c.move_to(56,55);c.line_to(66,42);c.line_to(72,49);c.line_to(78,44);c.line_to(83,51);c.line_to(83,57);c.line_to(56,57)
            c.set_source_rgb(.35,.61,.26);c.fill()
            for y,width in [(64,53),(71,53),(78,37)]:rect(30,y,width,3,(.54,.63,.76))
        elif kind=='sheets':
            for a,b,col in [(-.5,1.3,(.6,.33,.79)),(1.3,3.8,(.93,.36,.25)),(3.8,5.78,(.49,.77,.31))]:
                c.move_to(59,59);c.arc(59,59,24,a,b);c.close_path()
                c.set_source_rgb(*col);c.fill_preserve();c.set_source_rgb(1,1,1);c.set_line_width(1.3);c.stroke()
        elif kind=='slides':
            rect(30,36,53,45,(.82,.85,.9));rect(32,38,49,41,(1,1,1))
            for x,h in [(40,9),(54,17),(68,27)]:rect(x,72-h,8,h,tint(.22))
            rect(36,73,41,2,(.55,.61,.7))
        else:
            for n in range(3):
                rect(90,36+n*16,5,11,tint(-.14))
                rect(34,58+n*10,46,2,tint(.55))
            rect(31,53,2,31,tint(.39))
        c.translate(0,5);c.scale(.585,.585)
    def outline(pad=0):
        c.move_to(4+pad,92-pad);c.line_to(4+pad,28)
        c.arc(28,28,24-pad,math.pi,math.pi*1.5)
        c.line_to(92-pad,4+pad);c.line_to(92-pad,92-pad);c.close_path()
    c.save();c.translate(0,1.8);outline();c.set_source_rgba(.01,.03,.09,.21);c.fill();c.restore()
    outline();gradient(4,92,[(0,tint(.13)),(1,tint(-.29))]);c.fill()
    outline(2.4);c.set_source_rgb(1,1,1);c.fill()
    outline(4.5);c.clip()
    gradient(8,88,[(0,tint(.88)),(.4,tint(.59)),(.65,tint(.27)),(1,tint(-.15))]);c.paint()
    c.move_to(5,5);c.line_to(91,5);c.line_to(91,28);c.curve_to(52,21,24,52,5,63)
    c.close_path();c.set_source_rgba(1,1,1,.34);c.fill()
    c.save();c.translate(32,35);c.rotate(.285)
    rect(2,2,64,58,tint(.08));rect(0,0,64,58,(1,1,1))
    if kind=='sheets':
        for y in range(6,54,10):
            for x in (7,30,48):rect(x,y,18 if x==7 else 14,6,tint(.24 if y==6 else .42))
    elif kind=='writer':
        for y,width in [(22,41),(32,41),(42,28)]:rect(16,y,width,3,tint(.42))
    elif kind=='slides':
        c.arc(32,20,13,0,math.tau);c.set_source_rgb(*tint(.16));c.fill()
        c.move_to(34,18);c.arc(34,18,14,-math.pi/2,0);c.close_path();c.set_source_rgb(1,1,1);c.fill()
        for y in (38,45):rect(10,y,40,3,tint(.38))
    else:
        for y in (25,34,43):rect(9,y,41,2,tint(.48))
        for y in (9,23,37,51):
            c.arc(4,y,2.4,0,math.tau);c.set_source_rgb(*tint(-.16));c.fill()
    c.restore()
    c.select_font_face('DejaVu Sans',cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(76)
    ch={'writer':'W','sheets':'X','slides':'P','note':'N'}[kind]
    a,b,w,h,*_=c.text_extents(ch)
    c.translate(12,15)
    c.scale((52 if kind=='writer' else 45)/w,53/h)
    c.move_to(-a,-b);c.text_path(ch)
    c.set_line_width(3);c.set_source_rgba(1,1,1,.77);c.stroke_preserve()
    gradient(0,53,[(0,tint(.13)),(.55,tint(-.09)),(1,tint(-.48))]);c.fill()
    buf=io.BytesIO();surf.write_to_png(buf);return buf.getvalue()

def office_entry(kind):
    icon_dir=P/'office-icons'
    _,name,desc,flag,_=next(row for row in OFFICE_APPS if row[0]==kind)
    command=['/usr/bin/evms-center','--office-notes'] if kind=='note' else ['/usr/bin/evms-center','--office-launch',kind]
    asset=icon_dir/(kind+'-classic.png')
    icon_value=str(asset).replace('\\','\\\\').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')
    data=("[Desktop Entry]\nType=Application\n"+f"Name={name}\nComment={desc}{' mit ONLYOFFICE' if flag else ''}\nExec={' '.join(command)}\nTryExec={command[0]}\nIcon={icon_value}\nTerminal=false\nCategories=Office;\n").encode('utf-8')
    return data

def office_desktop():
    desktop=GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
    return Path(desktop) if desktop and Path(desktop)!=Path.home() else Path.home()/'Desktop'

def retire_auto_links():
    # Earlier releases created a complete set each login. Preserve partial
    # selections, symlinks, customized files and links referenced by dock pins.
    folder=P/'desktop-backup-255'
    marker=P/'.manual-desktop'
    if marker.exists() or folder.is_symlink():return
    desktop=office_desktop()
    menu=Path(GLib.get_user_data_dir())/'applications'
    pins=order(load())
    links=[]
    for kind,*_ in OFFICE_APPS:
        link=desktop/('evms-office-'+kind+'.desktop')
        src=menu/link.name
        if (link.is_symlink() or src.is_symlink() or not link.is_file() or not src.is_file()
                or link.stat().st_size>4096 or src.stat().st_size>4096
                or src.read_bytes()!=office_entry(kind) or link.read_bytes()!=src.read_bytes()
                or any(k.startswith('local:') and k.split(':',2)[2]==str(link) for k in pins)):break
        links.append(link)
    else:
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        for link in links:
            dst=folder/link.name
            if not dst.exists() and not dst.is_symlink():shutil.move(str(link),str(dst))
    glass.write(marker,'1')

def office_shortcuts(on_desktop=False,selected=None):
    icon_dir=P/'office-icons'
    icon_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    menu_dir=Path(GLib.get_user_data_dir())/'applications'
    targets=[menu_dir]
    if on_desktop:
        targets.append(office_desktop())
        glass.write(P/'.manual-desktop','1')
    def create(path,data,mode):
        # Never overwrite existing user files (including symlinks).
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
        except FileExistsError:return False
        with os.fdopen(fd,'wb') as f:f.write(data)
        return True
    count=0
    for kind,name,desc,flag,_ in OFFICE_APPS:
        if selected is not None and kind!=selected:continue
        create(icon_dir/(kind+'-classic.png'),office_icon(kind),0o644)
        data=office_entry(kind)
        for target in targets:
            target.mkdir(parents=True,exist_ok=True)
            path=target/('evms-office-'+kind+'.desktop')
            if create(path,data,0o755 if target!=menu_dir else 0o644):count+=1
            else:
                legacy=data.replace(b'-classic.png',b'.png')
                if replace_factory_link(path,legacy,data):continue
                if kind in OLD_OFFICE_NAMES:
                    for original in (data,legacy):
                        old=original.replace(('Name='+name).encode(),('Name='+OLD_OFFICE_NAMES[kind]).encode())
                        if replace_factory_link(path,old,data):break
    return count
def panel_cmd(start):
    # Replacing/restarting EVMS can leave the native panel intentionally absent.
    # D-Bus handles a missing owner without opening an Xfce error dialog.
    if not start:
        return glass.panel_terminate(False)
    if glass.panel_running() is not False:return False
    try:
        sp.Popen(['xfce4-panel'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        return True
    except OSError:return False
def dockdesign():
    try:return channel.validate(channel.read(channel.LAST,{}))['values'].get('dock',{})
    except channel.NETFAIL:return {}
BROWSERS={'firefox':'Firefox','chrome':'Google Chrome','chromium':'Chromium'}

def launch_once(pending,key,launch,delay=12):
    now=time.monotonic()
    if now<pending.get(key,0):return False
    launch()
    pending[key]=now+delay
    return True

def app_key(name):
    if not isinstance(name,str):return ''
    raw=name.strip().casefold().removesuffix('.desktop')
    key=raw.split('.')[-1]
    if key.removeprefix('mozilla ').split(' ')[0].split('-')[0]=='firefox':return 'firefox'
    if key in ('google chrome','google chrome stable','google-chrome','google-chrome-stable','chrome','chrome-stable','google-chrome-beta','google-chrome-unstable'):return 'chrome'
    if key in ('chromium','chromium-browser','chromium browser','chromium-bin'):return 'chromium'
    return key

OFFICE_KEYS={'5':'writer','6':'sheets','7':'slides','app:evms-office-note.desktop':'note'}
OFFICE_GROUPS={'office-'+kind for kind in OFFICE_KEYS.values()}
OFFICE_LABELS={entry[1] for entry in OFFICE_APPS}

def office_window(task,key,instance):
    import re
    name=task.get_name()
    title=name.strip().casefold() if isinstance(name,str) else ''
    if title=='evms note' and (key in ('evms-center','evms-note','python3','') or instance=='evms-note'):
        return 'office-note'
    classes=(key,instance)
    if not any('onlyoffice' in n or 'desktopeditors' in n for n in classes):return None
    # Match the active document, never a browser tab with the same title.
    name=re.split(r'\s+[-–—]\s+onlyoffice',title)[0].strip(' *')
    ext=name.rsplit('.',1)[-1]
    for kind,formats in [('writer',('doc','docx','docm','dotx','odt','rtf','txt')),
                         ('sheets',('xls','xlsx','xlsm','xltx','ods','csv')),
                         ('slides',('ppt','pptx','pptm','ppsx','odp'))]:
        if ext in formats:return 'office-'+kind
    for kind,stem in [('sheets','spreadsheet|tabelle|arbeitsmappe|kalkulationstabelle'),
                      ('slides','presentation|präsentation|folie'),
                      ('writer','document|dokument|textdokument')]:
        if re.search(r'\b('+stem+r')\s*\d*\b',name):return 'office-'+kind
    return None

def task_key(task):
    key=app_key(getattr(task,"get_class_group_name",lambda:None)())
    instance=app_key(getattr(task,"get_class_instance_name",lambda:None)())
    if key in BROWSERS:return key
    if instance in BROWSERS:return instance
    document=office_window(task,key,instance)
    if document:return document
    group=getattr(task,'get_class_group',lambda:None)()
    if group:
        for method in ('get_id','get_name'):
            browser=app_key(getattr(group,method,lambda:None)())
            if browser in BROWSERS:return browser
    pid=task.get_pid()
    if type(pid)==int and pid>0:
        try:
            path=Path(os.readlink(f'/proc/{pid}/exe'))
            browser=app_key(path.name.removesuffix(' (deleted)'))
            if browser in BROWSERS:return browser
        except OSError:pass
    return key or instance or str(task.get_xid())

def pin_key(pin,title,app):
    exe=app_key(Path(app.get_executable() or '').name) if app else ''
    cmd=app.get_commandline() if app else ''
    if not isinstance(cmd,str):cmd=''
    if exe=='evms-center' and '--files' in cmd.split():return 'evms-files'
    # Explicit web-app launchers should keep opening their own site.
    if '--app-id=' in cmd or '--app=' in cmd:return ''
    if exe in BROWSERS:return exe
    if app:
        for method in ('get_startup_wm_class','get_id'):
            browser=app_key(getattr(app,method,lambda:None)())
            if browser in BROWSERS:return browser
    if app_key(title) in BROWSERS:return app_key(title)
    if exe in ('env','flatpak','snap','gtk-launch'):
        for token in cmd.split()[1:]:
            browser=app_key(Path(token.strip(chr(34)+chr(39))).name)
            if browser in BROWSERS:return browser
    if pin=='4' and (not app or (exe in ('env','exo-open','xdg-open','x-www-browser','flatpak','sensible-browser') and title=='Internet')):
        return 'firefox'
    return exe

def unique_pins(ids,pins):
    seen=set()
    result=[]
    for pin in ids:
        title,_,app=pins[pin]
        key=pin_key(pin,title,app)
        if key in BROWSERS:
            if key in seen:continue
            seen.add(key)
        result.append(pin)
    return result

def dock_groups(ids,pins,tasks,limit):
    groups={}
    for task in tasks:groups.setdefault(task_key(task),[]).append(task)
    items=[]
    targets={}
    for pin in ids:
        title,pix,app=pins[pin]
        kind=OFFICE_KEYS.get(pin)
        key='office-'+kind if kind else pin_key(pin,title,app)
        if kind:
            title,pix,_=office_pin(kind,bool(groups.get(key)))
        if key and key not in ('xdg-open','env','sh','python3','exo-open'):
            targets[pin]=groups.pop(key,[])
        items.append((BROWSERS.get(key,title),pix,app))
    for key,windows in list(groups.items())[:limit]:
        first=windows[0]
        if key in OFFICE_GROUPS:
            title,pix,_=office_pin(key[7:],True)
            items.append((title,pix,windows))
            continue
        items.append((BROWSERS.get(key,first.get_name() or 'Fenster'),first.get_icon(),windows))
    if not items:items.append(('App hinzufügen',icon('list-add'),[]))
    return items,targets

def badge(c,x,y,count):
    if not count:return
    value=str(count) if count<100 else '99+'
    r=8 if count<10 else 11
    glass.outline(c,x-r,y-8,2*r,16,8)
    c.set_source_rgba(.06,.12,.20,.97);c.fill_preserve()
    c.set_line_width(1);c.set_source_rgba(1,1,1,.75);c.stroke()
    text(c,value,x,y+3.4,10,bold=True,center=True,limit=2*r-4)

class Switcher:
    def __init__(self,dock,tasks):
        self.dock=dock
        self.tasks=list(tasks)
        self.index=0
        self.offset=0
        self.monitor=dock.monitor
        a,b,W,H=dock.monitor
        self.width=min(438,W-20)
        self.visible=max(1,min(len(tasks),8,(H-90)//46))
        self.x=(W-self.width)//2
        self.y=(H-56-46*self.visible)//2
        root=Gdk.get_default_root_window()
        shot=Gdk.pixbuf_get_from_window(root,a,b,W,H)
        # Keep only a low-resolution backdrop. No file or clipboard access.
        self.blur=shot.scale_simple(max(1,W//36),max(1,H//36),GdkPixbuf.InterpType.BILINEAR) if shot else None
        self.win=w=Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_app_paintable(True);w.set_keep_above(True)
        w.set_default_size(W,H);w.move(a,b)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.SCROLL_MASK)
        w.connect('draw',self.draw)
        w.connect('key-press-event',self.key)
        w.connect('button-press-event',self.click)
        w.connect('motion-notify-event',self.motion)
        w.connect('scroll-event',self.scroll)
        w.connect('grab-broken-event',lambda *_:self.close())
        w.show_all()
        self.seat=w.get_display().get_default_seat()
        dock.picker=self
        result=self.seat.grab(w.get_window(),Gdk.SeatCapabilities.POINTER|Gdk.SeatCapabilities.KEYBOARD,False,None,None,None,None)
        if result!=Gdk.GrabStatus.SUCCESS:self.close()
        else:self.timeout=GLib.timeout_add_seconds(45,self.expire)
    def expire(self):
        self.timeout=None
        self.close()
        return False
    def close(self,choose=False):
        if self.dock.picker is self:
            self.dock.picker=None
            if getattr(self,'timeout',None):GLib.source_remove(self.timeout)
            self.seat.ungrab()
            self.win.destroy()
            self.blur=None
            task=self.tasks[self.index]
            if choose and task in self.dock.screen.get_windows():
                self.dock.activate(task,select=True)
        return True
    def draw(self,w,c):
        if self.blur:
            c.save()
            c.scale(w.get_allocated_width()/self.blur.get_width(),w.get_allocated_height()/self.blur.get_height())
            Gdk.cairo_set_source_pixbuf(c,self.blur,0,0)
            c.get_source().set_extend(cairo.EXTEND_PAD);c.paint();c.restore()
        c.set_source_rgba(.01,.025,.065,.52 if self.blur else 1);c.paint()
        x,y,W=self.x,self.y,self.width
        panel(c,x,y,W,56+46*self.visible,20)
        text(c,'Fenster auswählen',x+20,y+28,15,bold=True)
        text(c,f'{self.index+1} / {len(self.tasks)}',x+W-56,y+28,12,center=True)
        for k,task in enumerate(self.tasks[self.offset:self.offset+self.visible]):
            top=y+42+46*k
            if k+self.offset==self.index:
                glass.outline(c,x+10,top,W-20,42,12)
                c.set_source_rgba(.38,.69,1,.32);c.fill()
            pix=task.get_mini_icon()
            if pix:
                Gdk.cairo_set_source_pixbuf(c,pix,x+22,top+21-pix.get_height()/2);c.paint()
            title=(task.get_name() or 'Fenster').replace('\n',' ')
            if len(title)>51:title=title[:48]+'…'
            text(c,title,x+52,top+26,14,limit=W-76)
        return True
    def pick(self,e):
        k=int((e.y-self.y-42)//46)
        if self.x+10<=e.x<self.x+self.width-10 and 0<=k<self.visible:return k+self.offset
    def motion(self,w,e):
        index=self.pick(e)
        if index is not None:self.index=index;w.queue_draw()
        return True
    def click(self,w,e):
        index=self.pick(e)
        if index is None or e.button!=1:return self.close()
        self.index=index
        return self.close(True)
    def step(self,delta):
        self.index=(self.index+delta)%len(self.tasks)
        self.offset=clamp(self.offset,self.index-self.visible+1,self.index)
        self.win.queue_draw()
        return True
    def scroll(self,w,e):
        return self.step(-1 if e.direction==Gdk.ScrollDirection.UP else 1)
    def key(self,w,e):
        if e.keyval==Gdk.KEY_Escape:return self.close()
        if e.keyval in (Gdk.KEY_Return,Gdk.KEY_KP_Enter):return self.close(True)
        if e.keyval in (Gdk.KEY_Tab,Gdk.KEY_Down,Gdk.KEY_Up):return self.step(-1 if e.keyval==Gdk.KEY_Up else 1)
        return True

# Keep the existing theme for Xfwm and use its artwork unchanged in custom frames.
@functools.lru_cache(maxsize=16)
def key_image(part,state):
    loader=GdkPixbuf.PixbufLoader.new_with_type('xpm')
    loader.write(frame_xpm(part,state).encode())
    loader.close()
    return loader.get_pixbuf()

def key_target(task,api,scale):
    if not task or task.get_window_type() not in (api.WindowType.NORMAL,api.WindowType.DIALOG):return
    if task.is_minimized() or task.is_fullscreen() or task.get_pid()==os.getpid():return
    x,y,width,height=task.get_geometry()
    # Xfwm already supplies the three controls on framed windows.
    if task.get_client_window_geometry()[1]-y>=18*scale:return
    if width<180*scale or height<75*scale:return
    action=api.WindowActions
    middle=('maximize-toggled',action.UNMAXIMIZE) if task.is_maximized() else ('maximize',action.MAXIMIZE)
    actions=task.get_actions()
    keys=tuple(k if actions & mask else None for k,mask in
               [('hide',action.MINIMIZE),middle,('close',action.CLOSE)])
    if any(keys):return task.get_xid(),(x+width)//scale-144,y//scale,keys

def browser_targets(screen,api,scale):
    workspace=screen.get_active_workspace()
    if not workspace:return {}
    covered=[]
    visible={}
    for task in reversed(screen.get_windows_stacked()):
        if task.is_minimized() or not task.is_visible_on_workspace(workspace):continue
        x,y,w,h=task.get_geometry()
        if task.get_window_type()==api.WindowType.NORMAL and not task.is_skip_tasklist():
            browser=app_key(task.get_class_group_name()) or ''
            if browser not in BROWSERS:browser=app_key(task.get_class_instance_name())
            office=any(isinstance(name,str) and token in name.casefold()
                       for name in (task.get_class_group_name(),task.get_class_instance_name())
                       for token in ('onlyoffice','desktopeditors'))
            if browser in BROWSERS or office:
                target=key_target(task,api,scale)
                if target:
                    xid,left,top,_=target
                    height=38 if browser=='firefox' else 34
                    # Never float above another user's window or a dialog.
                    if not any(a<(left+144)*scale and b<(top+height)*scale and
                               c>left*scale and d>top*scale for a,b,c,d in covered):
                        visible[xid]=(task,target,height)
        covered.append((x,y,x+w,y+h))
    return visible

class WindowKeys:
    def __init__(self,desk,api,owner=None,xid=None,height=42):
        self.desk,self.api=desk,api
        self.screen=api.Screen.get_default()
        self.owner,self.xid,self.height=owner,xid,height
        self.bars={}
        if owner is None:self.screen.force_update()
        self.win=w=newwin(True,overlay=True)
        w.set_title('EVMS · Fenstersteuerung')
        box=Gtk.Box()
        w.add(box)
        self.images=[Gtk.Image() for _ in range(3)]
        for image in self.images:box.pack_start(image,False,False,0)
        self.pending=self.target=self.pressed=self.hover=None
        w.connect('button-press-event',self.press)
        w.connect('button-release-event',self.release)
        w.connect('motion-notify-event',self.motion)
        w.connect('leave-notify-event',self.leave)
        if owner is not None:return
        self.browser_dirty=True
        self.browser_due=0
        self.browser_hooks={}
        self.screen.connect('active-window-changed',self.hide)
        for signal in ('active-window-changed','active-workspace-changed','window-stacking-changed'):
            self.screen.connect(signal,self.invalidate)
        self.screen.connect('window-opened',self.watch_window)
        self.screen.connect('window-closed',self.unwatch_window)
        for task in self.screen.get_windows():self.watch_window(self.screen,task)
        GLib.timeout_add(100,self.poll)
    def invalidate(self,*_):
        self.browser_dirty=True
    def watch_window(self,screen,task):
        if task not in self.browser_hooks:
            self.browser_hooks[task]=[task.connect(signal,self.invalidate) for signal in
                ('geometry-changed','state-changed','workspace-changed','actions-changed','class-changed')]
        self.invalidate()
    def unwatch_window(self,screen,task):
        for handle in self.browser_hooks.pop(task,[]):task.disconnect(handle)
        self.invalidate()
    def hide(self,*args):
        if self.target:self.win.hide()
        self.pending=self.target=self.pressed=self.hover=None
    def leave(self,*args):
        self.hover=None
        if self.target:self.paint()
    def browser_windows(self):
        if Snip.current or (self.desk.dock and self.desk.dock.picker):return {}
        return browser_targets(self.screen,self.api,self.win.get_scale_factor())
    def sync_browsers(self):
        visible=self.browser_windows()
        for xid in self.bars.keys()-visible.keys():
            bar=self.bars.pop(xid)
            bar.hide()
            bar.win.destroy()
        for xid,(task,target,height) in visible.items():
            if xid not in self.bars:
                self.bars[xid]=WindowKeys(self.desk,self.api,self,xid,height)
            bar=self.bars[xid]
            if bar.target!=target:
                bar.pressed=bar.hover=None
                bar.target=target
                bar.paint()
                put(bar.win,target[1],target[2],144,height)
    def current(self):
        if Snip.current or (self.desk.dock and self.desk.dock.picker):return None,None
        if self.owner is not None:
            return self.owner.browser_windows().get(self.xid,(None,None))[:2]
        task=self.screen.get_active_window()
        if task and task.get_xid() in self.bars:return None,None
        return task,key_target(task,self.api,self.win.get_scale_factor())
    def poll(self):
        now=time.monotonic()
        blocked=bool(Snip.current or (self.desk.dock and self.desk.dock.picker))
        if self.browser_dirty or now>=self.browser_due or blocked!=getattr(self,'browser_blocked',None):
            self.browser_dirty=False
            self.browser_due=now+1
            self.browser_blocked=blocked
            self.sync_browsers()
        task,target=self.current()
        if not target or (self.target and self.target!=target):
            self.hide()
            return True
        _,left,top,keys=target
        root=Gdk.get_default_root_window()
        device=root.get_display().get_default_seat().get_pointer()
        _,x,y,mask=root.get_device_position(device)
        if not (left<=x<left+144 and top<=y<top+(42 if self.target else 7)):
            self.hide()
        elif not self.target:
            buttons=Gdk.ModifierType
            if mask & (buttons.BUTTON1_MASK|buttons.BUTTON2_MASK|buttons.BUTTON3_MASK):
                self.pending=None
            elif self.pending==target:
                # A floating window above the active app owns its own corner.
                scale=self.win.get_scale_factor()
                for other in reversed(self.screen.get_windows_stacked()):
                    if other.get_xid()==target[0]:break
                    if other.is_minimized() or not other.is_visible_on_workspace(self.screen.get_active_workspace()):continue
                    a,b,w,h=other.get_geometry()
                    if a<=x*scale<a+w and b<=y*scale<b+h:
                        self.pending=None
                        return True
                self.target=target
                self.hover=(x-left)//48
                self.paint()
                put(self.win,left,top,144,42)
            else:self.pending=target
        return True
    def paint(self):
        for i,(image,key) in enumerate(zip(self.images,self.target[3])):
            state='inactive' if not key else 'pressed' if i==self.pressed else 'prelight' if i==self.hover else 'active'
            pix=key_image(key or ('hide','maximize','close')[i],state)
            image.set_from_pixbuf(pix.new_subpixbuf(0,(42-self.height)//2,48,self.height))
    def index(self,e):
        if 0<=e.x<144 and 0<=e.y<self.height:return int(e.x//48)
    def motion(self,w,e):
        i=self.index(e)
        if self.target and i!=self.hover:
            self.hover=i
            self.paint()
        return True
    def press(self,w,e):
        if self.target and e.button==1 and e.type==Gdk.EventType.BUTTON_PRESS:
            self.pressed=self.index(e)
            self.paint()
        return True
    def release(self,w,e):
        pressed,target=self.pressed,self.target
        if self.owner is None:self.hide()
        elif self.target:
            self.pressed=None
            self.paint()
        if e.button!=1 or pressed is None or pressed!=self.index(e):return True
        task,now=self.current()
        if not task or now!=target:return True
        key=target[3][pressed]
        if key=='hide':task.minimize()
        elif key=='maximize':task.maximize()
        elif key=='maximize-toggled':task.unmaximize()
        elif key=='close':task.close(e.time)
        return True

def classic_keys(win):
    strip=Gtk.Box(spacing=0)
    for part in ('hide','maximize','close'):
        b=Gtk.Button()
        b.set_name('evms-key-'+part)
        local_style(b,'button, button:hover, button:focus, button:active {background:transparent; padding:0; margin:0; border:none; box-shadow:none; border-radius:0;}')
        img=Gtk.Image()
        b.add(img)
        def paint(button,*_,part=part,img=img):
            key='maximize-toggled' if part=='maximize' and win.is_maximized() else part
            flags=button.get_state_flags()
            state='pressed' if flags & Gtk.StateFlags.ACTIVE else 'prelight' if flags & Gtk.StateFlags.PRELIGHT else 'active'
            img.set_from_pixbuf(key_image(key,state))
            tip={'hide':'Minimieren','maximize':'Maximieren','maximize-toggled':'Wiederherstellen','close':'Schließen'}[key]
            if button.get_tooltip_text()!=tip:button.set_tooltip_text(tip)
        paint(b)
        b.connect('state-flags-changed',paint)
        if part=='maximize':win.connect('notify::is-maximized',lambda *_,b=b,paint=paint:paint(b))
        def activate(_,part=part):
            if part=='hide':win.iconify()
            elif part=='close':win.close()
            elif win.is_maximized():win.unmaximize()
            else:win.maximize()
        b.connect('clicked',activate);strip.add(b)
    return strip

def move_programmes(win,event):
    if event.button!=1 or event.type!=Gdk.EventType.BUTTON_PRESS:return False
    win.begin_move_drag(1,int(event.x_root),int(event.y_root),event.time)
    return True

def launcher(dock):
    old=getattr(dock,'launcher_window',None)
    if old:
        old.destroy()
        return
    preferences=dock is None
    title='Einstellungen' if preferences else 'Programme'
    if preferences:
        display=Gdk.Display.get_default()
        pointer=display.get_default_seat().get_pointer()
        screen,x,y=pointer.get_position() if pointer else (None,0,0)
        monitor=display.get_monitor_at_point(x,y) or display.get_primary_monitor()
        area=monitor.get_geometry()
        a,b,W,H=area.x,area.y,area.width,area.height
    else:a,b,W,H=dock.monitor
    width,height=min(W-56,990),min(H-138,680)
    w=Gtk.Window(title='EVMS · '+title)
    if not preferences:dock.launcher_window=w
    w.set_decorated(False)
    w.set_keep_above(not preferences)
    w.set_skip_taskbar_hint(not preferences)
    w.set_name('evms-launch')
    w.set_default_size(width,height)
    w.move(a+(W-width)//2,b+(H-height)//2)
    w.set_app_paintable(True)
    screen=w.get_screen()
    visual=screen.get_rgba_visual()
    if visual:w.set_visual(visual)
    box=tool_box(w)
    box.set_border_width(26)
    # A single small sample keeps the frosted texture static while tiles animate.
    try:
        snap=Gdk.pixbuf_get_from_window(screen.get_root_window(),a+(W-width)//2,b+(H-height)//2,width,height)
        frost=focus_image(snap)
    except (GLib.Error,RuntimeError):frost=None
    cache={}
    def backdrop(win,ctx):
        size=win.get_allocated_width(),win.get_allocated_height()
        if size not in cache:
            cache.clear()
            x,y=size
            image=cache[size]=cairo.ImageSurface(cairo.FORMAT_ARGB32,x,y)
            c=cairo.Context(image)
            glass.outline(c,1,1,x-2,y-2,38)
            c.save();c.clip_preserve()
            if frost:
                c.save()
                c.scale(x/frost.get_width(),y/frost.get_height())
                Gdk.cairo_set_source_pixbuf(c,frost,0,0)
                c.get_source().set_extend(cairo.EXTEND_PAD)
                c.paint();c.restore()
            grad=cairo.LinearGradient(0,0,x*.28,y)
            for p,r,g,blue,opacity in [(0,.25,.31,.43,.72),(.32,.08,.12,.20,.77),(.85,.055,.07,.13,.82),(1,.16,.19,.28,.8)]:
                grad.add_color_stop_rgba(p,r,g,blue,opacity if frost else .96)
            c.set_source(grad);c.paint();c.restore()
            rim=cairo.LinearGradient(0,0,0,y)
            for p,v in [(0,.78),(.3,.23),(.86,.14),(1,.47)]:rim.add_color_stop_rgba(p,1,1,1,v)
            c.set_source(rim);c.set_line_width(1.5);c.stroke()
        draw_shaped(win,ctx,cache[size],True,size)
        return False
    w.connect('draw',backdrop)
    css=Gtk.CssProvider()
    css.load_from_data(b"""
    #evms-launch, #evms-launch viewport, #evms-launch scrolledwindow, #evms-launch flowbox, #evms-launch flowboxchild {background:transparent; border:none; box-shadow:none;}
    #evms-launch flowboxchild {padding:4px;}
    #evms-launch button {background:rgba(255,255,255,.09); color:white; border:1px solid rgba(255,255,255,.17); border-radius:20px; box-shadow:inset 0 1px rgba(255,255,255,.09); padding:7px; transition:all 160ms ease-out;}
    #evms-launch flowbox button {background-image:linear-gradient(155deg,rgba(255,255,255,.10),rgba(255,255,255,.01)); border-radius:25px; padding:12px 4px 10px 4px;}
    #evms-launch button:hover, #evms-launch button:focus {background-color:rgba(180,218,255,.26); border-color:rgba(232,246,255,.72); box-shadow:0 3px 6px rgba(6,12,30,.28);}
    #evms-launch flowbox button:hover {padding-top:7px; padding-bottom:15px; border-radius:31px;}
    #evms-launch flowbox button:active {padding-top:14px; padding-bottom:8px; background-color:rgba(122,193,255,.42);}
    #evms-launch label {color:#f7faff; text-shadow:0 1px 2px rgba(0,0,0,.4);}
    #evms-launch entry {
      background:linear-gradient(to bottom,rgba(18,34,57,.90),rgba(46,66,92,.88));
      color:#ffffff;caret-color:#ffffff;min-height:26px;
      border:1px solid rgba(220,240,255,.70);border-radius:15px;padding:6px 13px;
      margin:3px;box-shadow:inset 0 1px rgba(255,255,255,.17),0 2px 4px rgba(3,10,26,.20);
    }
    #evms-launch entry:focus {border-color:#a7daff;box-shadow:0 0 0 2px rgba(113,193,255,.38),inset 0 1px rgba(255,255,255,.16);}
    #evms-launch entry selection {background:#3677be;color:white;}
    """)
    Gtk.StyleContext.add_provider_for_screen(screen,css,710)
    def clean(*args):
        if not preferences:dock.launcher_window=None
        Gtk.StyleContext.remove_provider_for_screen(screen,css)
    w.connect('destroy',clean)
    top=Gtk.Box(spacing=16)
    heading=Gtk.Label()
    heading.set_markup('<span size="large" weight="bold">'+title+'</span>')
    handle=Gtk.EventBox(visible_window=True)
    local_style(handle,"eventbox {background:transparent;}")
    handle.set_name('evms-programme-griff')
    heading.set_xalign(0)
    heading.set_ellipsize(3)
    handle.add(heading)
    handle.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    handle.connect('button-press-event',lambda _,event:move_programmes(w,event))
    def pointer(widget):
        cursor=Gdk.Cursor.new_from_name(w.get_display(),'grab')
        if cursor and widget.get_window():widget.get_window().set_cursor(cursor)
    handle.connect('realize',pointer)
    top.pack_start(handle,True,True,8)
    search=Gtk.Entry(width_chars=max(9,min(26,(width-375)//10)))
    search.set_name('evms-programme-suche')
    search.set_placeholder_text(title+' suchen')
    reveal=Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_LEFT,transition_duration=175)
    reveal.add(search)
    lens=Gtk.Button.new_from_icon_name('system-search-symbolic',Gtk.IconSize.BUTTON)
    lens.set_tooltip_text(title+' suchen · Strg+F')
    def toggle_search(on):
        reveal.set_reveal_child(on)
        if on:search.grab_focus()
        else:
            search.set_text('')
            lens.grab_focus()
    lens.connect('clicked',lambda *_:toggle_search(not reveal.get_reveal_child()))
    top.pack_end(classic_keys(w) if preferences else tool_button('×',w.destroy),False,False,0)
    top.pack_end(lens,False,False,0)
    top.pack_end(reveal,False,False,0)
    box.pack_start(top,False,False,0)
    grid=Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=True)
    cols=max(2,min(7,(width-72)//130))
    if preferences:
        cols=max(1,min(5,(width-64)//174))
        grid.set_column_spacing(14);grid.set_row_spacing(14)
        grid.set_name('evms-settings-tiles')
    grid.set_max_children_per_line(cols)
    grid.set_min_children_per_line(cols)
    grid.set_valign(Gtk.Align.START)
    grid.set_filter_func(lambda row:search.get_text().strip().casefold() in row.get_child().terms)
    scroll=Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    scroll.add(grid)
    box.pack_start(scroll,True,True,0)
    if preferences:
        status=Gtk.Label(xalign=0,ellipsize=3)
        status.set_no_show_all(True)
        box.pack_start(status,False,False,0)
    def start(app):
        if preferences:
            try:
                if app is None:sp.Popen(['xfce4-settings-manager'])
                else:app.launch([],None)
            except (OSError,ValueError,GLib.Error) as err:
                status.set_text(str(err));status.show()
            return
        w.destroy()
        try:
            kind=next((kind for kind in ('writer','sheets','slides')
                       if app.get_id()=='evms-office-'+kind+'.desktop' and
                       app.get_commandline()=='/usr/bin/evms-center --office-launch '+kind),None)
            if kind and office_command():
                launch_once(dock.opening_until,'office-'+kind,lambda:office_launch(kind))
            elif app.get_id()=='xfce-settings-manager.desktop':settings_gallery()
            else:app.launch([],None)
        except (OSError,ValueError,GLib.Error) as err:dock.pin_error(err)
    apps=settings_entries()+[None] if preferences else sorted((app for app in Gio.AppInfo.get_all() if app.should_show()),key=lambda app:app.get_display_name().casefold())
    for app in apps:
        name=app.get_display_name() if app else 'Xfce-Ansicht'
        btn=Gtk.Button()
        btn.terms=(name+' '+((app.get_executable() or '') if app else 'xfce4-settings-manager')).casefold()
        btn.set_tooltip_text(name)
        tile=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9)
        if preferences:
            key=app.get_string('Icon') if app else 'org.xfce.settings.editor'
            pix=glossy_icon(key or 'preferences-system')
            img=Gtk.Image.new_from_pixbuf(pix)
            btn.set_size_request(142,140)
        else:
            img=Gtk.Image.new_from_gicon(app.get_icon() or Gio.ThemedIcon.new('application-x-executable'),Gtk.IconSize.DIALOG)
            img.set_pixel_size(54)
        tile.add(img)
        caption=Gtk.Label(label=name,max_width_chars=16 if preferences else 12)
        caption.set_line_wrap(True);caption.set_lines(2);caption.set_ellipsize(3);caption.set_justify(Gtk.Justification.CENTER)
        tile.add(caption)
        btn.add(tile)
        btn.connect('clicked',lambda _,item=app:start(item))
        grid.add(btn)
    def first(*args):
        for row in grid.get_children():
            if row.get_child_visible():
                row.get_child().clicked()
                break
    def changed(*args):
        grid.invalidate_filter()
        scroll.get_vadjustment().set_value(0)
    search.connect('changed',changed)
    search.connect('activate',first)
    def keypress(_,e):
        if e.keyval==Gdk.KEY_Escape:
            if reveal.get_reveal_child():toggle_search(False)
            else:w.destroy()
            return True
        if e.state & Gdk.ModifierType.CONTROL_MASK and e.keyval==Gdk.KEY_f:
            toggle_search(True)
            return True
        if not reveal.get_reveal_child() and not e.state & (Gdk.ModifierType.CONTROL_MASK|Gdk.ModifierType.MOD1_MASK):
            char=chr(Gdk.keyval_to_unicode(e.keyval))
            if char.isprintable() and not char.isspace():
                toggle_search(True)
                search.set_text(char);search.set_position(-1)
                return True
        return False
    w.connect('key-press-event',keypress)
    def watch():
        if dock.launcher_window is w:w.connect('focus-out-event',lambda *_:w.destroy())
        return False
    if not preferences:GLib.timeout_add(260,watch)
    animate=screen.is_composited() and Gtk.Settings.get_default().get_property('gtk-enable-animations')
    if animate:w.set_opacity(.05)
    w.show_all();w.present();lens.grab_focus()
    if animate:
        began=time.monotonic()
        def fade(win,clock):
            t=min(1,(time.monotonic()-began)/.19)
            win.set_opacity(1-.95*(1-t)**3)
            return t<1
        w.add_tick_callback(fade)
    return w

def covers_monitor(screen,monitor):
    a,b,w,h=monitor
    workspace=screen.get_active_workspace()
    if not workspace:return False
    for task in reversed(screen.get_windows_stacked()):
        if task.is_minimized() or not task.is_visible_on_workspace(workspace):continue
        if not (task.is_maximized() or task.is_fullscreen()):continue
        x,y,W,H=task.get_geometry()
        if x<=a+w//2<x+W and y<=b+h//2<y+H:return True
    return False

def split_bounds(rect,slot):
    x,y,w,h=rect
    if slot==0:return rect
    size=w//(2 if slot==1 else 3)
    return (x if slot==1 else x+w-size,y,size,h)

SNAP_CHOICES=((1,'½ links'),(0,'Vollbild'),(2,'⅓ rechts'))

def snap_unit(width):
    return max(1,min(142,(width-24)//3))

def snap_target(rect,x,y):
    a,b,w,h=rect
    unit=snap_unit(w)
    index=int((x-a-w/2+unit*1.5)//unit)
    if 0<=index<3 and 0<=y-b<=174:return SNAP_CHOICES[index][0]

def snap_glass(c,unit,slot):
    fresh(c)
    for i,(choice,label) in enumerate(SNAP_CHOICES):
        x=10+i*unit
        mid=x+unit/2
        selected=slot==choice
        y=6 if selected else 11
        panel(c,x+5,y,unit-10,96,19,'ice' if selected else 'crystal')
        if selected:
            glass.outline(c,x+6,y+1,unit-12,94,18)
            c.set_source_rgba(.36,.78,1,.95);c.set_line_width(2);c.stroke()
        glass.outline(c,mid-26,y+16,52,34,5)
        c.set_source_rgba(1,1,1,.92);c.set_line_width(1.6);c.stroke()
        glass.outline(c,*split_bounds((mid-22,y+20,44,26),choice),3)
        c.set_source_rgba(*((.60,.91,1,1) if selected else (1,1,1,.76)));c.fill()
        text(c,label,mid,y+77,14,bold=True,center=True,limit=unit-20)
    return True

class Snap:
    """Track actual frame motion during a primary-button drag, never just a tab or text selection."""
    def __init__(self,dock,api):
        self.dock,self.api=dock,api
        self.last=self.drag=self.preview=self.slot=None
        GLib.timeout_add(65,self.poll)
    def close(self):
        if self.preview:self.preview.destroy()
        self.preview=self.drag=self.slot=None
    def place(self,task,rect,slot):
        if task not in self.dock.screen.get_windows() or task.is_fullscreen() or task.is_minimized():return False
        if slot==0:
            task.set_fullscreen(True)
            return False
        if task.is_maximized():
            task.unmaximize()
            GLib.timeout_add(160,self.resize,task,rect,slot)
        else:self.resize(task,rect,slot)
        return False
    def resize(self,task,rect,slot):
        if task in self.dock.screen.get_windows() and not task.is_fullscreen() and not task.is_minimized():
            m=self.api.WindowMoveResizeMask
            scale=self.dock.win.get_scale_factor()
            task.set_geometry(self.api.WindowGravity.STATIC,m(15),
                              *(n*scale for n in split_bounds(rect,slot)))
        return False
    def show(self,rect):
        a,b,W,H=rect
        self.rect=rect
        w=self.preview=newwin(True,overlay=True)
        w.set_title('EVMS · Fenster anordnen')
        unit=snap_unit(W)
        width=unit*3+20
        w.connect('draw',lambda win,c:snap_glass(c,unit,self.slot))
        put(w,a+(W-width)//2,b+54,width,120)
        w.get_window().input_shape_combine_region(cairo.Region(),0,0)
    def poll(self):
        root=Gdk.get_default_root_window()
        _,x,y,state=root.get_device_position(root.get_display().get_default_seat().get_pointer())
        down=bool(state&Gdk.ModifierType.BUTTON1_MASK)
        self.dock.edge(x,y,down)
        screen=self.dock.screen
        task=screen.get_active_window()
        if self.dock.picker or Snip.current or not task or task.is_fullscreen() or task.is_minimized() or task.get_window_type()!=self.api.WindowType.NORMAL:
            self.last=None
            self.close()
            return True
        now=(task,tuple(task.get_geometry()),x,y)
        prev,self.last=self.last,now
        if not down:
            if self.preview and task==self.drag:
                slot=snap_target(self.rect,x,y)
                if slot is not None:GLib.timeout_add(120,self.place,task,self.rect,slot)
            self.close()
            return True
        if not prev or prev[0]!=task:
            self.close()
            return True
        scale=self.dock.win.get_scale_factor()
        if not self.drag:
            _,(a,b,w,h),px,py=prev
            if (not a<=px*scale<a+w or not b-8*scale<=py*scale<=b+72*scale or
                    now[1][:2]==(a,b) or (px,py)==(x,y) or
                    (now[1][2:]!=(w,h) and abs(y*scale-now[1][1])>72*scale)):return True
            self.drag=task
        rect=next((r for r in rects() if r[0]<=x<r[0]+r[2] and r[1]<=y<r[1]+r[3]),None)
        if not rect or (self.preview and (rect!=self.rect or y-rect[1]>180)):
            self.close()
            return True
        if not self.preview and y-rect[1]<=12:
            try:self.show(rect)
            except Exception:
                self.close();traceback.print_exc()
                return True
        if self.preview:
            slot=snap_target(rect,x,y)
            if slot!=self.slot:self.slot=slot;self.preview.queue_draw()
        return True

class DesktopCorner:
    # Minimize ordinary task windows on this workspace. EVMS desktop widgets
    # stay mapped. Never send a close request or touch another workspace.
    def __init__(self,dock):
        self.dock=dock
        self.pressed=False
        self.cooldown=0
        self.waiting=None
        self.preview=[]
        self.win=w=newwin(True,overlay=True)
        w.set_title('EVMS · Schreibtisch anzeigen')
        w.connect('draw',lambda _,c:(fresh(c),True)[1])
        w.connect('button-press-event',self.press)
        w.connect('button-release-event',self.release)
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        w.connect('enter-notify-event',self.enter)
        w.connect('leave-notify-event',self.leave)
    def enter(self,w,e):
        if not self.waiting and not self.preview and not e.state&Gdk.ModifierType.BUTTON1_MASK:
            self.waiting=GLib.timeout_add(330,self.peek)
        return True
    def peek(self):
        self.waiting=None
        if not self.pressed and self.win.get_visible() and not Snip.current:
            self.preview=self.dock.show_desktop()
        return False
    def leave(self,*args):
        if self.waiting:
            GLib.source_remove(self.waiting);self.waiting=None
        old,self.preview=self.preview,[]
        if old:
            screen=self.dock.screen
            live=screen.get_windows()
            for task in reversed(old):
                if task in live and task.is_on_workspace(screen.get_active_workspace()) and task.is_minimized():
                    task.unminimize(Gtk.get_current_event_time())
        return True
    def update(self,enabled):
        if not enabled or self.dock.picker or Snip.current:
            self.leave()
            self.win.hide()
            self.pressed=False
            return
        a,b,W,H=self.dock.monitor
        put(self.win,a+W-14,b+H-14,14,14)
    def press(self,w,e):
        self.pressed=time.monotonic()>=self.cooldown and e.button==1 and e.type==Gdk.EventType.BUTTON_PRESS
        return True
    def release(self,w,e):
        pressed,self.pressed=self.pressed,False
        if pressed and e.button==1 and 0<=e.x<14 and 0<=e.y<14:
            self.cooldown=time.monotonic()+.45
            if self.preview:self.preview=[]
            else:self.dock.show_desktop()
        return True


class Dock:
    def __init__(self):
        gi.require_version('Wnck','3.0')
        gi.require_version('GdkX11','3.0')
        from gi.repository import Wnck,GdkX11
        self.x11=GdkX11
        self.screen=Wnck.Screen.get_default()
        self.screen.force_update()
        self.pins=pinned()
        # Normal desktop layer at rest. The popup can cross a fullscreen
        # Xfwm window without focusing it or changing its geometry.
        self.win=self.back=newwin(False)
        self.back.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.back.stick()
        self.front=newwin(True,overlay=True)
        self.edge_blocked=False
        self.ready=self.running=False
        self.native_requested=False
        self.items=[]
        self.ids=[]
        self.targets={}
        self.picker=None
        self.corner=DesktopCorner(self)
        self.snap=Snap(self,Wnck)
        self.opening_until={}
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
        for w in (self.back,self.front):self.bind_window(w)
    def bind_window(self,w):
        w.set_title('EVMS Dock')
        w.connect('draw',self.draw)
        w.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        w.connect('enter-notify-event',self.motion)
        w.connect('motion-notify-event',self.motion)
        w.connect('leave-notify-event',self.leave)
        w.connect('button-press-event',self.press)
        w.connect('button-release-event',self.release)
        w.drag_dest_set(Gtk.DestDefaults.MOTION|Gtk.DestDefaults.HIGHLIGHT,[],Gdk.DragAction.COPY)
        w.drag_dest_add_uri_targets()
        w.connect('drag-drop',self.request_drop)
        w.connect('drag-data-received',self.drop_apps)
    def layer(self,front):
        target=self.front if front else self.back
        if self.win is target:return
        pos=self.win.target
        previous=self.win
        self.win=target
        self.shape=self.hovered=None
        put(target,*pos)
        target.queue_draw()
        previous.hide()
    def dismiss(self):
        if self.win is self.front:
            self.edge_blocked=True
            self.layer(False)
    def edge(self,x,y,down):
        if not self.win.get_visible() or self.press_at is not None:return
        a,b,W,H=self.monitor
        dx=abs(x-a-W/2)
        bottom=b+H-1-y
        hot=0<=bottom<18 and a<=x<a+W
        if not hot:self.edge_blocked=False
        if self.win is self.front:
            if hot:return
            width=self.shape[2] if self.shape else self.win.target[2]
            if not (0<=bottom<self.gap+92 and dx<=width/2+8):self.layer(False)
        elif hot and not (self.edge_blocked or down or self.picker or Snip.current):
            self.layer(True)
    def request_drop(self,w,context,x,y,stamp):
        target=w.drag_dest_find_target(context,None)
        if not target:return False
        w.drag_get_data(context,target,stamp)
        return True
    def persist(self,keys):
        commit(dockPins=keys)
        self.hovered=self.held=self.press_at=None
        self.update(load(),rects())
    def pin_error(self,err):
        msg=Gtk.MessageDialog(text=str(err),buttons=Gtk.ButtonsType.OK)
        msg.run();msg.destroy()
    def add_keys(self,keys,index):
        if not keys:return
        if not all(pin_valid(k) for k in keys):raise ValueError('Ungültige Verknüpfung.')
        self.persist(pin_move(self.ids,keys,min(index,len(self.ids))))
    def drop_apps(self,w,context,x,y,data,info,stamp):
        try:
            keys=[drop_pin(uri,self.pins) for uri in data.get_uris() or []]
            if not keys:raise ValueError('Bitte eine App-Verknüpfung auswählen.')
            index=sum(cx<x for cx,_,_ in self.geo[:len(self.ids)])
            self.add_keys(keys,index)
        except (OSError,ValueError,TypeError,GLib.Error) as err:
            Gtk.drag_finish(context,False,False,stamp)
            self.pin_error(err)
        else:Gtk.drag_finish(context,True,False,stamp)
    def add_app(self,index,task=None):
        try:
            apps=[app for app in Gio.AppInfo.get_all() if app.get_id() and app.should_show()]
            if task:
                key=task_key(task)
                if key in OFFICE_GROUPS:
                    self.add_keys([next(p for p,k in OFFICE_KEYS.items() if k==key[7:])],index)
                    return
                match=[app for app in apps if key in (app_key(app.get_id()),app_key(Path(app.get_executable() or '').name),app_key(app.get_startup_wm_class()))]
                if len(match)==1:
                    self.add_keys([app_pin(match[0],self.pins)],index)
                    return
            dialog=glass_window(Gtk.Dialog(title='App zur Leiste hinzufügen'))
            dialog.set_default_size(420,440)
            dialog.add_buttons('Abbrechen',Gtk.ResponseType.CANCEL,'Hinzufügen',Gtk.ResponseType.OK)
            box=dialog.get_content_area()
            box.set_border_width(12);box.set_spacing(8)
            search=Gtk.SearchEntry(placeholder_text='App suchen')
            box.pack_start(search,False,False,0)
            scroll=Gtk.ScrolledWindow()
            box.pack_start(scroll,True,True,0)
            rows=Gtk.ListBox()
            scroll.add(rows)
            for app in sorted(apps,key=lambda a:a.get_display_name().casefold()):
                row=Gtk.ListBoxRow()
                row.app=app
                line=Gtk.Box(spacing=10,border_width=5)
                if app.get_icon():line.add(Gtk.Image.new_from_gicon(app.get_icon(),Gtk.IconSize.LARGE_TOOLBAR))
                line.add(Gtk.Label(label=app.get_display_name(),xalign=0))
                row.add(line);rows.add(row)
            rows.set_filter_func(lambda row:search.get_text().casefold() in row.app.get_display_name().casefold())
            def filter_apps(*_):
                rows.invalidate_filter()
                first=next((r for r in rows.get_children() if r.get_child_visible()),None)
                if first:rows.select_row(first)
            search.connect('search-changed',filter_apps)
            search.connect('activate',lambda *_:dialog.response(Gtk.ResponseType.OK))
            rows.connect('row-activated',lambda *_:dialog.response(Gtk.ResponseType.OK))
            dialog.show_all();search.grab_focus()
            answer=dialog.run();chosen=rows.get_selected_row()
            selected=chosen.app if chosen and chosen.get_child_visible() else None
            dialog.destroy()
            if answer==Gtk.ResponseType.OK and selected:self.add_keys([app_pin(selected,self.pins)],index)
        except (OSError,ValueError,TypeError,GLib.Error) as err:self.pin_error(err)
    def update(self,d,rs):
        r=primary(rs,d.get('side'))
        self.monitor=r
        try:self.corner.update(d.get('closeCorner',True) and self.win.get_screen().is_composited())
        except (AttributeError,TypeError,GLib.Error):self.corner.win.hide()
        if self.picker and (r!=self.picker.monitor or any(t not in self.screen.get_windows() for t in self.picker.tasks)):
            self.picker.close()
        if not enabled(d,'dock') or not self.win.get_screen().is_composited():
            if self.running or not self.native_requested:panel_cmd(True)
            self.native_requested=True
            self.dismiss()
            self.win.hide()
            self.running=False
            self.shape=None
            return
        self.native_requested=False
        a,b,W,H=r
        stamp=file_stamp(channel.LAST)
        if not hasattr(self,'design_cache') or stamp!=self.design_stamp:
            self.design_cache=dockdesign()
            self.design_stamp=stamp
        design=self.design_cache
        self.gap=design.get('gap',16)
        self.zoom=design.get('zoom',True)
        self.wave=d.get('wave',True) is True
        self.lift=d.get('lift',3) if type(d.get('lift'))==int and 0<=d['lift']<=8 else 3
        self.tone=design.get('color','graphite')
        if self.press_at is not None:return
        self.ids=order(d)
        for key in list(self.pins):
            if key not in ORDER and key not in self.ids:self.pins.pop(key)
        for key in self.ids:
            if key not in self.pins:self.pins[key]=app_item(key)
        self.ids=unique_pins(self.ids,self.pins)
        tasks=[x for x in self.screen.get_windows() if not x.is_skip_tasklist()]
        self.tasks=tasks
        n=max(1,int(W/42)-len(self.ids)-3)
        self.items,self.targets=dock_groups(self.ids,self.pins,tasks,n)
        width=min(W,int(55*(len(self.items)+2.4)+50))
        height=166
        put(self.win,a+(W-width)//2,b+H-height,width,height)
        if not self.running:self.clear_reservation()
        visual=(tuple(self.ids),tuple((name,pix) for name,pix,_ in self.items),
                tuple((key,len(group)) for key,group in self.targets.items()),
                tuple(len(group) for _,_,group in self.items[len(self.ids):]),
                self.gap,self.zoom,self.wave,self.lift,self.tone)
        if visual!=getattr(self,'visual',None):
            self.visual=visual
            self.win.queue_draw()
    def clear_reservation(self):
        # A floating dock must never reserve any part of the application work area.
        win=self.win.get_window()
        if win and shutil.which('xprop'):
            try:xid=self.x11.X11Window.get_xid(win)
            except (TypeError,AttributeError):return
            sp.Popen(['xprop','-id',str(xid),'-remove','_NET_WM_STRUT','-remove','_NET_WM_STRUT_PARTIAL'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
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
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
        self.geo,width=dockpaint(cairo.Context(image),W,H,icons,title,self.gap,self.tone,self.tide.center.x,self.tide.power.x,hint,self.held,bounce,self.tide.tail.x,self.zoom,self.wave,self.lift)
        ctx=cairo.Context(image)
        for i,(x,y,sz) in enumerate(self.geo):
            windows=self.targets.get(self.ids[i],[]) if i<len(self.ids) else self.items[i][2]
            if windows:
                document=(self.ids[i] in OFFICE_KEYS if i<len(self.ids) else self.items[i][0] in OFFICE_LABELS)
                if not document or len(windows)>1:
                    badge(ctx,x+.34*sz,y+(.33 if document else -.34)*sz,len(windows))
        draw_shaped(w,c,image)
        mask=(max(0,int((W-width)/2)),max(0,H-self.gap-83),int(width),88)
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
            GLib.timeout_add(25,self.frame)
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
            if i>=len(self.ids) and abs(x-e.x)>8 and self.items[i][2]:
                self.held=i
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
    def show_desktop(self):
        hidden=[]
        workspace=self.screen.get_active_workspace()
        for task in list(self.screen.get_windows_stacked())[::-1]:
            if task.is_skip_tasklist() or task.is_minimized():continue
            if workspace and not task.is_on_workspace(workspace):continue
            task.minimize()
            hidden.append(task)
        return hidden
    def choose_windows(self,windows):
        if self.picker:return False
        live=self.screen.get_windows()
        windows=[t for t in windows if t in live]
        if len(windows)==1:self.activate(windows[0],select=True)
        elif windows:
            Switcher(self,windows)
            if not self.picker:
                popup(None,[(t.get_name() or 'Fenster',lambda t=t:self.activate(t,select=True)) for t in windows])
        return False
    def activate(self,task,select=False):
        tm=Gtk.get_current_event_time()
        if not select and task.is_active() and not task.is_minimized():task.minimize()
        else:
            ws=task.get_workspace()
            if ws and ws!=self.screen.get_active_workspace():ws.activate(tm)
            if task.is_minimized():task.unminimize(tm)
            task.activate(tm)
    def press(self,w,e):
        if e.button==3:
            actions=[('Einstellungen',settings_gallery),('Schreibtisch anzeigen',self.show_desktop),('EVMS-Schere · Bildschirmausschnitt',lambda:GLib.timeout_add(260,snip)),('EVMS-Zentrale',settings),('Alle Anwendungen',lambda:launcher(self)),('EVMS Office',office_menu),('Druckcenter',lambda:sp.Popen(['/usr/bin/evms-center','--printers']))]
            active=self.screen.get_active_window()
            if active and active.is_fullscreen():
                actions.insert(0,('Vollbild beenden',lambda:active.set_fullscreen(False)))
            index=self.hit(e.x)
            actions.insert(0,('App hinzufügen …',lambda:self.add_app(len(self.ids))))
            if index is not None and index<len(self.ids):
                pin=self.ids[index]
                actions.insert(0,('„'+self.items[index][0]+'“ aus der Leiste entfernen',lambda:self.persist([k for k in self.ids if k!=pin])))
            elif index is not None and index<len(self.items) and self.items[index][2]:
                task=self.items[index][2][0]
                actions.insert(0,('An Leiste anheften',lambda:self.add_app(len(self.ids),task)))
            actions.extend((name,lambda k=kind:sp.Popen(['/usr/bin/evms-center','--office-launch',k])) for kind,name,*_ in OFFICE_APPS)
            actions.extend(((t.get_name() or 'Fenster')[:55],lambda t=t:self.activate(t)) for t in self.tasks)
            actions.append(('Abmelden oder ausschalten',lambda:sp.Popen(['xfce4-session-logout'])))
            popup(e,actions)
            self.dismiss()
        elif e.button==1 and self.geo:self.press_at=(self.hit(e.x),e.x)
        return True
    def release(self,w,e):
        if not self.press_at or e.button!=1:return True
        i,_=self.press_at
        self.press_at=None
        self.dismiss()
        if self.held is not None and i>=len(self.ids):
            self.held=self.hovered=None
            if 0<=e.y<w.get_allocated_height() and self.items[i][2]:
                index=sum(cx<e.x for cx,_,_ in self.geo[:len(self.ids)])
                self.add_app(index,self.items[i][2][0])
            self.animate()
        elif self.held is not None:
            commit(dockPins=self.ids)
            self.held=None
            self.hovered=self.hit(e.x) if 0<=e.y<w.get_allocated_height() and abs(e.x-w.get_allocated_width()/2)<(len(self.items)*55+22)/2 else None
            self.animate()
        elif i==self.hit(e.x) and i<len(self.items):
            self.bounce=(i,time.monotonic())
            self.animate()
            item=self.items[i][2]
            try:
                if i<len(self.ids):
                    pin=self.ids[i]
                    if pin.startswith('local:'):item=resolve_pin(pin)
                elif not self.ids and not item:
                    self.add_app(0)
                    return True
                windows=self.targets.get(self.ids[i],[]) if i<len(self.ids) else item
                self.screen.force_update()
                live=[x for x in self.screen.get_windows() if not x.is_skip_tasklist()]
                browser=pin_key(pin,self.items[i][0],item) if i<len(self.ids) else ''
                if i<len(self.ids) and pin in OFFICE_KEYS:
                    windows=[x for x in live if task_key(x)=='office-'+OFFICE_KEYS[pin]]
                    if not windows:
                        kind=OFFICE_KEYS[pin]
                        if kind=='note' or office_command():
                            launch_once(self.opening_until,'office-'+kind,lambda:office_launch(kind))
                        else:office_menu()
                        return True
                    self.opening_until.pop('office-'+OFFICE_KEYS[pin],None)
                elif browser in BROWSERS:
                    windows=[x for x in live if task_key(x)==browser]
                    if windows:self.opening_until.pop(browser,None)
                else:windows=[x for x in windows if x in live]
                if len(windows)>1:
                    GLib.idle_add(self.choose_windows,windows)
                elif windows:self.activate(windows[0])
                elif i>=len(self.ids):return True
                elif browser in BROWSERS and item:
                    launch_once(self.opening_until,browser,lambda:item.launch([],None))
                elif self.ids[i]=='start':launcher(self)
                elif item:item.launch([],None)
                else:raise ValueError('Diese Anwendung fehlt auf dem Rechner.')
            except (OSError,ValueError,GLib.Error) as err:
                m=Gtk.MessageDialog(text=str(err),buttons=Gtk.ButtonsType.OK)
                m.run()
                m.destroy()
        return True
def file_stamp(path):
    try:
        info=path.stat()
        return info.st_ino,info.st_size,info.st_mtime_ns
    except OSError:return None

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
                self.dock.corner.win.hide()
                self.dock.win.hide()
                if self.dock.running:panel_cmd(True)
            self.dock=None
        now=time.monotonic()
        if now>=getattr(self,'storage_due',0):
            du=shutil.disk_usage(Path.home())
            self.usage=(du.total,du.free)
            self.storage_due=now+20
        stamp=file_stamp(NOTE)
        if not hasattr(self,'note_cache') or stamp!=self.note_stamp:
            self.note_cache=read_note()
            self.note_stamp=stamp
        for t in self.tiles:t.update(data,d,rs,self.usage,self.note_cache)
def selection(a,b,width,height):
    x1,x2=sorted(clamp(int(x),0,width) for x in (a[0],b[0]))
    y1,y2=sorted(clamp(int(y),0,height) for y in (a[1],b[1]))
    return x1,y1,x2-x1,y2-y1

def save_capture(image):
    chooser=Gtk.FileChooserDialog(title='Ausschnitt speichern',action=Gtk.FileChooserAction.SAVE)
    chooser.add_buttons('Abbrechen',Gtk.ResponseType.CANCEL,'Speichern',Gtk.ResponseType.OK)
    chooser.set_do_overwrite_confirmation(True)
    folder=GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    if folder and Path(folder).is_dir():chooser.set_current_folder(folder)
    chooser.set_current_name(time.strftime('Ausschnitt %Y-%m-%d %H-%M-%S.png'))
    try:
        if chooser.run()==Gtk.ResponseType.OK:
            path=Path(chooser.get_filename())
            if path.suffix.lower()!='.png':
                path=Path(str(path)+'.png')
                if path.exists():raise FileExistsError(str(path))
            glass.write(path,image.save_to_bufferv('png',[],[])[1])
    except (OSError,GLib.Error) as err:
        msg=Gtk.MessageDialog(text=str(err),buttons=Gtk.ButtonsType.OK)
        msg.run();msg.destroy()
    finally:chooser.destroy()

def capture_preview(image):
    pop=Gtk.Window()
    pop.set_title('Ausschnitt kopiert')
    pop.set_keep_above(True);pop.set_focus_on_map(False);pop.set_accept_focus(False)
    pop.set_skip_taskbar_hint(True);pop.set_decorated(False)
    row=Gtk.Box(spacing=8);row.set_border_width(10);pop.add(row)
    scale=min(80/image.get_width(),50/image.get_height(),1)
    row.add(Gtk.Image.new_from_pixbuf(image.scale_simple(max(1,round(image.get_width()*scale)),max(1,round(image.get_height()*scale)),GdkPixbuf.InterpType.BILINEAR)))
    row.add(Gtk.Label(label='Kopiert · Strg+V'))
    for title,save in [('Speichern …',True),('×',False)]:
        button=Gtk.Button(label=title)
        def done(_,save=save):
            pop.destroy()
            if save:save_capture(image)
        button.connect('clicked',done)
        row.add(button)
    x,y,W,H=rects()[0]
    pop.show_all()
    pop.move(x+max(0,W-pop.get_size()[0]-24),y+H-pop.get_size()[1]-110)
    GLib.timeout_add_seconds(9,lambda:(pop.destroy(),False)[1])

class Snip:
    current=None
    def __init__(self):
        root=Gdk.get_default_root_window()
        self.W,self.H=root.get_width(),root.get_height()
        self.frame=Gdk.pixbuf_get_from_window(root,0,0,self.W,self.H)
        if self.frame is None:raise RuntimeError('Bildschirmaufnahme nicht verfügbar')
        self.scale=self.frame.get_width()/self.W
        self.start=self.end=None
        self.win=w=Gtk.Window(type=Gtk.WindowType.POPUP)
        w.set_app_paintable(True);w.set_keep_above(True)
        w.set_default_size(self.W,self.H);w.move(0,0)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|Gdk.EventMask.POINTER_MOTION_MASK)
        w.connect('draw',self.draw)
        w.connect('button-press-event',self.press)
        w.connect('motion-notify-event',self.move)
        w.connect('button-release-event',self.release)
        w.connect('key-press-event',self.key)
        w.connect('grab-broken-event',lambda *_:self.close())
        w.show_all()
        self.seat=w.get_display().get_default_seat()
        cursor=Gdk.Cursor.new_from_name(w.get_display(),'crosshair')
        Snip.current=self
        result=self.seat.grab(w.get_window(),Gdk.SeatCapabilities.POINTER|Gdk.SeatCapabilities.KEYBOARD,False,cursor,None,None,None)
        if result!=Gdk.GrabStatus.SUCCESS:
            self.close()
            raise RuntimeError('Auswahl gerade nicht möglich. Bitte erneut versuchen.')
        self.timeout=GLib.timeout_add_seconds(90,self.expire)
    def expire(self):
        self.timeout=None
        self.close()
        return False
    def close(self):
        if Snip.current is self:
            Snip.current=None
            if getattr(self,'timeout',None):GLib.source_remove(self.timeout)
            self.seat.ungrab();self.win.destroy();self.frame=None
        return True
    def draw(self,w,c):
        c.save();c.scale(1/self.scale,1/self.scale)
        Gdk.cairo_set_source_pixbuf(c,self.frame,0,0);c.paint();c.restore()
        c.rectangle(0,0,self.W,self.H)
        if self.start:
            x,y,width,height=selection(self.start,self.end,self.W,self.H)
            c.rectangle(x,y,width,height)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.set_source_rgba(.01,.02,.05,.42);c.fill()
        if self.start:
            c.set_source_rgb(.55,.85,1);c.set_line_width(1)
            c.rectangle(x-.5,y-.5,width+1,height+1);c.stroke()
        else:
            a,b,W,H=rects()[0]
            panel(c,a+W/2-190,b+65,380,46,18)
            text(c,'Bereich ziehen   ·   Enter für alles   ·   Esc abbrechen',a+W/2,b+94,13,center=True)
        return True
    def press(self,w,e):
        if e.button==3:return self.close()
        if e.button==1:self.start=self.end=(e.x,e.y);w.queue_draw()
        return True
    def move(self,w,e):
        if self.start:self.end=(e.x,e.y);w.queue_draw()
        return True
    def release(self,w,e):
        if e.button==1 and self.start:self.copy(self.start,(e.x,e.y))
        return True
    def key(self,w,e):
        if e.keyval==Gdk.KEY_Escape:self.close()
        elif e.keyval in (Gdk.KEY_Return,Gdk.KEY_KP_Enter):self.copy((0,0),(self.W,self.H))
        return True
    def copy(self,a,b):
        x,y,width,height=selection(a,b,self.W,self.H)
        if not width or not height:return self.close()
        try:
            image=self.frame.new_subpixbuf(*(round(i*self.scale) for i in (x,y,width,height))).copy()
        finally:self.close()
        clip=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clip.set_image(image)
        capture_preview(image)

def snip():
    if Snip.current is not None:return False
    try:Snip()
    except (GLib.Error,RuntimeError) as err:
        msg=Gtk.MessageDialog(text=str(err),buttons=Gtk.ButtonsType.OK)
        msg.run();msg.destroy()
    return False

# The shortcut forwards a request to the desktop process. Only that process
# owns the clipboard, so the helper can exit without losing the selection.
def snip_launcher():
    directory=Path(GLib.get_user_data_dir())/'applications'
    directory.mkdir(parents=True,exist_ok=True)
    file=directory/'evms-snip.desktop'
    try:
        with file.open('x') as out:
            out.write("""[Desktop Entry]
Type=Application
Name=EVMS-Schere
GenericName=Bildschirmausschnitt
Keywords=Snipping Tool;Screenshot;Schere;Bildschirmausschnitt;
Exec=/usr/bin/evms-center --snip
Icon=edit-cut
Terminal=false
OnlyShowIn=XFCE;
Categories=Utility;Graphics;
""")
    except FileExistsError:pass

def snip_listener():
    app=Gio.Application(application_id='de.evms.Desktop.Snip')
    app.connect('activate',lambda *_:GLib.timeout_add(180,snip))
    app.register(None)
    return app

def snip_shortcut():
    base=['xfconf-query','-c','xfce4-keyboard-shortcuts']
    props=sp.check_output(base+['-l'],text=True,timeout=3).splitlines()
    command='/usr/bin/evms-center --snip'
    for prop in props:
        shortcut=prop.rsplit('/',1)[-1].lower().replace('<mod4>','<super>')
        if shortcut in ('<shift><super>s','<super><shift>s'):
            value=sp.check_output(base+['-p',prop],text=True,timeout=3).strip()
            if value==command:return 'Die Tastenkombination ist bereits eingerichtet.'
            return 'Diese Tastenkombination ist bereits belegt. Die bisherige Belegung bleibt erhalten.'
    sp.check_call(base+['-p','/commands/custom/<Shift><Super>s','-n','-t','string','-s',command],timeout=3)
    return 'Super + Umschalt + S wurde in Xfce eingetragen.'


GOODBYES=('Tschau!', 'Bis zum nächsten Mal!', 'Starkes Projekt!', 'Feierabend!', 'Bis bald, Julius!')
def page(center):
    center.page('Widgets')
    d=load()
    center.note('Klicken und ziehen zum Verschieben. Zum Schreiben direkt in die Notiz klicken. Die Positionen bleiben lokal gespeichert.')
    boxes={}
    for k,name in [('dock','Schwebendes Dock mit Zoom (ohne Platzreservierung)'),('closeCorner','Unten rechts · Vorschau bei Hover, Klick zum Behalten'),('calendar','Kalender'),('storage','Speicherplatz'),('note','Notizzettel')]:
        box=Gtk.CheckButton(label=name)
        box.set_active(enabled(d,k))
        boxes[k]=box
        center.box.add(box)
    center.note('Bahnhofsuhr · Höhe in Pixeln')
    dimensions=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,48,520,1)
    dimensions.set_value(d.get('dialHeight') or round(primary(rects(),d.get('side'))[3]*.29))
    auto=Gtk.CheckButton(label='Automatisch an Bildschirm anpassen')
    auto.set_active(not d.get('dialHeight'))
    dimensions.set_sensitive(not auto.get_active())
    auto.connect('toggled',lambda b:dimensions.set_sensitive(not b.get_active()))
    center.box.add(auto)
    center.box.add(dimensions)
    row=Gtk.Box(spacing=12)
    ink=Gtk.ColorButton()
    rgba=Gdk.RGBA()
    rgba.parse(d.get('dialInk') or channel.extra().get('clockColor') or '#fffaf7')
    ink.set_rgba(rgba)
    ink.set_title('Ziffernfarbe')
    row.add(ink)
    row.add(Gtk.Label(label='Deckkraft in %'))
    opacity=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,20,100,1)
    opacity.set_value(d.get('dialOpacity',94))
    row.pack_start(opacity,True,True,0)
    center.box.add(row)
    row=Gtk.Box(spacing=12)
    for key,title in [('flip','Fallblätter'),('seconds','Sekunden'),('showDate','Datum')]:
        box=Gtk.CheckButton(label=title)
        box.set_active(d.get(key,channel.extra().get(key,key=='flip')))
        boxes[key]=box
        row.add(box)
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
    center.note('Abschied beim Ausschalten über die Notch')
    farewell=Gtk.ComboBoxText.new_with_entry()
    farewell.append_text('Zufällig')
    for greeting in GOODBYES:farewell.append_text(greeting)
    farewell.get_child().set_max_length(48)
    farewell.get_child().set_text(d.get('farewell') or 'Zufällig')
    center.box.add(farewell)
    def apply():
        options={k:box.get_active() for k,box in boxes.items()}
        choice=farewell.get_child().get_text().strip()
        options['farewell']='' if choice=='Zufällig' else choice
        if side.get_active_id()!=load().get('side','main'):options.update({'pos_'+k:None for k in NAMES})
        rgb=ink.get_rgba()
        color='#'+''.join(f'{round(x*255):02x}' for x in (rgb.red,rgb.green,rgb.blue))
        commit(dialHeight=0 if auto.get_active() else int(dimensions.get_value()),dialInk=color,dialOpacity=int(opacity.get_value()),side=side.get_active_id(),sleep=int(delay.get_active_id() or '120'),**options)
    center.action('Anwenden',apply)
    def shortcut():
        try:message=snip_shortcut()
        except (OSError,sp.SubprocessError):message='Tastenkombination konnte nicht eingerichtet werden.'
        center.dialog(message)
    center.action('EVMS-Schere · Bildschirmausschnitt starten',lambda:sp.Popen(['/usr/bin/evms-center','--snip']))
    center.action('Ausschnitt · Super + Umschalt + S einrichten',shortcut)
    center.note('App vom Desktop in die Leiste ziehen. Rechtsklick zum Hinzufügen oder Entfernen. Offene Fenster bleiben bis zum Schließen sichtbar.')
    center.action('Standardleiste wiederherstellen',lambda:commit(dockPins=ORDER[:]))
    center.action('Anordnung zurücksetzen',lambda:commit(**{'pos_'+k:None for k in NAMES}))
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
    rs=rects()
    if not rs:return
    main=rs[0]
    try:logo=cairo.ImageSurface.create_from_png('/usr/share/plymouth/themes/evms/mark.png')
    except (OSError,cairo.Error):logo=None
    def draw(w,c):
        c.set_source_rgb(0,0,0);c.paint()
        if not w.main:return True
        W,H=w.get_allocated_width(),w.get_allocated_height()
        size=clamp(H//12,24,94)
        c.set_source_rgb(1,1,1)
        if logo is not None:
            c.save()
            scale=round(.9*size)/logo.get_width()
            c.translate(W/2-logo.get_width()*scale/2,H*.44-logo.get_height()*scale/2)
            c.scale(scale,scale);c.mask_surface(logo,0,0);c.restore()
        length=104*size/45
        y=H*.44+size*1.342
        c.set_line_width(4 if H>=778 else 3);c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgb(.26,.26,.26);c.move_to((W-length)/2,y);c.rel_line_to(length,0);c.stroke()
        progress=1 if finish is not None else .94*(1-math.exp(-(time.monotonic()-start)/.65))
        c.set_source_rgb(1,1,1);c.move_to((W-length)/2,y);c.rel_line_to(length*progress,0);c.stroke()
        return True
    finish=None
    def sync_outputs():
        nonlocal main
        monitors=list(dict.fromkeys(rects()))
        if not monitors:return
        main=monitors[0]
        for win in windows[:]:
            if win.area not in monitors:
                windows.remove(win);win.destroy()
        for area in monitors:
            win=next((x for x in windows if x.area==area),None)
            if win is None:
                a,b,width,height=area
                win=Gtk.Window(type=Gtk.WindowType.POPUP)
                win.area=area
                win.set_accept_focus(False);win.set_focus_on_map(False)
                win.set_app_paintable(True);win.set_keep_above(True)
                win.connect('draw',draw)
                win.set_default_size(width,height);win.move(a,b)
                windows.append(win)
            win.main=area==main
            win.show_all();win.queue_draw()
            win.get_window().input_shape_combine_region(cairo.Region(),0,0)
    sync_outputs()
    Gdk.Screen.get_default().connect('monitors-changed',lambda *_:sync_outputs())
    def tick():
        nonlocal finish
        now=time.monotonic()
        if finish is None:
            if marker.exists():finish=now+.25
            elif now-start>8:finish=now
        for w in windows:
            if w.main:w.queue_draw()
            if finish is None:
                if hasattr(w.get_window(),'raise_'):w.get_window().raise_()
            elif now>=finish:
                if now-finish>=.5:
                    marker.unlink(missing_ok=True)
                    Gtk.main_quit()
                    return False
                if w.main and w.get_screen().is_composited():w.set_opacity(1-(now-finish)/.5)
        return True
    GLib.timeout_add(32,tick)
    Gtk.main()



