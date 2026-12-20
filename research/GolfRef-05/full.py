from experiments import *
import math
def scan():
 cap=cv.VideoCapture(str(vid));out={};st=clock()
 for i in range(350):
  ok,f=cap.read();assert ok
  t=clock();n,b=detect(f,640,0);out[i]={'boxes':b,'ms':(clock()-t)*1000}
 cap.release()
 print('all 350',clock()-st,'summed',sum(v['ms'] for v in out.values()))
 json.dump(out,open(work/'all.json','w'))
 return out
def report(out):
 print([(i,v['boxes'][0]) for i,v in out.items() if v['boxes'] and v['boxes'][0][-1]>=.1])
 for th in (.05,.1,.25,.35,.5):
  found=[i for i,v in out.items() if v['boxes'] and v['boxes'][0][-1]>=th]
  print('threshold',th,'n',len(found),found)
  for fps in (1,2,3,4,5,6,8,10,15):
   phases=[set((p+int(29*k/fps+.5))%29 for k in range(fps)) for p in range(29)]
   count=[sum(f%29 in phase for f in found) for phase in phases]
   print(fps,sum(a>0 for a in count),sum(a>1 for a in count),end='; ')
  print()
if __name__=='__main__':
 detect(fs[0],640,0)
 report(scan())
