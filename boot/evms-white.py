#!/usr/bin/python3 -I
"""Separate, local Plymouth theme for Debian EVMS. Never invoked by the UI updater."""
import os
from pathlib import Path
import subprocess
import sys
import math
import cairo

THEMES=Path('/usr/share/plymouth/themes')
SWITCH='/usr/sbin/plymouth-set-default-theme'

def build(source,target):
    # Reuse the installed artwork and prompt handling. Refuse unfamiliar templates.
    script=(source/'evms.script').read_text()
    if not all(token in script for token in ('length_px =','notice = Sprite ();','Image.Text (text, 1, 1, 1)','fun password','fun question','logo.SetPosition')):
        raise ValueError('Unbekannte EVMS-Vorlage')
    logo=cairo.ImageSurface.create_from_png(str(source/'mark.png'))
    if logo.get_format()!=cairo.FORMAT_ARGB32:raise ValueError('Logo ohne Transparenz')
    target.mkdir(mode=0o755)
    black=cairo.ImageSurface(cairo.FORMAT_ARGB32,logo.get_width(),logo.get_height())
    ctx=cairo.Context(black)
    ctx.set_source_rgb(0,0,0)
    ctx.mask_surface(logo,0,0)
    black.write_to_png(str(target/'mark.png'))
    frames=[]
    for i in range(25):
        image=cairo.ImageSurface(cairo.FORMAT_ARGB32,96,96)
        c=cairo.Context(image)
        c.set_line_width(10)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.arc(48,48,40,-math.pi/2,math.tau*max(.025,i/24)-math.pi/2)
        c.stroke()
        image.write_to_png(str(target/f'arc{i}.png'))
        frames.append(f'frames[{i}] = Image ("arc{i}.png").Scale (diameter, diameter);')
    pre=script[:script.index('length_px =')].replace('Color (0, 0, 0)','Color (1, 1, 1)')
    prompts=script[script.index('notice = Sprite ();'):].replace('Image.Text (text, 1, 1, 1)','Image.Text (text, 0, 0, 0)')
    body=pre+'diameter = Math.Int (size * 0.32 + 0.5);\n'+'\n'.join(frames)+'''
top_px = Math.Int (cy + 1.34 * size);
fill = Sprite (frames[0]);
fill.SetPosition (cx - diameter / 2, top_px - diameter / 2, 2);
fun progress (seconds, fraction) {
    index = Math.Int (fraction * 24);
    if (index < 0) index = 0;
    if (index > 24) index = 24;
    global.fill.SetImage (global.frames[index]);
}
Plymouth.SetBootProgressFunction (progress);
'''+prompts
    (target/'evms-white.script').write_text(body)
    (target/'evms-white.plymouth').write_text(f'''[Plymouth Theme]
Name=EVMS White
Description=EVMS white background
ModuleName=script

[script]
ImageDir={target}
ScriptFile={target}/evms-white.script
''')

def main():
    if len(sys.argv)==4 and sys.argv[1]=='preview':
        build(Path(sys.argv[2]),Path(sys.argv[3]))
        return
    if sys.argv[1:] not in (['install'],['undo']) or os.geteuid()!=0 or not sys.flags.isolated:
        raise SystemExit('sudo /usr/bin/python3 -I evms-white.py install | undo')
    os.environ['PATH']='/usr/sbin:/usr/bin:/sbin:/bin'
    current=subprocess.check_output([SWITCH],text=True).strip()
    new='evms-white' if sys.argv[1]=='install' else 'evms'
    if current==new:return
    if current!=('evms' if new=='evms-white' else 'evms-white'):
        raise SystemExit('Anderes Startdesign aktiv. Keine Änderung.')
    target=THEMES/'evms-white'
    if new=='evms-white':
        if target.is_symlink():raise SystemExit('Unerwarteter Pfad')
        if not target.exists():build(THEMES/'evms',target)
        if not (target/'evms-white.plymouth').is_file():raise SystemExit('Design unvollständig')
    try:subprocess.run([SWITCH,'-R',new],check=True)
    except subprocess.CalledProcessError:
        subprocess.run([SWITCH,'-R',current],check=True)
        raise

if __name__=='__main__':main()
