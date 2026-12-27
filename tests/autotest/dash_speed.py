"""Each fighter's fastest dash in the traces, in units a frame (act 10, dash forward): test_pair_att.py's timed punishes use it.

  python tests/autotest/dash_speed.py tests/autotest/dash_speed.json build/sim/att_try build/sim/att2
"""
import json,sys,collections
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cast_scenes as C
def one(p):
    t=json.loads(p.read_text(encoding='utf-8')); c=t['cell']; fr=C.frames_of(t); out=[]
    for w,s in (('m',c['att']),('r',c['def'])):
        f=min(fr)
        while f<max(fr):
            if f in fr and fr[f][f'{w}_act']==10:
                a=f
                while f+1 in fr and fr[f+1][f'{w}_act']==10: f+=1
                if f-a>=2: out.append((s,round(abs(fr[f][f'{w}_x']-fr[a][f'{w}_x'])/(f-a),2),f-a))
            f+=1
    return out
if __name__=='__main__':
    ps=[p for r in sys.argv[2:] for p in Path(r).rglob('trace_*.json')]
    b=collections.defaultdict(list)
    with ProcessPoolExecutor(6) as ex:
        for o in ex.map(one,ps,chunksize=50):
            for s,v,n in o: b[s].append((v,n))
    top={s:max(v)[0] for s,v in b.items()}; print(len(ps),len(top),sorted(top.items(),key=lambda x:-x[1])); print('sentinel',collections.Counter(b['sentinel']).most_common(5)); json.dump(top,open(sys.argv[1],'w'),indent=1,sort_keys=True)
