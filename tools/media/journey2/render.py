#!/usr/bin/env python3
"""Render a journey ad from a declarative EDL: python3 render.py edl.json out.mp4 [draft|final]
1) cut each EDL segment (clip,in,out,speed) from raw footage into frames/<fmt>/<id>/ (sources are only read)
2) composite device frame, whips, captions, price card, hook and end card per frame (compose.html via render.js)
3) encode H.264 yuv420p faststart, silent."""
import json,os,sys,subprocess,shutil,math
here=os.path.dirname(os.path.abspath(__file__));os.chdir(here)
edl_p,out,mode=sys.argv[1],sys.argv[2],(sys.argv[3] if len(sys.argv)>3 else 'draft')
E=json.load(open(edl_p));fmt=E['fmt'];sw,sh=E['device']['sw'],E['device']['sh']
def run(c):subprocess.run(c,check=True)
for s in E['segments']:
  d=f"frames/{fmt}/{s['id']}";shutil.rmtree(d,ignore_errors=True);os.makedirs(d)
  run(['ffmpeg','-loglevel','error','-ss',str(s['in']),'-to',str(s['out']),'-i',s['clip'],'-vf',f"setpts=(PTS-STARTPTS)/{s['speed']},fps={E['fps']},scale={sw}:{sh}:flags=lanczos",'-q:v','2',f"{d}/%05d.jpg"])
  s['frames']=len(os.listdir(d))
json.dump(E,open(f'.edl_{fmt}.json','w'))
fr=f"render_{fmt}_{mode}";shutil.rmtree(fr,ignore_errors=True)
run(['node','render.js',f'.edl_{fmt}.json',fr,'0.5' if mode=='draft' else '1'])
crf='32' if mode=='draft' else '18'
run(['ffmpeg','-loglevel','error','-y','-framerate',str(E['fps']),'-i',f'{fr}/%05d.jpg','-c:v','libx264','-preset','medium' if mode=='draft' else 'slow','-crf',crf,'-pix_fmt','yuv420p','-movflags','+faststart','-an',out])
print('wrote',out)
