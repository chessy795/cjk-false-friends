"""Step 4. Choose the items the model judges label and write gloss-grounded batches.
Core = the most frequent homograph types/forms up to CORE share of spoken homograph tokens.
Tail = random heard items outside the core; unheard = random dictionary items never heard (for type shares).
The KRDict translators' Chinese/Japanese equivalents are NOT shown to the judges (held out for validation).
Run: python -I -X utf8 scripts/04_batches.py
"""
import json, os, random, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, NTAIL, NUNHEARD, BATCH = 0.90, 300, 200, 250
random.seed(20261207)
J = os.path.join(ROOT, 'judge')

def short(gls, k): return '; '.join(gls[:k])

ja = {}
for l in open(f'{ROOT}/data/ja_items.jsonl', encoding='utf8'):
    x = json.loads(l)
    if 'zh_gl' in x: ja[x['form']] = x
jc = json.load(open(f'{ROOT}/data/ja_freq.json', encoding='utf8'))['counts']
heard = sorted(((jc[f], f) for f in ja if f in jc), reverse=True)
tot = sum(n for n, _ in heard); cum = 0; core = []
for n, f in heard:
    if cum >= CORE * tot: break
    core.append(f); cum += n
rest = [f for n, f in heard if f not in set(core)]
tail = random.sample(rest, NTAIL)
unheard = random.sample([f for f in ja if f not in jc], NUNHEARD)

ko = collections.defaultdict(list)
for l in open(f'{ROOT}/data/ko_items.jsonl', encoding='utf8'):
    x = json.loads(l); ko[x['hangul']].append(x)
kc = json.load(open(f'{ROOT}/data/ko_freq.json', encoding='utf8'))['counts']
def ko_entries(key):
    f, pos = key.split('\t'); es = ko.get(f, [])
    return [e for e in es if e['pos'] == pos] or es
kh = sorted(((n, k) for k, n in kc.items() if any('zh_gl' in e for e in ko_entries(k))), reverse=True)
tot = sum(n for n, _ in kh); cum = 0; kcore_forms = []
for n, k in kh:
    if cum >= CORE * tot: break
    kcore_forms.append(k); cum += n
def ekey(e): return (e['hangul'], e['hanja'], e['pos'])
kcore, seen = [], set()
for k in kcore_forms:
    for e in ko_entries(k):
        if 'zh_gl' in e and ekey(e) not in seen: seen.add(ekey(e)); kcore.append(e)
heard_entries = {ekey(e): e for n, k in kh for e in ko_entries(k) if 'zh_gl' in e}
ktail = random.sample([e for kk, e in heard_entries.items() if kk not in seen], NTAIL)
allk = {ekey(e): e for es in ko.values() for e in es if 'zh_gl' in e}
kunheard = random.sample([e for kk, e in allk.items() if kk not in heard_entries], NUNHEARD)

items = []
def ja_text(x):
    ss = []
    for i, s in enumerate(x['ja_senses'][:6]):
        tag = ' (' + ','.join(s['misc']) + ')' if s['misc'] else ''
        ss.append(f'{i+1}) {short(s["gl"], 3)}{tag}')
    rd = '/'.join(x['ja_read'][:2])
    return f'Japanese {x["form"]} [{rd}]: ' + ' '.join(ss) + f' || Chinese {x["zh_form"]} [{x["zh_py"]}]: ' + short(x['zh_gl'], 8)
def ko_text(e):
    ss = []
    for i, s in enumerate(e['ko_senses'][:6]):
        d = s['en_def'].rstrip('.')
        ss.append(f'{i+1}) {s["en"]}' + (f' ({d})' if d else ''))
    return f'Korean {e["hangul"]} ({e["hanja"]}, {e["pos"]}): ' + ' '.join(ss) + f' || Chinese {e["zh_form"]} [{e["zh_py"]}]: ' + short(e['zh_gl'], 8)
for grp, fs in (('core', core), ('tail', tail), ('unheard', unheard)):
    for f in fs:
        x = ja[f]; items.append({'lang': 'ja', 'grp': grp, 'key': f, 'text': ja_text(x)})
for grp, es in (('core', kcore), ('tail', ktail), ('unheard', kunheard)):
    for e in es:
        items.append({'lang': 'ko', 'grp': grp, 'key': '|'.join(ekey(e)), 'text': ko_text(e)})
random.shuffle(items)
for i, it in enumerate(items): it['id'] = f'{it["lang"][0].upper()}{i:05d}'
with open(f'{J}/items.jsonl', 'w', encoding='utf8') as f:
    for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')
os.makedirs(f'{J}/batches', exist_ok=True)
for b in range(0, len(items), BATCH):
    with open(f'{J}/batches/b{b // BATCH:03d}.txt', 'w', encoding='utf8') as f:
        for it in items[b:b + BATCH]: f.write(f'{it["id"]}\t{it["text"]}\n')
print('items', len(items), collections.Counter((i['lang'], i['grp']) for i in items), 'batches', (len(items) + BATCH - 1) // BATCH)
