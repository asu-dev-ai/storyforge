import json, os, sys, argparse, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))
from puppet_engine import (
    load_theme, Puppet, render_puppet, render_shot, concat_shots,
    rms_mouth_track, snap_overshoot, cosine_ease, render_chapter_card, RES_W, RES_H
)
from scene_lib import (
    draw_office_wide, draw_street_night, draw_top_down_table,
    draw_hotel_suite_interior, draw_hotel_closeup_backdrop,
    draw_map_dotted_route, draw_polaroid_overlay,
)

BASE = os.path.dirname(__file__)
load_theme(os.path.join(BASE, 'style_profile.json'))
shots = json.load(open(os.path.join(BASE,'shots.json'),encoding='utf-8'))['shots']
timeline = json.load(open(os.path.join(BASE,'timeline.json'),encoding='utf-8'))['lines']
tl_by = {l['id']:l for l in timeline}

SAILOR = Puppet(name='Sailor', skin='#C9A07A', skin_shade='#A87E5A', outfit='#5A4A3A', outfit_shade='#3E3228', shirt='#E8DFC8', tie='#7A3A2A', hair='messy', hair_color='#2A2118', moustache=False)
CAST = {'SAILOR': SAILOR}

def camera_motion(canvas, shot, t):
    dur=max(0.001, shot['t1']-shot['t0'])
    p=(t-shot['t0'])/dur
    p=max(0.0,min(1.0,p))
    cam=shot.get('camera','push_in')
    dx=dy=rot=0.0
    if cam=='pan_right': dx = -40*p
    elif cam=='pan_left': dx = 40*p
    elif cam=='rotate_cw': rot = 1.5*p
    elif cam=='rotate_ccw': rot = -1.5*p
    elif cam=='orbit': dx = -20*p; rot = 1.0*p
    elif cam=='zoom_punch': dy = -10*math.sin(p*math.pi)
    # subtle handheld drift
    dx += 2.0*math.sin(t*0.7); dy += 1.5*math.cos(t*0.6)
    canvas.save()
    canvas.translate(960+dx, 540+dy)
    canvas.rotate(rot)
    canvas.translate(-960, -540)

def make_draw(shot):
    scene = shot['scene']
    lid = shot.get('line_id')
    line = tl_by.get(lid)
    mouth_track = None
    if line and line.get('wav_path') and os.path.exists(line['wav_path']):
        try: mouth_track = rms_mouth_track(line['wav_path'])
        except Exception: mouth_track = None
    def draw(canvas, t):
        camera_motion(canvas, shot, t)
        if scene == 'office_wide':
            draw_office_wide(canvas, t, puppet_feet=(960,980))
        elif scene == 'street_night':
            draw_street_night(canvas, t, puppet_feet=(960,960))
        elif scene == 'top_down_table':
            draw_top_down_table(canvas, t)
        elif scene == 'hotel_suite_interior':
            draw_hotel_suite_interior(canvas, t)
        elif scene == 'hotel_suite_closeup':
            draw_hotel_closeup_backdrop(canvas, t)
        elif scene == 'map_dotted_route':
            map_img = os.path.join(BASE, 'assets', 'map.png')
            waypoints = shot.get('waypoints') or [(420,520),(560,620),(760,700),(980,760),(1180,760),(1360,640),(1500,560)]
            labels = shot.get('city_labels') or [((420,520),'SEVILLE'),((760,700),'ATLANTIC'),((1180,760),'GOOD HOPE'),((1500,560),'SPICE ISLANDS')]
            draw_map_dotted_route(canvas, t, waypoints=waypoints, start_t=shot['t0']+0.15,
                                  duration=max(1.0, shot['t1']-shot['t0']-0.25), city_labels=labels,
                                  map_image_path=map_img if os.path.exists(map_img) else None)
        elif scene == 'black_chapter_card':
            txt = line.get('text','') if line else ''
            render_chapter_card(canvas, txt, 1.0, size=120)
        elif scene == 'polaroid_ending':
            draw_office_wide(canvas, t, puppet_feet=(960,980))
            # simple polaroid-style ending overlay
            import skia, random
            canvas.save()
            cx,cy=960,520
            canvas.translate(cx,cy)
            canvas.rotate(-4)
            w,h=760,520
            card=skia.Rect(-w/2,-h/2,w/2,h/2+80)
            p=skia.Paint(AntiAlias=True, Color=skia.Color(244,239,224))
            canvas.drawRRect(skia.RRect.MakeRectXY(card,14,14), p)
            border=skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5, Color=skia.Color(40,30,25))
            canvas.drawRRect(skia.RRect.MakeRectXY(card,14,14), border)
            inner=skia.Rect(-w/2+24,-h/2+24,w/2-24,h/2-40)
            ip=skia.Paint(AntiAlias=True, Color=skia.Color(30,26,34))
            canvas.drawRect(inner, ip)
            txt=line.get('text','') if line else ''
            tf=skia.Font(skia.Typeface('Arial'), 34)
            tp=skia.Paint(AntiAlias=True, Color=skia.Color(40,30,25))
            tw=tf.measureText(txt)
            canvas.drawString(txt, -tw/2, h/2+48, tf, tp)
            canvas.restore()
        else:
            draw_office_wide(canvas, t, puppet_feet=(960,980))

        who = shot.get('character')
        if who and who in CAST:
            mouth='smile'
            if mouth_track:
                fi=int((t-shot['t0'])*30)
                if 0<=fi<len(mouth_track): mouth=mouth_track[fi]
            render_puppet(canvas, CAST[who], 960, 980, scale=1.0, mouth=mouth, eyes='dot', arm_left='down', arm_right='down')

        # Narration/subtitle overlay for non-card shots
        if scene != 'black_chapter_card':
            txt = (line.get('text','') if line else '').strip()
            if txt:
                import skia
                pad_x, pad_y = 36, 22
                try:
                    tf = skia.Typeface('Arial', skia.FontStyle.Bold())
                except Exception:
                    tf = skia.Typeface('Arial')
                font = skia.Font(tf, 44)
                words=txt.split(); lines=[]; cur=""
                max_w=1500
                for w in words:
                    test=(cur+" "+w).strip()
                    if font.measureText(test)<=max_w or not cur:
                        cur=test
                    else:
                        lines.append(cur); cur=w
                if cur: lines.append(cur)
                line_h=58
                box_h = pad_y*2 + line_h*len(lines)
                y0 = 1080 - 90 - box_h
                rect=skia.Rect.MakeXYWH(120, y0, 1680, box_h)
                bg=skia.Paint(AntiAlias=True, Color=skia.Color(0,0,0,100))
                canvas.drawRRect(skia.RRect.MakeRectXY(rect,18,18), bg)
                tp=skia.Paint(AntiAlias=True, Color=skia.Color(255,246,220))
                for i,ln in enumerate(lines):
                    tw=font.measureText(ln)
                    canvas.drawString(ln, 960-tw/2, y0+pad_y+44+i*line_h, font, tp)
        canvas.restore()
    return draw

