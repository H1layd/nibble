#!/usr/bin/env python3
"""Run the font surface fixture on Windows and check per-process GDI resources."""
import argparse,ctypes,json,os,queue,subprocess,threading,time,traceback
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('binary',type=Path);p.add_argument('--output',type=Path,default=Path('font-resources.json'));a=p.parse_args()
 if os.name!='nt':p.error('this check requires native Windows')
 from ctypes import wintypes
 api=ctypes.WinDLL('user32',use_last_error=True)
 api.GetGuiResources.argtypes=[wintypes.HANDLE,wintypes.DWORD];api.GetGuiResources.restype=wintypes.DWORD
 process=subprocess.Popen([str(a.binary.resolve()),'--resources'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',bufsize=1)
 lines=queue.Queue();log=[]
 def reader():
  for line in process.stdout:lines.put(line.rstrip('\r\n'))
  lines.put(None)
 threading.Thread(target=reader,daemon=True).start()
 def until(marker):
  deadline=time.monotonic()+180
  while True:
   line=lines.get(timeout=max(0.1,deadline-time.monotonic()))
   if line is None:raise AssertionError(('fixture ended before '+marker,log))
   log.append(line)
   if line==marker:return
 def count():
  ctypes.set_last_error(0);result=api.GetGuiResources(wintypes.HANDLE(int(process._handle)),0);error=ctypes.get_last_error()
  if result==0 and error:raise ctypes.WinError(error)
  return result
 try:
  until('FONT_READY');before=count();process.stdin.write('\n');process.stdin.flush()
  until('FONT_DONE');after=count();assert after<=before+2,('GDI object growth',before,after)
  process.stdin.write('\n');process.stdin.flush();assert process.wait(timeout=30)==0
  result={'cycles':1000,'gdi_before':before,'gdi_after':after,'log':log}
  a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
 except Exception:
  a.output.with_name('font-resources-error.json').write_text(json.dumps({'log':log,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf-8')
  raise
 finally:
  if process.poll() is None:process.kill();process.wait()
  process.stdin.close();process.stdout.close()
if __name__=='__main__':main()
