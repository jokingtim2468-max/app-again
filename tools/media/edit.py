import subprocess,glob,sys
F='/usr/share/fonts/opentype/inter/Inter-Bold.otf';FS='/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
src={k:glob.glob(f'clips/{k}/*.webm')[0] for k in ['a_phone','b_demo','c_site','d_chat','e_pay']}
# key, start, end, speed, zoom(from,to), captions [(t0,t1,text)] in output seconds
S=[('a_phone',0.8,10.3,1.3,(1.0,1.12),[(0.3,7.5,'We build your website first')]),
   ('b_demo',1.0,16.0,2.0,(1.05,1.25),[(0.3,3.6,'Designed around your business'),(3.8,7.5,'not a template')]),
   ('c_site',1.0,24.6,2.3,(1.1,1.2),[(0.3,4.5,'See your finished site before you pay'),(4.7,10.3,'No call, no deposit')]),
   ('d_chat',0.6,9.2,1.3,(1.12,1.0),[(0.3,6.6,'Chat panel shown as a concept')]),
   ('e_pay',1.0,10.5,1.5,(1.0,1.2),[(0.3,6.3,'Card details go only to Stripe')])]
def dt(text,a,b,size,y):
  return (f"drawtext=fontfile={F}:text='{text}':fontsize={size}:fontcolor=white:x={size}:y={y}:box=1:boxcolor=0x111316@0.72:boxborderw={size//2}:"
          f"alpha='if(lt(t,{a}),0,if(lt(t,{a}+0.25),(t-{a})/0.25,if(lt(t,{b}-0.25),1,if(lt(t,{b}),({b}-t)/0.25,0))))'")
def run(c): subprocess.run(c,check=True)
for fmt,W,H in [('16x9',1920,1080),('9x16',1080,1920)]:
  parts=[]
  for i,(k,a,b,sp,(z0,z1),caps) in enumerate(S):
    T=(b-a)/sp; z=f"({z0}+({z1}-{z0})*t/{T:.3f})"
    if k=='a_phone':
      if fmt=='16x9': base=f"scale=-2:1080,pad=1920:1080:(ow-iw)/2:0:0x111316"
      else: base=f"scale=1080:-2,crop=1080:1920:0:0"
    else:
      cx={'d_chat':'iw-ow-40','e_pay':'150','b_demo':'(iw-ow)/2-200','c_site':'(iw-ow)/2-300'}[k]
      base="null" if fmt=='16x9' else f"crop=ih*9/16:ih:{cx}:0,scale=1080:1920"
    zoom=f"scale=w='trunc({W}*{z}/2)*2':h='trunc({H}*{z}/2)*2':eval=frame:flags=bicubic,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2"
    size=64 if fmt=='16x9' else 46; y=H-size*3 if fmt=='16x9' else H-420
    txt=",".join(dt(c,p,q,size,y) for p,q,c in caps)
    vf=f"trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},{base},{zoom},fps=30,{txt},format=yuv420p"
    o=f'seg_{fmt}_{i}.mp4';run(['ffmpeg','-loglevel','error','-y','-i',src[k],'-vf',vf,'-an','-c:v','libx264','-crf','18','-preset','fast',o]);parts.append((o,T))
  # end card
  lw=180 if fmt=='16x9' else 220
  ec=f'end_{fmt}.mp4'
  run(['ffmpeg','-loglevel','error','-y','-f','lavfi','-i',f'color=0x111316:s={W}x{H}:d=2.3:r=30','-i','/home/user/app-again/showcase/img/brand/logo-icon-128.png','-filter_complex',
   f"[1]scale={lw}:-1[l];[0][l]overlay=(W-w)/2:H/2-{lw+60},drawtext=fontfile={F}:text='Gulfside Studio':fontsize={int(lw*0.55)}:fontcolor=white:x=(w-tw)/2:y=h/2+10,"
   f"drawtext=fontfile={FS}:text='gulfside.jokingtim2468.workers.dev':fontsize={int(lw*0.22)}:fontcolor=0x4fd1ff:x=(w-tw)/2:y=h/2+{int(lw*0.95)},format=yuv420p",'-c:v','libx264','-crf','18',ec])
  parts.append((ec,2.3))
  ins=sum([['-i',p] for p,_ in parts],[]);fc='';last='[0]';off=0
  for j in range(1,len(parts)):
    off+=parts[j-1][1]-0.3; fc+=f"{last}[{j}]xfade=transition=fade:duration=0.3:offset={off:.3f}[v{j}];"; last=f'[v{j}]'
  out=f'/home/user/app-again/docs/media/customer-journey-{fmt}.mp4'
  run(['ffmpeg','-loglevel','error','-y',*ins,'-filter_complex',fc.rstrip(';'),'-map',last,'-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',out])
