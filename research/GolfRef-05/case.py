import cv2 as cv,numpy as np,time,sys
from pathlib import Path
work=Path(__file__).parent.resolve()
import os,hashlib
vid=work/'case.mp4'
os.environ['YOLO_CONFIG_DIR']=str(work/'config')
os.environ['MPLCONFIGDIR']=str(work/'mpl')
os.environ['YOLO_OFFLINE']='true'
os.environ['ULTRALYTICS_SAFE_LOAD']='1'
os.environ['TORCH_FORCE_WEIGHTS_ONLY_LOAD']='1'
def verify():
 for nm,sha in {'golfballyolov8n.pt': '7eafdaf8e4258d468531505c28c0bd30414dd476c5f875878233a49f0ca46c90', 'FastSAM-s.pt': 'c9f78716a81c7aff0d608ccc73e1b82ab3aaad86005049f6a92106a0be6d0844', 'case.mp4': 'd37bb7790aa304dfeae6408d4fa2ff231d9d9ea038f3c3af0395e9f619ac1e42'}.items():
  path=work/nm
  if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise RuntimeError('Missing or different file: '+nm)
cv.setNumThreads(2)
uni=[int(i*29/2+.5) for i in range(25)]
extra=[0,62,80,116,140,163,164,181,220,269,288,305,320,338,349]
def decode(indices):
 cap=cv.VideoCapture(str(vid)); fs={}
 for i in range(350):
  if not cap.grab():break
  if i in indices:
   ok,im=cap.retrieve()
   assert ok
   fs[i]=im
 cap.release()
 return fs
