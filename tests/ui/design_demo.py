import ctypes as c
from ctypes import wintypes as w
import json, os, struct, subprocess, time, zlib, traceback, hashlib
from pathlib import Path
root=Path(__file__).parent
u=c.WinDLL('user32',use_last_error=True); g=c.WinDLL('gdi32',use_last_error=True)
u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)];u.GetClientRect.restype=w.BOOL
u.GetDC.argtypes=[w.HWND];u.GetDC.restype=w.HDC
u.ReleaseDC.argtypes=[w.HWND,w.HDC]
u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT];u.PrintWindow.restype=w.BOOL
u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
g.CreateCompatibleDC.argtypes=[w.HDC];g.CreateCompatibleDC.restype=w.HDC
g.CreateCompatibleBitmap.argtypes=[w.HDC,c.c_int,c.c_int];g.CreateCompatibleBitmap.restype=w.HBITMAP
g.SelectObject.argtypes=[w.HDC,w.HGDIOBJ];g.SelectObject.restype=w.HGDIOBJ
g.GetDIBits.argtypes=[w.HDC,w.HBITMAP,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT]
g.DeleteObject.argtypes=[w.HGDIOBJ];g.DeleteDC.argtypes=[w.HDC]
class Header(c.Structure):
 _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),('image',w.DWORD),('x',w.LONG),('y',w.LONG),('used',w.DWORD),('important',w.DWORD)]
def chunk(kind,data): return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
def capture(h):
 r=w.RECT();assert u.GetClientRect(h,c.byref(r));width=r.right; height=r.bottom
 dc=u.GetDC(h); mem=g.CreateCompatibleDC(dc); bmp=g.CreateCompatibleBitmap(dc,width,height);old=g.SelectObject(mem,bmp)
 try:
  assert u.PrintWindow(h,mem,1)
  g.SelectObject(mem,old)
  info=Header(c.sizeof(Header),width,-height,1,32,0,0,0,0,0,0)
  data=(c.c_ubyte*(width*height*4))();assert g.GetDIBits(mem,bmp,0,height,data,c.byref(info),0)==height
  raw=bytes(data)
  def rgb(x,y):
   off=(y*width+x)*4;return [raw[off+2],raw[off+1],raw[off]]
  scan=b''.join(b'\0'+bytes(v for x in range(width) for v in rgb(x,y)) for y in range(height))
  png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b'')
  (root/'design-window.png').write_bytes(png)
  assert rgb(0,0)==[16,20,22],rgb(0,0)
  assert width==940 and height==640,(width,height)
  return dict(width=width,height=height,background=rgb(0,0),captured=True, digest=hashlib.sha256(raw).hexdigest())
 finally:
  g.SelectObject(mem,old);g.DeleteObject(bmp);g.DeleteDC(mem);u.ReleaseDC(h,dc)


p=None
try:
 with (root/'design-demo.log').open('wb') as log:
  p=subprocess.Popen([str(root/'design-demo.exe')],stdout=log,stderr=subprocess.STDOUT)
  found=[]
  callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
  @callback
  def enum(hwnd,arg):
   pid=w.DWORD();u.GetWindowThreadProcessId(hwnd,c.byref(pid))
   if pid.value==p.pid and u.IsWindowVisible(hwnd):found.append(hwnd)
   return True
  for _ in range(200):
   if p.poll() is not None:raise RuntimeError('font demo exited '+str(p.returncode))
   found.clear();u.EnumWindows(enum,0)
   if found:break
   time.sleep(.05)
  assert found,'font demo window did not appear'
  time.sleep(1)
  first=capture(found[0])
  # The meter retargets every 1.2 s, independent of how fast frames are drawn.
  frames=[first]
  for _ in range(4):
   time.sleep(.65);frames.append(capture(found[0]))
  assert len({frame['digest'] for frame in frames})>1,'animation never changed the presented frame'
  # Replay is a real widget: press and release on its explicit rectangle.
  u.PostMessageW(found[0],0x200,0,(425<<16)|100)
  u.PostMessageW(found[0],0x201,1,(425<<16)|100);time.sleep(.4)
  u.PostMessageW(found[0],0x202,0,(425<<16)|100);time.sleep(1.2)
  image=capture(found[0]);image['animated_frames']=len({frame['digest'] for frame in frames})
  u.PostMessageW(found[0],0x10,0,0)
  assert p.wait(timeout=30)==0
  log.flush()
  report=(root/'design-demo.log').read_text(encoding='utf-8')
  image['performance_report']=report.strip()
  (root/'design-result.json').write_text(json.dumps(image,indent=2))
except Exception:
 (root/'design-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
finally:
 if p is not None and p.poll() is None:p.kill();p.wait()
