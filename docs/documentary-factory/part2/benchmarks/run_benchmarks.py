import os, json, time, subprocess, sys, math, random, tempfile, shutil, tracemalloc
from pathlib import Path
try:
    import skia
except Exception as e:
    print('SKIA_MISSING', e); sys.exit(1)
from PIL import Image, ImageDraw
import numpy as np

BASE = Path(r"D:\New folder (2)\docs\documentary-factory\part2\benchmarks")
OUT = BASE / "outputs"
OUT.mkdir(parents=True, exist_ok=True)
W,H,FPS = 1280,720,30

def save_png(surface, path):
    img = surface.makeImageSnapshot()
    data = img.encodeToData()
    Path(path).write_bytes(bytes(data))

def frames_to_mp4(frame_dir, out_mp4, fps=FPS):
    cmd=["ffmpeg","-y","-v","error","-framerate",str(fps),"-i",str(frame_dir/"frame_%05d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-crf","20",str(out_mp4)]
    subprocess.run(cmd, check=True)

def run_benchmark(name, make_frame_fn, n_frames, extra=None):
    tracemalloc.start()
    t0=time.perf_counter()
    fdir=OUT/f"{name}_frames"
    if fdir.exists(): shutil.rmtree(fdir)
    fdir.mkdir(parents=True)
    for i in range(n_frames):
        t=i/float(FPS)
        surface=skia.Surface(W,H)
        canvas=surface.getCanvas()
        make_frame_fn(canvas,t,i)
        save_png(surface, fdir/f"frame_{i:05d}.png")
    # save representative png
    rep=fdir/f"frame_{min(n_frames-1, n_frames//2):05d}.png"
    shutil.copy(rep, OUT/f"{name}.png")
    mp4=OUT/f"{name}.mp4"
    frames_to_mp4(fdir, mp4, FPS)
    elapsed=time.perf_counter()-t0
    cur,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    # ffprobe
    probe=subprocess.run(["ffprobe","-v","error","-show_entries","stream=width,height,r_frame_rate,nb_frames,duration","-show_entries","format=duration,size","-of","json",str(mp4)],capture_output=True,text=True)
    meta=json.loads(probe.stdout) if probe.returncode==0 else {}
    result={
        "name":name,"frames":n_frames,"fps":FPS,"resolution":[W,H],
        "render_seconds":round(elapsed,3),"peak_python_memory_mb":round(peak/1024/1024,2),
        "mp4":str(mp4),"png":str(OUT/f"{name}.png"),"ffprobe":meta
    }
    if extra: result.update(extra)
    return result

# --- helpers ---
def bg(canvas, c):
    canvas.clear(skia.Color(*c))

def draw_person(canvas, cx, cy, scale, t, seed=0):
    rng=random.Random(seed)
    # simple articulated puppet: head, torso, arms, legs
    skin=skia.Color(220,185,150)
    shirt=skia.Color(70+seed*20%120,110,170)
    pants=skia.Color(50,60,90)
    stroke=skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3*scale, Color=skia.Color(30,30,30))
    fill_skin=skia.Paint(AntiAlias=True, Color=skin)
    fill_shirt=skia.Paint(AntiAlias=True, Color=shirt)
    fill_pants=skia.Paint(AntiAlias=True, Color=pants)
    # body bob
    bob=math.sin(t*2+seed)*4*scale
    hip_y=cy+20*scale+bob
    shoulder_y=cy-40*scale+bob
    head_y=cy-75*scale+bob
    # legs
    leg_swing=math.sin(t*3+seed)*18*scale
    for side,sgn in [(-1,-1),(1,1)]:
        x1=cx+8*scale*side; y1=hip_y
        x2=x1+sgn*leg_swing*0.3; y2=hip_y+45*scale
        x3=x2+sgn*leg_swing; y3=hip_y+85*scale
        canvas.drawLine(x1,y1,x2,y2,stroke)
        canvas.drawLine(x2,y2,x3,y3,stroke)
    # torso
    canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx-18*scale,shoulder_y,36*scale,65*scale),8*scale,8*scale), fill_shirt)
    canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx-18*scale,shoulder_y,36*scale,65*scale),8*scale,8*scale), stroke)
    # arms
    arm_swing=math.sin(t*3+seed+math.pi)*25*scale
    for side in [-1,1]:
        ax=cx+18*scale*side; ay=shoulder_y+8*scale
        ex=ax+side*10*scale+arm_swing*0.2; ey=ay+35*scale
        hx=ex+side*8*scale+arm_swing*0.5; hy=ey+30*scale
        p=skia.Path(); p.moveTo(ax,ay); p.lineTo(ex,ey); p.lineTo(hx,hy)
        canvas.drawPath(p, stroke)
    # head
    canvas.drawCircle(cx, head_y, 22*scale, fill_skin)
    canvas.drawCircle(cx, head_y, 22*scale, stroke)
    # eyes
    eye=skia.Paint(AntiAlias=True, Color=skia.Color(30,30,30))
    blink=1.0 if (math.sin(t*1.7+seed)>-0.97) else 0.1
    for side in [-1,1]:
        canvas.drawOval(skia.Rect.MakeXYWH(cx+side*7*scale-3*scale, head_y-4*scale,6*scale,6*scale*blink), eye)
    # mouth
    mouth=skia.Path(); mouth.moveTo(cx-7*scale, head_y+8*scale); mouth.quadTo(cx, head_y+12*scale+math.sin(t*2)*2*scale, cx+7*scale, head_y+8*scale)
    canvas.drawPath(mouth, stroke)

