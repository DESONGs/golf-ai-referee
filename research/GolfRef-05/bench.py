from time import perf_counter as tick
began=tick()
import cv2 as cv,torch,json,numpy as np
from case import *
verify()
from spatial import track
from ultralytics import YOLO,FastSAM
torch.set_num_threads(4);torch.set_num_interop_threads(1)
pre=tick()
ball=YOLO(work/'golfballyolov8n.pt')
seg=FastSAM(work/'FastSAM-s.pt')
loaded=tick()
print('boot',pre-began,loaded-pre)
def bench(fps):
 indices={int(k*29/fps+.5) for k in range(350) if int(k*29/fps+.5)<350}
 begin=tick()
 # Inspect the original file, keep only first, last, highest-scoring still and a narrow grayscale window.
 cap=cv.VideoCapture(str(vid));hits=[];best=-1;top=None
 det=0
 for i in range(350):
  ok,im=cap.read();assert ok
  if i==0:first=im
  if i in indices:
   t=tick()
   r=ball.predict(im,imgsz=640,verbose=False,conf=.25,iou=.5,max_det=40,device='cpu')[0]
   for x,y,x2,y2,sc,cl in r.boxes.data.tolist():
    hits.append((i,x,y,x2,y2,sc))
    if sc>best:best=sc;top=im;pt=[(x+x2)/2,(y+y2)/2];k0=i
   det+=tick()-t
 cap.release();st1=tick()
 if top is None:return {'error':'no detections','s':st1-begin}
 l=max(0,k0-30);c=min(350,k0+31)
 ss=decode(range(l,c))
 gray=[cv.cvtColor(ss[i],cv.COLOR_BGR2GRAY) for i in range(l,c)]
 tt=track(gray,k0-l,pt);del gray,ss
 st2=tick()
 items=[first,top,im]
 masks=[]
 for f in items:
  r=seg.predict(f,imgsz=640,device='cpu',conf=.25,iou=.9,retina_masks=True,verbose=False)[0]
  masks.append(len(r.boxes))
 st3=tick()
 x0=max(0,min(720-256,round(pt[0]-128)));y0=max(0,min(1280-256,round(pt[1]-128)))
 items.append(top[y0:y0+256,x0:x0+256])
 sizes=[cv.imencode('.jpg',f,[cv.IMWRITE_JPEG_QUALITY,82])[1].nbytes for f in items]
 note=json.dumps(dict(hits=hits,mask_count=masks,tracked={i+l:v for i,v in tt.items()},keyframe=k0,frame_count=350,rate=29)).encode()
 end=tick()
 return dict(fps=fps,n=len(indices),hits=[(i,round(s,3)) for i,*_,s in hits],key=k0,tracks=[min(tt)+l,max(tt)+l],masks=masks,parts=sizes+[len(note)],bytes=sum(sizes)+len(note),read=round(st1-begin-det,4),ball=round(det,4),track=round(st2-st1,4),seg=round(st3-st2,4),jpeg=round(end-st3,4),wall=round(end-begin,4),since_launch=round(end-began,4))
rows=[]
for fps in [10,10,10,10,6,2]:
 s=bench(fps);print(s);rows.append(s)
 json.dump({'import':pre-began,'load':loaded-pre,'runs':rows},open(work/'bench.json','w'))
