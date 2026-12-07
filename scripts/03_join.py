"""Step 3. Sum spoken counts and join them to the lexicon. Writes data/ja_freq.json, data/ko_freq.json and prints token mass."""
import json, glob, collections, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def agg(lang):
    N, C, per = collections.Counter(), collections.Counter(), {}
    for f in sorted(glob.glob(f'{ROOT}/out/counts/{lang}/*.json')):
        r = json.load(open(f, encoding='utf8')); N.update(r['n']); N['videos'] += r['videos']; C.update(r['counts'])
        per[os.path.basename(f)] = r['counts']
    return N, C, per
out = {}
for lang in ('ja', 'ko'):
    N, C, per = agg(lang)
    json.dump({'n': N, 'counts': C}, open(f'{ROOT}/data/{lang}_freq.json', 'w', encoding='utf8'), ensure_ascii=False)
    print(lang, dict(N), 'types', len(C))
ja = {}
for l in open(f'{ROOT}/data/ja_items.jsonl', encoding='utf8'):
    x = json.loads(l); ja[x['form']] = x
N, C = json.load(open(f'{ROOT}/data/ja_freq.json', encoding='utf8')).values()
cls = collections.Counter()
hom = []
for f, n in C.items():
    x = ja.get(f)
    if x is None: cls['kanji_not_in_jmdict'] += n
    elif 'zh_gl' not in x: cls['kanji_no_zh'] += n
    else: cls['homograph'] += n; hom.append((n, f))
hom.sort(reverse=True); tot = sum(n for n, _ in hom)
print('JA tokens', N['tok'], 'kanji tokens', N['kanji_tok'], dict(cls))
cum = 0
for i, (n, f) in enumerate(hom):
    cum += n
    for q in (.8, .9, .95, .98, .99):
        if cum - n < q * tot <= cum: print(f'  {q:.0%} of homograph tokens: top {i+1} types (min count {n})')
print('  homograph types heard', len(hom), 'heard>=5', sum(1 for n, _ in hom if n >= 5))
print('  top', hom[:40])
print('  top not in jmdict', collections.Counter({f: n for f, n in C.items() if f not in ja}).most_common(30))
# Korean
ko = collections.defaultdict(list)
for l in open(f'{ROOT}/data/ko_items.jsonl', encoding='utf8'):
    x = json.loads(l); ko[x['hangul']].append(x)
N, C = json.load(open(f'{ROOT}/data/ko_freq.json', encoding='utf8')).values()
cls = collections.Counter(); hom = []
def ko_entries(key):
    f, pos = key.split('	')
    es = ko.get(f, [])
    same = [e for e in es if e['pos'] == pos]
    return same or es
for f, n in C.items():
    es = ko_entries(f)
    if not es: cls['not_in_krdict'] += n; continue
    s = [e for e in es if 'zh_gl' in e]; nat = [e for e in es if not e.get('sino')]; sn = [e for e in es if e.get('sino') and 'zh_gl' not in e]
    key = ('hom' if s else '') + ('+native' if nat else '') + ('+sino_nozh' if sn else '')
    cls[key or 'other'] += n
    if s: hom.append((n, f, len(s), len(es)))
hom.sort(reverse=True); tot = sum(h[0] for h in hom)
print('KO tokens', N['tok'], 'counted (noun/adv etc.)', sum(C.values()), dict(cls))
cum = 0
for i, h in enumerate(hom):
    cum += h[0]
    for q in (.8, .9, .95, .98, .99):
        if cum - h[0] < q * tot <= cum: print(f'  {q:.0%} of homograph-form tokens: top {i+1} forms (min count {h[0]})')
print('  forms heard', len(hom), 'entries behind them', sum(h[2] for h in hom), 'ambiguous forms', sum(1 for h in hom if h[3] > 1))
print('  top', hom[:40])