def benchmark_character(results):
    def make(canvas,t,i):
        bg(canvas,(245,242,235))
        # ground
        canvas.drawRect(skia.Rect.MakeXYWH(0,520,1280,200), skia.Paint(Color=skia.Color(210,220,210)))
        draw_person(canvas, 640, 420, 2.2, t, seed=1)
        # labels
        tf=skia.Font(skia.Typeface('Arial'), 28)
        p=skia.Paint(AntiAlias=True, Color=skia.Color(40,40,40))
        canvas.drawString(f'Character benchmark t={t:.2f}s', 30, 50, tf, p)
    results.append(run_benchmark('b1_character', make, 90, {"description":"One detailed character with facial expressions, head/body movement"}))

def benchmark_multi(results):
    def make(canvas,t,i):
        bg(canvas,(235,240,245))
        canvas.drawRect(skia.Rect.MakeXYWH(0,540,1280,180), skia.Paint(Color=skia.Color(190,205,190)))
        for idx,(x,seed) in enumerate([(360,1),(640,2),(920,3)]):
            draw_person(canvas, x, 430, 1.9, t, seed=seed)
        tf=skia.Font(skia.Typeface('Arial'), 28)
        canvas.drawString('Multi-character benchmark', 30, 50, tf, skia.Paint(AntiAlias=True, Color=skia.Color(40,40,40)))
    results.append(run_benchmark('b2_multi_character', make, 90, {"description":"Three independently animated characters in one environment"}))

def benchmark_environment(results):
    def make(canvas,t,i):
        # sky
        bg(canvas,(135,180,230))
        # sun
        canvas.drawCircle(1050,120,50, skia.Paint(AntiAlias=True, Color=skia.Color(255,230,120)))
        # far buildings parallax
        off = (t*20) % 200
        for j in range(10):
            bx=j*180-off; bh=180+(j%3)*60
            canvas.drawRect(skia.Rect.MakeXYWH(bx,520-bh,140,bh), skia.Paint(Color=skia.Color(120,130,150)))
        # mid ground
        canvas.drawRect(skia.Rect.MakeXYWH(0,520,1280,200), skia.Paint(Color=skia.Color(90,140,90)))
        # foreground
        for j in range(6):
            x=j*260-(t*40)%260
            canvas.drawRect(skia.Rect.MakeXYWH(x,560,120,160), skia.Paint(Color=skia.Color(60,90,60)))
        # camera pan indicator
        tf=skia.Font(skia.Typeface('Arial'), 28)
        canvas.drawString('Environment benchmark (parallax/camera)', 30, 50, tf, skia.Paint(AntiAlias=True, Color=skia.Color(20,20,30)))
    results.append(run_benchmark('b3_environment', make, 90, {"description":"Layered environment with parallax and camera movement"}))

