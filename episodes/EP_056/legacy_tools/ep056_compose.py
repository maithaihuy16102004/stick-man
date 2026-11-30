"""EP_056 review animatic: authored 2D motion over a rendered Blender cutaway."""
from __future__ import annotations
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[2] / 'episodes' / 'EP_056'
OUT = ROOT / 'renders' / 'frames'
OUT.mkdir(parents=True, exist_ok=True)
W,H,FPS = 1080,1920,30
planet = Image.open(ROOT/'renders'/'planet_cutaway.png').convert('RGBA')
poses = [Image.open(ROOT/'sprites'/f'pose_01_0{i}.png').convert('RGBA') for i in range(1,5)]
font_path = Path('C:/Windows/Fonts/arial.ttf')
font = ImageFont.truetype(str(font_path), 57)
small = ImageFont.truetype(str(font_path), 37)

def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def draw_text(draw, text, y, size='large'):
    face=font if size=='large' else small
    box=draw.textbbox((0,0),text,font=face,stroke_width=3)
    x=(W-(box[2]-box[0]))//2
    draw.rounded_rectangle((x-25,y-15,x+box[2]-box[0]+25,y+box[3]-box[1]+28),radius=18,fill=(9,20,33,225))
    draw.text((x,y),text,font=face,fill=(255,239,192),stroke_width=3,stroke_fill=(8,15,23))

for frame in range(300):
    t=frame/FPS
    bg=Image.new('RGBA',(W,H),(8,18,31,255))
    draw=ImageDraw.Draw(bg,'RGBA')
    for k in range(25):
        sx=(k*307+83)%W; sy=(k*419+117)%H
        r=1+((k*3)%3)
        draw.ellipse((sx-r,sy-r,sx+r,sy+r),fill=(155,204,235,55))
    if t<2:
        zoom=.78+.12*smooth(t/2)
        yy=1110+80*smooth(t/2)
        pose=poses[0]; px=250+18*smooth(t/2); py=650+45*smooth(t/2)
    elif t<6:
        u=(t-2)/4
        zoom=.94+.27*smooth(u)
        yy=1050+115*smooth(u)
        pose=poses[1] if u<.23 else poses[2]
        # Harmonic tunnel crossing: speed largest at the center.
        px=535+22*math.sin(t*5)
        py=370+1160*(1-math.cos(math.pi*u))/2
    else:
        u=(t-6)/4
        zoom=1.2-.25*smooth(u)
        yy=1000-95*smooth(u)
        pose=poses[3] if u<.72 else poses[2]
        px=535+30*math.sin(u*math.pi)
        # Reach the far mouth, visibly stall, then reverse into the tunnel.
        py=1500+210*smooth(u/.55) if u<.55 else 1710-310*smooth((u-.55)/.45)
    pw,ph=round(planet.width*zoom),round(planet.height*zoom)
    globe=planet.resize((pw,ph),Image.Resampling.BICUBIC)
    bg.alpha_composite(globe,((W-pw)//2,round(yy-ph/2)))
    draw=ImageDraw.Draw(bg,'RGBA')
    if 2.8<t<5.85:
        # An explanatory line grows as the fall reaches the centre.
        strength=smooth((t-2.8)/.65)
        draw.line((835,915,835,915+290*strength),fill=(255,222,119,235),width=9)
        draw.polygon([(818,1183*strength+915*(1-strength)),(852,1183*strength+915*(1-strength)),(835,1210*strength+915*(1-strength))],fill=(255,222,119,235))
    sprite_w=235 if t<2 else 245
    sprite_h=round(pose.height*sprite_w/pose.width)
    sprite=pose.resize((sprite_w,sprite_h),Image.Resampling.LANCZOS)
    # Keep the silhouette visible against bright mantle.
    shadow=Image.new('RGBA',sprite.size,(0,0,0,0));shadow.putalpha(sprite.getchannel('A').filter(ImageFilter.GaussianBlur(8)))
    bg.alpha_composite(shadow,(round(px-sprite_w/2)+5,round(py-sprite_h/2)+7))
    bg.alpha_composite(sprite,(round(px-sprite_w/2),round(py-sprite_h/2)))
    draw=ImageDraw.Draw(bg,'RGBA')
    if 3.75<=t<5.72:
        draw_text(draw,'TỐC ĐỘ LỚN NHẤT Ở TÂM',185,'small')
    if 8.05<=t<10:
        draw_text(draw,'VẬT LÝ THẬT',169,'large')
        draw_text(draw,'ĐƯỜNG HẦM LÀ GIẢ ĐỊNH',253,'small')
    bg.convert('RGB').save(OUT/f'frame_{frame:04d}.png',quality=92)
print(f'Wrote {frame+1} frames to {OUT}')
