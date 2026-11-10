import os,sys
sys.path.insert(0,'dgtf_app')
import engine_runner as er
print('SELF',er._pid_alive(os.getpid()))
print('DEAD',er._pid_alive(99999999))
print('BAD',er._pid_alive('x'))
