# Writes edl-9x16.json and edl-16x9.json (the declarative cuts). Timings come from raw/<fmt>/<clip>/marks.json.
import json
URL='gulfside.jokingtim2468.workers.dev'
CAP={'inbox':'One email with *your demo*','demo':'Designed around *your business*','home':'See it *before you pay*',
     'work':'*24 sample sites* to explore','chat':'Edits included *on every plan*','pay':'Pay only *if you go live*'}
URLS={'inbox':'mail.example/inbox','demo':URL+'/demo/golden-pups/','home':URL+'/','work':URL+'/work.html','chat':URL+'/demo/golden-pups/','pay':URL+'/pay.html'}
def build(fmt):
  P=fmt=='9x16';W,H=(1080,1920) if P else (1920,1080);ext='mp4'
  # clip times are in the 30 fps playback of slow-motion captures (raw/<fmt>/<clip>/clip.mp4); pay starts after the tap onto Plus
  cuts={'9x16':[('inbox','inbox',0.3,4.0,1.7),('demo','demo',3.0,8.0,2.0),('home','home',3.6,6.9,1.7),('work','home',6.8,11.2,1.9),('chat','chat',1.95,5.7,1.5),('pay','pay',3.0,6.6,1.3)],
        '16x9':[('inbox','inbox',0.3,4.9,1.8),('demo','demo',1.8,6.0,1.7),('home','home',1.5,4.0,1.2),('work','home',3.97,7.13,1.3),('chat','chat',1.7,5.3,1.4),('pay','pay',2.2,6.3,1.5)]}[fmt]
  # push-in per shot: [zoom_from, zoom_to, focus_x, focus_y] (fractions of the screen). 16:9 pushes hard so body copy reads.
  ZM={'9x16':{'inbox':[1,1.08,.5,.3],'demo':[1,1.06,.5,.4],'home':[1,1.06,.5,.4],'work':[1,1.06,.5,.4],'chat':[1,1.08,.5,.85],'pay':[1,1.1,.5,.45]},
      '16x9':{'inbox':[1.12,1.3,.5,.3],'demo':[1.1,1.25,.35,.4],'home':[1.06,1.18,.5,.25],'work':[1.1,1.25,.5,.4],'chat':[1.15,1.3,.85,.85],'pay':[1.12,1.28,.5,.45]}}[fmt]
  segs=[];t=1.4
  for sid,clip,a,b,sp in cuts:
    segs.append(dict(id=sid,clip=f'raw/{fmt}/{clip}/clip.{ext}',zoom=ZM[sid],**{'in':a,'out':b},speed=sp,start=round(t,3),url=URLS[sid]));t+=(b-a)/sp
  payEnd=t;endT=round(payEnd+0.35,3);dur=round(endT+3.6,3)  # end card wipes straight out of the price card; URL done 3 s before the end
  pay=segs[-1];tap=json.load(open(f'raw/{fmt}/pay/marks.json'));tp=dict(tap)['tapplus'];ptap=round(max(pay['start']+0.15,pay['start']+(tp-pay['in'])/pay['speed']+0.15),3)
  ov=[dict(type='hook',t0=-0.4,t1=1.55,stagger=0.12,lines=['Your','website.','*Built','before you pay.'] if P else ['Your website.','*Built before you pay.'],size=[140,140,112,78] if P else [140,96],top=[540,690,880,1020] if P else [330,500])]
  for s in segs:
    d=(s['out']-s['in'])/s['speed'];ov.append(dict(type='caption',t0=round(s['start']+0.15,3),t1=round(s['start']+d-0.05,3),text=CAP[s['id']],size=52 if P else 50,y=(1488 if s['id']=='chat' else 1520) if P else (110 if s['id']=='home' else 940)))
  c=[s for s in segs if s['id']=='chat'][0];cEnd=c['start']+(c['out']-c['in'])/c['speed']
  # 9:16: phone shrinks/lifts during chat so the concept pill sits BELOW it, inside the 250px safe area (y<=1670)
  ov.append(dict(type='tag',t0=c['start']+.4,t1=cEnd-.1,text='Chat panel: concept',x=W/2,y=1600 if P else 34,center=True))
  ov.append(dict(type='price',t0=ptap,t1=endT+0.05,badge='Founding price',plan='Plus',setup='$325',note='setup, normally',was='$650',monthly='$55 a month',x=0 if P else 520,y=330 if P else 40,x2=0,tm=round(payEnd-0.5,3)))
  ov.append(dict(type='end',t0=endT,logo='img/vanside-icon-600.png',name='Vanside Sites',url=URL,sub='See your site<br>before you pay' if P else 'See your site before you pay',cx=W/2,cy=H/2+(330 if P else 40)))
  s0=0.88 if P else 0.9;sc,yc=(0.70,-71) if P else (0.82,40)
  K=[dict(t=0.9,x=0,y=H*0.9,s=s0*.8,rx=40,ry=-18,rz=-4),dict(t=1.6,x=0,y=0,s=s0,rx=4,ry=-7,rz=0)]
  for i,s in enumerate(segs[1:]):
    K.append(dict(t=s['start'],x=0,y=0,s=s0,rx=3 if i%2 else 5,ry=6 if i%2 else -6,rz=0))
    if s['id']=='chat':K+=[dict(t=s['start']+.4,x=0,y=yc,s=sc,rx=2,ry=4,rz=0),dict(t=cEnd-.15,x=0,y=yc,s=sc,rx=2,ry=4,rz=0)]
    if s['id']=='pay':K[-1]['t']=s['start']+.25
  K+= [dict(t=payEnd-0.2,x=0,y=0,s=s0,rx=4,ry=5,rz=0),dict(t=payEnd+0.6,x=0,y=H*0.95,s=s0*.8,rx=-35,ry=18,rz=5)]
  if not P:K[0]['y']=0;K[0]['x']=-W*1.1;K[-1].update(y=0,x=-W*1.1)
  return dict(fmt=fmt,W=W,H=H,fps=30,duration=dur,whip=0.26,device=dict(type='phone' if P else 'browser',sw=786 if P else 1920,sh=1704 if P else 1080),segments=segs,transform=K,overlays=ov)
for f in ['9x16','16x9']:
  E=build(f);json.dump(E,open(f'edl-{f}.json','w'),indent=1);print(f,E['duration'])
