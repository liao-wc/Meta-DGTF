# -*- coding: utf-8 -*-
import os,sys
py_dir=os.path.dirname(sys.executable); dlls=os.path.join(py_dir,'DLLs')
if os.path.isdir(dlls):
    os.add_dll_directory(dlls); os.environ['PATH']=dlls+os.pathsep+os.environ.get('PATH','')
import ctypes.util
_orig=ctypes.util.find_library
def _fl(name):
    if name in ('ssl','libssl'): return 'libssl-3.dll'
    if name in ('crypto','libcrypto'): return 'libcrypto-3.dll'
    return _orig(name)
ctypes.util.find_library=_fl
from otsclient.ots import main
sys.exit(main())
