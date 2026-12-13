"""Compare full sliced kits at native x1 and x2. No Blender or screenshot required."""
import argparse
import json
import os
from pathlib import Path
import sys

if os.environ.get("LOCALAPPDATA"):
    sys.path.append(os.path.join(os.environ["LOCALAPPDATA"], "AshenAbyssTools", "pylibs"))
from PIL import Image, ImageDraw, ImageFont, ImageChops

FONT = Path(r"Y:\game\assets\fonts\NotoSerifTC-Medium.otf")
GOLD = '#edba61'
TEXT = '#dbd1bd'
DIM = '#aa9f90'


def manifest(root):
    with (root/'manifest.json').open(encoding='utf-8') as file:
        return json.load(file)


def verify(before, after, a, b):
    issues = []
    if a['scale'] != b['scale'] or b['scale'] != 2:
        issues.append('expected scale 2')
    for group in ('pieces', 'tiles'):
        if len(a[group]) != (108 if group == 'pieces' else 7):
            issues.append(f'incomplete baseline {group}')
        for name in sorted(set(a[group]) | set(b[group])):
            first, second = a[group].get(name), b[group].get(name)
            if first != second:
                issues.append(f'{name} {first} -> {second}')
                continue
            stem = name if group == 'pieces' else 'field_' + name
            for d in (1,2):
                expected = (first['w']*d//2, first['h']*d//2)
                for root in (before,after):
                    path = root / f'x{d}' / (stem+'.png')
                    try:
                        with Image.open(path) as im:
                            if im.size != expected or im.mode != 'RGBA':
                                issues.append(f'{path} {im.mode} {im.size}, expected RGBA {expected}')
                            im.verify()
                    except (OSError, SyntaxError, ValueError) as exc:
                        issues.append(str(exc))
    if issues:
        raise SystemExit("UIART comparison failed\n" + '\n'.join(issues))
    print("UIART match: 108 pieces + 7 fields, both scales, including margins, anchors and flags")


def repeat(im, width, height, fit=True):
    """Godot TileFit approximation, or native repetition for the backing tiles."""
    result = Image.new('RGBA',(width,height))
    def spans(n, size):
        if not fit:
            return [(x,x+size) for x in range(0,n,size)]
        count = max(1,int(n/size+.5))
        return [(round(i*n/count),round((i+1)*n/count)) for i in range(count)]
    for l,r in spans(width,im.width):
        for t,b in spans(height,im.height):
            result.paste(im.resize((r-l,b-t), Image.LANCZOS),(l,t))
    return result


class Board:
    def __init__(self, root, man, d):
        self.path = root / f'x{d}'
        self.meta = man['pieces']
        self.d = d
        self.image = Image.new('RGBA',(960*d,1080*d),'#110f11')
        self.fonts = {}
        self.font_path = None
        for path in (str(FONT), 'msjh.ttc'):
            try:
                ImageFont.truetype(path, 16)
                self.font_path = path
                break
            except OSError:
                continue
        self.cache = {}

    def tex(self, name, tint=None):
        if name not in self.cache:
            with Image.open(self.path/(name+'.png')) as im:
                self.cache[name] = im.convert('RGBA')
        t = self.cache[name]
        if tint:
            t = ImageChops.multiply(t,Image.new('RGBA',t.size,tint))
        return t

    def text(self, x, y, zh, en, size=19, color=TEXT, centre=False):
        if size not in self.fonts:
            try:
                if not self.font_path:
                    raise OSError('no Chinese font')
                self.fonts[size] = (ImageFont.truetype(self.font_path, size*self.d), True)
            except OSError:
                try:
                    font = ImageFont.truetype("arial.ttf",size*self.d)
                except OSError:
                    try:
                        font = ImageFont.load_default(size=size*self.d)
                    except TypeError:
                        font = ImageFont.load_default()
                self.fonts[size] = (font, False)
        font, chinese = self.fonts[size]
        draw = ImageDraw.Draw(self.image)
        s = zh if chinese else en
        left,top,right,bottom = draw.textbbox((0,0),s,font=font)
        origin = (x*self.d-((left+right)//2 if centre else left), y*self.d-(top+bottom)//2)
        draw.text(origin,s,fill=color,font=font)

    def put(self, name, x, y, w=None, h=None, tint=None):
        d = self.d
        m = self.meta[name]
        t = self.tex(name,tint)
        p = m['pad']*d//2
        if w is None:
            ax,ay = m['anchor']
            self.image.alpha_composite(t,(x*d-ax*d//2,y*d-ay*d//2))
            return
        if m['kind']=='sprite':
            sx,sy = w*d/(t.width-2*p), h*d/(t.height-2*p)
            dest = (round(x*d-p*sx),round(y*d-p*sy))
            self.image.alpha_composite(t.resize((round(t.width*sx),round(t.height*sy)),Image.LANCZOS),dest)
            return
        left,top,right,bottom = [i*d//2 for i in m['m']]
        width,height = w*d+2*p,h*d+2*p
        assert width >= left+right and height >= top+bottom, name
        def axis(low,high,n,total):
            return [(0,low,0,low),(low,n-high,low,total-high),(n-high,n,total-high,total)]
        for i,(u,v,l,r) in enumerate(axis(left,right,t.width,width)):
            for j,(a,b,lo,hi) in enumerate(axis(top,bottom,t.height,height)):
                if r==l or hi==lo:
                    continue
                if i==j==1 and not (m.get('center') or m['kind']=='h3'):
                    continue
                part = t.crop((u,a,v,b))
                if m['kind']=='h3':
                    part = part.resize((part.width,hi-lo),Image.LANCZOS)
                self.image.alpha_composite(repeat(part,r-l,hi-lo),(x*d-p+l,y*d-p+lo))

    def box(self, name, field, x, y, w, h, inset):
        d = self.d
        fill = repeat(self.tex('field_'+field),(w-2*inset)*d,(h-2*inset)*d,False)
        self.image.alpha_composite(fill,((x+inset)*d,(y+inset)*d))
        self.put(name,x,y,w,h)

    def draw(self, label):
        put, text = self.put, self.text
        text(28,22,label,label,17,DIM)
        self.box('window','slate',28,78,904,475,5)
        put('crest',480,78)
        text(63,131,'行囊','Inventory',30,GOLD)
        text(624,132,'試煉者   等級 10','Seeker   Level 10',19,DIM)
        put('close',856,114,36,36)
        put('rule',61,158,838,4)
        for i,(key,zh,en) in enumerate([('tab_on','總覽','Overview'),('tab','攻勢','Attack'),('tab_hover','守禦','Defence')]):
            put(key,63+113*i,180,108,44)
            text(117+113*i,202,zh,en,18,TEXT,True)
        self.box('well','well',63,230,337,282,2)
        text(79,255,'屬性','Attributes',21,GOLD)
        put('header_line',77,270,308,8)
        for i,(zh,en,n) in enumerate([('力量','Strength','37'),('智力（主屬性）','Intelligence','52'),
                                      ('敏捷','Dexterity','17'),('意志','Resolve','17'),('護甲','Armour','358')]):
            text(80,301+i*44,zh,en)
            text(319,301+i*44,n,n,19,GOLD if i==1 else TEXT)
        put('scroll_track',381,283,12,201)
        put('scroll_grab',381,305,12,79)
        self.box('panel','soot',419,180,477,244,3)
        for i in range(21):
            x,y = 435+i%7*64,201+i//7*68
            put('slot',x,y,58,58)
            if i<4:
                put('slot_rarity_hi' if i==3 else 'slot_rarity',x,y,58,58,
                    ['#d4c8b7','#789fff','#ffda58','#ff8224'][i])
            if i in (4,5):
                put('slot_hover' if i==4 else 'slot_selected',x,y,58,58)
        for i,(key,zh,en) in enumerate([('btn','整理','Sort'),('btn_hover','篩選','Filter'),
                                        ('btn_pressed','回收','Salvage'),('btn_disabled','丟棄','Drop')]):
            put(key,424+i*118,452,110,46)
            text(479+i*118,475,zh,en,18,DIM if i==3 else TEXT,True)
        self.box('tooltip','soot',29,603,352,210,3)
        put('tooltip_band',40,612,330,8,'#ff8a32')
        text(50,653,'灰燼之環','Ashen Circle',25,GOLD)
        text(50,694,'傳奇戒指','Legendary Ring',18,DIM)
        put('rule',49,720,309,4)
        put('rule_gem',204,722)
        text(50,756,'智力 +52','Intelligence +52')
        text(50,788,'火焰抗性 +15%','Fire resistance +15%')
        for i,(key,zh,en) in enumerate([('nameplate','燼淵','Ashen Abyss'),('menu_plate','繼續遊戲','Continue'),
                                        ('menu_plate_hover','設定','Settings')]):
            put(key,400,601+i*75,278,56)
            text(539,629+i*75,zh,en,22,GOLD if i==0 else TEXT,True)
        put('minimap_ring',707,598,210,210)
        put('hud_plate',216,891,527,100)
        for i in range(6):
            put('skill_slot_pressed' if i==2 else 'skill_slot',247+81*i,907,68,68)
        put('xp_frame',223,1011,514,14)
        for x in (33,754):
            put('globe_rim',x,862,172,172)
        return self.image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before',type=Path,default=Path(r'Y:\game\assets\ui'))
    parser.add_argument('--after',type=Path,default=Path(r'Y:\assets_src\ui_gen\explore\R'))
    parser.add_argument('--out',type=Path,default=Path(r'Y:\assets_src\ui_gen\compare'))
    args = parser.parse_args()
    a,b = manifest(args.before),manifest(args.after)
    verify(args.before,args.after,a,b)
    args.out.mkdir(parents=True,exist_ok=True)
    for d in (1,2):
        im = Image.new('RGB',(1920*d,1080*d))
        for i,(root,man,side) in enumerate([(args.before,a,'Before'),(args.after,b,'After')]):
            board = Board(root,man,d)
            im.paste(board.draw(f"{side}   /   {man['style']}   /   x{d}"),(960*i*d,0))
        im.save(args.out/f'before_after_x{d}.png')
        if d==1:
            im.resize((1600,900),Image.LANCZOS).save(args.out/'before_after_1600.png')
    print("UIART sheets ->",args.out)


if __name__ == '__main__':
    main()
