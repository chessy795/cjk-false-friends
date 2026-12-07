"""Step 5. Read the two judges' labels, measure agreement, and give every homograph in the lexicon its judge labels and their
provenance (judges_agree / judges_disagree / one_judge / unjudged). Unjudged homographs get no label: no classifier fills them.
Outputs: out/labels_ja.csv, out/labels_ko.csv, out/AGREEMENT.md
Run: python -I -X utf8 scripts/05_labels.py
"""
import json, os, re, glob, collections, math
import numpy as np, pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def md(df):
    """Markdown table without the tabulate package."""
    df = df.reset_index()
    cols = [str(c) for c in df.columns]
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    for r in df.itertuples(index=False): out.append('| ' + ' | '.join(str(v) for v in r) + ' |')
    return chr(10).join(out)

J = f'{ROOT}/judge'
COARSE = {'S': 'right', 'C': 'right', 'T': 'partly', 'O': 'partly', 'D': 'wrong'}
ORD = {'right': 0, 'partly': 1, 'wrong': 2}
JUDGES = ['haiku', 'gemini']
# judge name -> output folder. 'gemini' = Gemini 4 Hydrogen High (Antigravity). judge/gemini/ holds an earlier, stopped
# partial run on Antigravity's 'pro' model (MODEL_PLACEHOLDER_M531), kept only as an extra comparison.
# haiku = neutral-wrapper Haiku run (primary); haiku_w = first Haiku run, whose wrapper added advice against over-calling D (sensitivity)
JDIR = {'haiku': 'haiku_n', 'gemini': 'gemini_h', 'haiku_w': 'haiku'}

def read_judge(name):
    lab = {}
    # main batches, then the redo batch (items whose glosses changed after the lexicon fix, see 04c_patch.py) overrides
    redo_ids = {json.loads(l)['id'] for l in open(f'{J}/items.jsonl', encoding='utf8') if json.loads(l).get('redo')}
    # then the full-gloss batch (items whose Chinese glosses had been cut at 8, see 04d_fullgloss.py) overrides both
    full_ids = {json.loads(l)['id'] for l in open(f'{J}/items.jsonl', encoding='utf8') if json.loads(l).get('fullgloss')}
    files = (sorted(glob.glob(f'{J}/{JDIR.get(name, name)}/b*.tsv')) + [f'{J}/{JDIR.get(name, name)}_extra/redo.tsv']
             + [f'{J}/{JDIR.get(name, name)}_extra/fullgloss.tsv'])
    for f in files:
        if not os.path.exists(f): continue
        is_redo = f.endswith('redo.tsv'); is_full = f.endswith('fullgloss.tsv')
        for ln in open(f, encoding='utf8'):
            p = re.split(r'\t|\s{2,}| ', ln.strip())
            if len(p) >= 2 and re.match(r'^[JK]\d{5}$', p[0]) and p[1] in COARSE:
                if p[0] in redo_ids and not (is_redo or is_full): continue  # label was given to the pre-fix text
                lab[p[0]] = (p[1], p[2] if len(p) > 2 and p[2] in '01' else None)
    return lab

def kalpha(data, metric='nominal'):
    """Krippendorff's alpha for 2+ coders, no missing within units passed. data: list of lists of category ints."""
    vals = sorted({v for u in data for v in u})
    idx = {v: i for i, v in enumerate(vals)}; k = len(vals)
    o = np.zeros((k, k))
    for u in data:
        m = len(u)
        if m < 2: continue
        for a in range(m):
            for b in range(m):
                if a != b: o[idx[u[a]], idx[u[b]]] += 1 / (m - 1)
    n = o.sum(); nc = o.sum(1)
    def d(c, kk):
        if metric == 'nominal': return 0.0 if c == kk else 1.0
        return float((vals[c] - vals[kk]) ** 2)  # interval on the ordered coarse scale
    do = sum(o[c, kk] * d(c, kk) for c in range(k) for kk in range(k)) / n
    de = sum(nc[c] * nc[kk] * d(c, kk) for c in range(k) for kk in range(k)) / (n * (n - 1))
    return 1 - do / de

rows = []
for l in open(f'{ROOT}/data/ja_items.jsonl', encoding='utf8'):
    x = json.loads(l)
    if 'zh_gl' not in x or x.get('idiom4'): continue  # four-character idioms excluded (companion paper)
    ts = [s['gl'] for s in x['ja_senses'] if not set(s['misc']) & {'arch', 'obs', 'rare'}] or [s['gl'] for s in x['ja_senses']]
    rows.append({'lang': 'ja', 'key': x['form'], 'kind': x['kind'], 'rtype': x['rtype'], 'nchar': x['nchar'], 'match': x['match'],
                 'zh_form': x['zh_form'], 'archaic': x['ja_archaic']})
for l in open(f'{ROOT}/data/ko_items.jsonl', encoding='utf8'):
    x = json.loads(l)
    if 'zh_gl' not in x or x.get('idiom4'): continue
    ts = [[g.strip() for g in re.split(r'[;,]', s['en']) if g.strip()] + ([s['en_def']] if s['en_def'] else []) for s in x['ko_senses']]
    rows.append({'lang': 'ko', 'key': '|'.join((x['hangul'], x['hanja'], x['pos'])), 'kind': 'kanji', 'rtype': 'on', 'nchar': x['nchar'],
                 'match': x['match'], 'zh_form': x['zh_form'], 'archaic': False})
