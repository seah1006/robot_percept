import json,random,collections
from perception import gdino15_api as G
d=json.load(open('config/vocab_ko_en_general.yaml'));print({k:(type(v).__name__,len(v) if hasattr(v,'__len__') else v) for k,v in d.items()})
a=d['aliases'];c=collections.Counter(a.values());print('distinct english',len(c),'top',c.most_common(4))
for src in('webcam','simulation'):
    for t in('모니터를 찾아줘','병','머스타드','머스타드 병을 찾아줘','사람이랑 의자 찾아줘','쿠키몬스터','mustard bottle','ㅋㅋㅋ','빨간 병','컵 어디 있어'):
        try:print(src,t,'->',repr(G.normalize_prompt(t,src)))
        except Exception as e:print(src,t,'ERR',getattr(e,'code',e))
random.seed(15);ks=random.sample(list(a),20)
print('SAMPLE20',[(k,a[k]) for k in ks])
sim=json.load(open('config/vocab_ko_en.yaml'));print('sim aliases',len(sim['aliases']),'overlap w/ general with different value',[(k,sim['aliases'][k],a[k]) for k in sim['aliases'] if k in a and a[k]!=sim['phrases'].get(sim['aliases'][k],sim['aliases'][k])][:10])
print('modifiers',d['modifiers'] if len(str(d['modifiers']))<600 else list(d['modifiers'])[:30])
