import json, os
base=os.path.join(os.path.dirname(__file__), '..', '.opencode', 'skills', 'inkpuppet-doc')
shots=json.load(open(os.path.join(base,'shots.json'),encoding='utf-8'))['shots']
tl=json.load(open(os.path.join(base,'timeline.json'),encoding='utf-8'))['lines']
by={l['id']:l for l in tl}
out=[]
for s in shots:
    l=by.get(s.get('line_id'),{})
    out.append({
        'id':s['id'],'t0':s['t0'],'t1':s['t1'],'scene':s['scene'],'camera':s.get('camera'),
        'speaker':s.get('speaker'),'text':l.get('text',''),'line_id':s.get('line_id')
    })
json.dump({'fps':30,'width':1920,'height':1080,'shots':out},open(os.path.join(os.path.dirname(__file__),'src','data.json'),'w',encoding='utf-8'),indent=2,ensure_ascii=False)
print('ok',len(out))