df = pd.DataFrame(rows)
items = pd.DataFrame([json.loads(l) for l in open(f'{J}/items.jsonl', encoding='utf8')])
items = items[items.get('dropped', pd.Series(False, index=items.index)).fillna(False) != True]
# four-character idioms are excluded from every count (companion paper): drop judged items that are idioms
_keys = set(zip(df.lang, df.key))
n0 = len(items); items = items[[(l, k) in _keys for l, k in zip(items.lang, items.key)]]
IDIOM_NOTE = f'{n0 - len(items)} judged items that are four-character idioms are excluded.'
labs = {j: read_judge(j) for j in JUDGES + ['haiku_w']}
for j in JUDGES + ['haiku_w']:
    items[j] = items.id.map(lambda i: labs[j].get(i, (None, None))[0])
    items[j + '_p'] = items.id.map(lambda i: labs[j].get(i, (None, None))[1])
both = items.dropna(subset=JUDGES).copy()
A = ['# Judge agreement', '', f'Items with labels from both judges: {len(both):,} of {len(items):,} '
     f'(haiku {items.haiku.notna().sum():,}, gemini {items.gemini.notna().sum():,}). ' + IDIOM_NOTE, '']
if len(both):
    for lang in ('ja', 'ko', None):
        b = both if lang is None else both[both.lang == lang]
        if not len(b): continue
        c1, c2 = b.haiku.map(COARSE), b.gemini.map(COARSE)
        A += [f'## {lang or "all"} (n = {len(b):,})',
              f'- Five-way labels: exact agreement {np.mean(b.haiku == b.gemini):.1%}, Cohen kappa {cohen_kappa_score(b.haiku, b.gemini):.3f}, '
              f'Krippendorff alpha (nominal) {kalpha([[a, c] for a, c in zip(b.haiku, b.gemini)]):.3f}',
              f'- Three-way (right / partly / wrong): agreement {np.mean(c1 == c2):.1%}, kappa {cohen_kappa_score(c1, c2):.3f}, '
              f'alpha (interval, ordered) {kalpha([[ORD[a], ORD[c]] for a, c in zip(c1, c2)], "interval"):.3f}',
              f'- False friend (D) vs not: kappa {cohen_kappa_score(b.haiku == "D", b.gemini == "D"):.3f}; '
              f'D share haiku {np.mean(b.haiku == "D"):.1%}, gemini {np.mean(b.gemini == "D"):.1%}']
        pp = b.dropna(subset=['haiku_p', 'gemini_p'])
        if len(pp): A.append(f'- PRIMARY sense shared: agreement {np.mean(pp.haiku_p == pp.gemini_p):.1%}, kappa {cohen_kappa_score(pp.haiku_p, pp.gemini_p):.3f}')
        cm = pd.crosstab(b.haiku, b.gemini)
        A += ['', 'Rows Haiku, columns Gemini:', '', md(cm), '']
        w = b.dropna(subset=['haiku_w'])
        if len(w):
            A += [f'Wrapper effect (first Haiku run, wrapper with advice against over-calling D, vs the neutral-wrapper run; n = {len(w):,}): '
                  f'five-way agreement {np.mean(w.haiku_w == w.haiku):.1%}, kappa {cohen_kappa_score(w.haiku_w, w.haiku):.3f}; '
                  f'D share first run {np.mean(w.haiku_w == "D"):.1%}, neutral run {np.mean(w.haiku == "D"):.1%}; '
                  f'first run vs Gemini kappa {cohen_kappa_score(w.haiku_w, w.gemini):.3f}.', '']

# ---------- final label per item ----------
jl = {(r.lang, r.key): (r.haiku, r.gemini, r.grp) for r in items.itertuples()}
jw = {(r.lang, r.key): r.haiku_w for r in items.itertuples()}
jp = {(r.lang, r.key): (r.haiku_p, r.gemini_p) for r in items.itertuples()}
def final(r):
    h, g, grp = jl.get((r.lang, r.key), (None, None, None))
    ch, cg = COARSE.get(h), COARSE.get(g)
    if ch and cg:
        prov = 'judges_agree' if ch == cg else 'judges_disagree'
        return pd.Series({'haiku': h, 'gemini': g, 'grp': grp, 'prov': prov, 'c_haiku': ch, 'c_gemini': cg,
                          'haiku_w': jw.get((r.lang, r.key)), 'c_haiku_w': COARSE.get(jw.get((r.lang, r.key))),
                          'p_haiku': jp.get((r.lang, r.key), (None, None))[0], 'p_gemini': jp.get((r.lang, r.key), (None, None))[1],
                          'c_best': min(ch, cg, key=ORD.get), 'c_worst': max(ch, cg, key=ORD.get)})
    return pd.Series({'haiku': h, 'gemini': g, 'grp': grp, 'prov': 'one_judge' if (ch or cg) else 'unjudged',
                      'c_haiku': ch, 'c_gemini': cg, 'c_best': None, 'c_worst': None})
df = pd.concat([df, df.apply(final, axis=1)], axis=1)
for lang in ('ja', 'ko'):
    d = df[df.lang == lang]
    d.to_csv(f'{ROOT}/out/labels_{lang}.csv', index=False, encoding='utf-8')
A += ['## Provenance of labels', '', md(pd.crosstab(df.lang, df.prov)), '']
open(f'{ROOT}/out/AGREEMENT.md', 'w', encoding='utf8').write('\n'.join(A))
print('\n'.join(A))
