import ctypes as c
from ctypes import wintypes as w
import json, os, struct, subprocess, time, zlib, traceback
from pathlib import Path
root=Path(__file__).parent
u=c.WinDLL('user32',use_last_error=True); g=c.WinDLL('gdi32',use_last_error=True)
u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)];u.GetClientRect.restype=w.BOOL
u.GetDC.argtypes=[w.HWND];u.GetDC.restype=w.HDC
u.ReleaseDC.argtypes=[w.HWND,w.HDC]
u.PrintWindow.argtypes=[w.HWND,w.HDC,w.UINT];u.PrintWindow.restype=w.BOOL
u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
u.SetForegroundWindow.argtypes=[w.HWND];u.SetForegroundWindow.restype=w.BOOL
u.BringWindowToTop.argtypes=[w.HWND];u.BringWindowToTop.restype=w.BOOL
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
  (root/'text-input.png').write_bytes(png)
  assert rgb(0,0)==[24,32,42],rgb(0,0)
  assert width==600 and height==240,(width,height)
  return dict(width=width,height=height,background=rgb(0,0),captured=True)
 finally:
  g.SelectObject(mem,old);g.DeleteObject(bmp);g.DeleteDC(mem);u.ReleaseDC(h,dc)



def wait_for(check, description):
 until=time.monotonic()+15
 while time.monotonic()<until:
  if p.poll() is not None:raise AssertionError('window exited: '+str(p.returncode))
  try:
   value=check()
   if value:return value
  except (FileNotFoundError,PermissionError,ValueError,IndexError):pass
  time.sleep(.02)
 raise AssertionError('timeout: '+description)

def state():
 parts=(root/'state.txt').read_text(encoding='utf-8').split('|',3)
 return int(parts[0]),int(parts[1]),int(parts[2]),parts[3]
def expect(value):
 wait_for(lambda:state()[3]==value,'text '+repr(value))
def key(code):
 u.PostMessageW(hwnd,0x100,code,1);u.PostMessageW(hwnd,0x101,code,0xC0000001)
def typed(text):
 data=text.encode('utf-16-le')
 for i in range(0,len(data),2):u.PostMessageW(hwnd,0x102,int.from_bytes(data[i:i+2],'little'),1)
p=None
try:
 with (root/'text-input.log').open('wb') as log:
  p=subprocess.Popen([str(root/'text-field.exe')],stdout=log,stderr=subprocess.STDOUT)
  found=[];callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
  @callback
  def enum(h,arg):
   pid=w.DWORD();u.GetWindowThreadProcessId(h,c.byref(pid))
   if pid.value==p.pid and u.IsWindowVisible(h):found.append(h)
   return True
  def find():
   found.clear();u.EnumWindows(enum,0);return found
  wait_for(find,'window');hwnd=found[0];u.BringWindowToTop(hwnd);u.SetForegroundWindow(hwnd);time.sleep(.2)
  wait_for(lambda:(root/'ready.flag').exists(),'ready')
  u.PostMessageW(hwnd,0x200,0,(60<<16)|24)
  u.PostMessageW(hwnd,0x201,1,(60<<16)|24)
  u.PostMessageW(hwnd,0x202,0,(60<<16)|24)
  time.sleep(.1);typed('Test Жё');expect('Test Жё')
  key(37);wait_for(lambda:state()[0]==6,'left')
  key(8);expect('Test ё');key(46);expect('Test ')
  key(36);wait_for(lambda:state()[0]==0,'home');typed('Ж');expect('ЖTest ')
  key(35);wait_for(lambda:state()[0]==6,'end');typed('ё');expect('ЖTest ё')
  u.PostMessageW(hwnd,0x100,16,1);wait_for(lambda:state()[2]&1,'shift held')
  key(37);wait_for(lambda:state()[:2]==(6,7),'selection')
  u.PostMessageW(hwnd,0x101,16,0xC0000001);wait_for(lambda:state()[2]==0,'shift released')
  typed('Я');expect('ЖTest Я');key(13)
  wait_for(lambda:(root/'submitted.txt').read_text(encoding='utf-8')=='ЖTest Я','Enter submit')
  time.sleep(.1);image=capture(hwnd)
  u.PostMessageW(hwnd,0x10,0,0);assert p.wait(timeout=20)==0
  (root/'text-input-result.json').write_text(json.dumps(dict(image=image,utf8=True,selection=True,editing=True,submitted=True),indent=2))
except Exception:
 (root/'text-input-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
finally:
 if p is not None and p.poll() is None:p.kill();p.wait()
