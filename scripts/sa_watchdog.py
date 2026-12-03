from dgtf_engine.sa.watchdog import *

if __name__ == '__main__':
    from dgtf_engine.sa import watchdog as w
    import json
    print(json.dumps(w.ensure_online(), ensure_ascii=False))