def camera_zoom(cam):
    return {
        'push_in': (1.0, 1.08),
        'pull_back': (1.1, 1.0),
        'pan_right': (1.02, 1.06),
        'pan_left': (1.02, 1.06),
        'rotate_cw': (1.01, 1.05),
        'rotate_ccw': (1.01, 1.05),
        'orbit': (1.0, 1.07),
        'zoom_punch': (1.0, 1.12),
    }.get(cam, (1.0, 1.07))

def render_one(i, out_dir):
    s = shots[i]
    out = os.path.join(out_dir, f"shot_{s['id']:02d}.mp4")
    is_card = s['scene'] == 'black_chapter_card'
    cam = s.get('camera', 'push_in')
    zoom = (1.0, 1.0) if is_card else camera_zoom(cam)
    focus = tuple(s.get('focus', (960,540)))
    render_shot(f"shot_{s['id']:02d}", s['t0'], s['t1'], make_draw(s), out,
                zoom=zoom, focus=focus, is_card=is_card)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode', choices=['stills','shot','all','concat'])
    ap.add_argument('args', nargs='*')
    a=ap.parse_args()
    out_dir=os.path.join(BASE,'out')
    os.makedirs(out_dir, exist_ok=True)
    if a.mode=='stills':
        ts=[float(x) for x in a.args[0].split(',')]
        # render single-frame shots by rendering tiny 1-frame clips? easier: just render frames via render_shot of 1/30s
        import skia, subprocess, numpy as np
        for t in ts:
            # find shot
            s=next((x for x in shots if x['t0']<=t<x['t1']), shots[0])
            surface=skia.Surface(RES_W,RES_H)
            canvas=surface.getCanvas()
            canvas.clear(skia.Color4f(0,0,0,1))
            make_draw(s)(canvas,t)
            from puppet_engine import finish_frame, draw_vignette
            if s['scene']!='black_chapter_card':
                finish_frame(surface); draw_vignette(canvas)
            img=surface.makeImageSnapshot()
            path=os.path.join(out_dir,f'still_{t:.2f}.png'.replace('.', '_')+'.png')
            # fix name
            path=os.path.join(out_dir,f'still_{str(t).replace(".","p")}.png')
            img.save(path, skia.kPNG)
            print(path)
    elif a.mode=='shot':
        i=int(a.args[0]); render_one(i,out_dir)
    elif a.mode=='all':
        paths=[]
        for i in range(len(shots)):
            paths.append(render_one(i,out_dir))
        concat_shots(paths, os.path.join(out_dir,'video.mp4'))
    elif a.mode=='concat':
        paths=[os.path.join(out_dir,f"shot_{s['id']:02d}.mp4") for s in shots]
        concat_shots([p for p in paths if os.path.exists(p)], os.path.join(out_dir,'video.mp4'))