def benchmark_infographic(results):
    def make(canvas,t,i):
        bg(canvas,(20,24,36))
        tf=skia.Font(skia.Typeface('Arial'), 34)
        canvas.drawString('Financial Infographic Benchmark', 30, 50, tf, skia.Paint(AntiAlias=True, Color=skia.Color(240,240,240)))
        # animated bars
        vals=[0.6,0.85,0.45,0.72,0.93]
        labels=['Q1','Q2','Q3','Q4','Q5']
        for idx,v in enumerate(vals):
            p=min(1.0, max(0.0,(t-idx*0.2)/1.0))
            h=360*v*p
            x=180+idx*180; y=560-h
            canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x,y,90,h),8,8), skia.Paint(AntiAlias=True, Color=skia.Color(80,180,255)))
            sf=skia.Font(skia.Typeface('Arial'),24)
            canvas.drawString(labels[idx], x+25, 590, sf, skia.Paint(AntiAlias=True, Color=skia.Color(220,220,220)))
            canvas.drawString(f'{int(v*p*100)}%', x+18, y-12, sf, skia.Paint(AntiAlias=True, Color=skia.Color(255,220,120)))
        # particle dots
        for k in range(30):
            px=(k*97 + t*120) % 1280
            py=120 + (k*53 % 420)
            a=80 + int(80*math.sin(t*2+k))
            canvas.drawCircle(px,py,3, skia.Paint(AntiAlias=True, Color=skia.Color(120,220,255,a)))
    results.append(run_benchmark('b4_infographic', make, 90, {"description":"Animated chart, numbers, text, particles, transitions"}))

def benchmark_documentary(results):
    def make(canvas,t,i):
        # backdrop
        bg(canvas,(30,30,40))
        # simulated footage layer (gradient + moving shapes)
        for y in range(0,720,8):
            c=int(40 + 40*y/720)
            canvas.drawRect(skia.Rect.MakeXYWH(0,y,1280,8), skia.Paint(Color=skia.Color(c,c,c+20)))
        canvas.drawCircle(900 + math.sin(t)*80, 220, 120, skia.Paint(AntiAlias=True, Color=skia.Color(120,90,70,120)))
        # character overlay
        draw_person(canvas, 320, 450, 1.8, t, seed=7)
        # motion graphics overlay
        canvas.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(700,420,420,180),16,16), skia.Paint(AntiAlias=True, Color=skia.Color(0,0,0,120)))
        tf=skia.Font(skia.Typeface('Arial'), 34)
        canvas.drawString('DOCUMENTARY SEQUENCE', 730, 470, tf, skia.Paint(AntiAlias=True, Color=skia.Color(255,230,180)))
        sf=skia.Font(skia.Typeface('Arial'), 24)
        canvas.drawString('Procedural character + footage-like BG + overlay', 730, 515, sf, skia.Paint(AntiAlias=True, Color=skia.Color(220,220,220)))
        # camera transition bar
        w=max(0, min(1280, int((t/3.0)*1280)))
        canvas.drawRect(skia.Rect.MakeXYWH(0,690,w,30), skia.Paint(Color=skia.Color(255,190,80,160)))
    results.append(run_benchmark('b5_documentary_sequence', make, 90, {"description":"2D illustration + character + simulated footage + motion graphics + transitions"}))

results=[]
benchmark_character(results)
benchmark_multi(results)
benchmark_environment(results)
benchmark_infographic(results)
benchmark_documentary(results)
report={"generated_at":time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),"environment":{"python":sys.version.split()[0],"platform":sys.platform},"benchmarks":results}
(BASE/"report.json").write_text(json.dumps(report,indent=2), encoding="utf-8")
print(json.dumps({"ok":True,"count":len(results),"report":str(BASE/"report.json")}))
