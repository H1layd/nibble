import ctypes as c
from ctypes import wintypes as w
import json, os, struct, subprocess, time, zlib, traceback
from pathlib import Path
root=Path(__file__).parent
u=c.WinDLL('user32',use_last_error=True); g=c.WinDLL('gdi32',use_last_error=True)
# Match the Bit window's per-monitor-v2 coordinates before moving the real cursor.
u.SetProcessDpiAwarenessContext.argtypes=[c.c_void_p]
u.SetProcessDpiAwarenessContext.restype=w.BOOL
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))

u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)];u.GetClientRect.restype=w.BOOL
u.GetDC.argtypes=[w.HWND];u.GetDC.restype=w.HDC
u.ReleaseDC.argtypes=[w.HWND,w.HDC]
u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT];u.PrintWindow.restype=w.BOOL
u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
u.SetForegroundWindow.argtypes=[w.HWND];u.SetForegroundWindow.restype=w.BOOL
u.BringWindowToTop.argtypes=[w.HWND];u.BringWindowToTop.restype=w.BOOL
u.ClientToScreen.argtypes=[w.HWND,c.POINTER(w.POINT)];u.ClientToScreen.restype=w.BOOL
u.SetCursorPos.argtypes=[c.c_int,c.c_int];u.SetCursorPos.restype=w.BOOL
u.GetCursorPos.argtypes=[c.POINTER(w.POINT)];u.GetCursorPos.restype=w.BOOL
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
  (root/'widgets.png').write_bytes(png)
  assert rgb(0,0)==[24,32,42],rgb(0,0)
  assert rgb(13,37)!=rgb(0,0), 'button background missing'
  return dict(width=width,height=height,background=rgb(0,0),button=rgb(13,37))
 finally:
  g.SelectObject(mem,old);g.DeleteObject(bmp);g.DeleteDC(mem);u.ReleaseDC(h,dc)


def wait(name,expected=None):
 path=root/name
 for _ in range(600):
  if p.poll() is not None:raise RuntimeError('probe exited '+str(p.returncode)+'\n'+(root/'probe.log').read_text(errors='replace'))
  try:
   text=path.read_text(encoding='utf-8')
   if text:
    if expected is None or text==expected:return text
  except (FileNotFoundError,PermissionError):pass
  time.sleep(.05)
 raise TimeoutError(name)
try:
 for path in root.glob('*.flag'):path.unlink()
 with (root/'probe.log').open('wb') as log:
  p=subprocess.Popen([str(root/'probe.exe')],stdout=log,stderr=subprocess.STDOUT)
  try:
   wait('ready.flag')
   found=[]
   callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
   @callback
   def enum(hwnd,arg):
    pid=w.DWORD();u.GetWindowThreadProcessId(hwnd,c.byref(pid))
    if pid.value==p.pid and u.IsWindowVisible(hwnd):found.append(hwnd)
    return True
   u.EnumWindows(enum,0);assert found
   h=found[0];u.BringWindowToTop(h);u.SetForegroundWindow(h);time.sleep(.2);image=capture(h)
   saved_cursor=w.POINT();assert u.GetCursorPos(c.byref(saved_cursor))
   def move(x,y):
    point=w.POINT(x,y);assert u.ClientToScreen(h,c.byref(point))
    assert u.SetCursorPos(point.x,point.y)
    u.PostMessageW(h,0x200,1,(y<<16)|x)

   def down(x,y):
    (root/'pressed.flag').unlink(missing_ok=True)
    move(x,y)
    u.PostMessageW(h,0x201,1,(y<<16)|x);wait('pressed.flag',str(x)+','+str(y))
   down(20,45)
   u.PostMessageW(h,0x202,0,(45<<16)|20);wait('saved.flag','saved')
   down(20,80)
   u.PostMessageW(h,0x202,0,(80<<16)|20);wait('checked.flag','true')
   down(100,110)
   move(390,110);wait('level.flag','high')
   u.PostMessageW(h,0x202,0,(110<<16)|390)
   u.PostMessageW(h,0x10,0,0)
   assert p.wait(timeout=30)==0
   assert (root/'closed.flag').read_text()=='closed'
   (root/'probe-result.json').write_text(json.dumps(dict(image=image,button=True,checkbox=True,slider=True,close=True),indent=2))
  finally:
   if 'saved_cursor' in globals():u.SetCursorPos(saved_cursor.x,saved_cursor.y)
   if p.poll() is None:p.kill();p.wait()
except Exception:
 (root/'probe-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
