from dgtf_super_agent.src.watchdog import *

if __name__ == '__main__':
    from dgtf_super_agent.src import watchdog as w
    import json
    print(json.dumps(w.ensure_online(), ensure_ascii=False))
