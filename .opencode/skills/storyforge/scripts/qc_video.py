#!/usr/bin/env python3
import argparse, json, subprocess, sys, os

def run(cmd):
    r=subprocess.run(cmd,capture_output=True,text=True)
    return r.returncode, r.stdout+r.stderr

def ffprobe(path):
    code,out=run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",path])
    if code!=0:
        return None, out
    return json.loads(out), out

def loudness(path):
    # basic loudnorm measurement
    cmd=["ffmpeg","-hide_banner","-i",path,"-af","loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json","-f","null","-"]
    code,out=run(cmd)
    return code==0, out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--json", dest="json_out", default=None)
    args=ap.parse_args()
    report={"video":args.video,"ok":True,"checks":[]}
    if not os.path.exists(args.video):
        report["ok"]=False; report["checks"].append({"name":"exists","ok":False,"detail":"missing"})
    else:
        meta,err=ffprobe(args.video)
        if not meta:
            report["ok"]=False; report["checks"].append({"name":"ffprobe","ok":False,"detail":err[-500:]})
        else:
            streams=meta.get("streams",[])
            has_video=any(s.get("codec_type")=="video" for s in streams)
            has_audio=any(s.get("codec_type")=="audio" for s in streams)
            dur=float(meta.get("format",{}).get("duration",0) or 0)
            report["checks"].append({"name":"video_stream","ok":has_video})
            report["checks"].append({"name":"audio_stream","ok":has_audio})
            report["checks"].append({"name":"duration","ok":dur>1.0,"detail":dur})
            if not (has_video and has_audio and dur>1.0): report["ok"]=False
        ok,out=loudness(args.video)
        report["checks"].append({"name":"loudnorm_measure","ok":ok,"detail":"see stderr in logs" if not ok else "ok"})
        if not ok: report["ok"]=False
    if args.json_out:
        json.dump(report,open(args.json_out,'w',encoding='utf-8'),indent=2)
    print(json.dumps(report,indent=2))
    sys.exit(0 if report["ok"] else 1)

if __name__=='__main__':
    main()
