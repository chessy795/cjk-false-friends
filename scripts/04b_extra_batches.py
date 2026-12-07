"""Step 4b. Extra judge batches.
 bare: 300 random core items shown WITHOUT glosses (bare-word ablation; same label scheme).
 canto: run after 05_labels.py -- items some judge called partly/wrong that have CC-Canto senses, re-shown with the
        Cantonese senses added (does a Cantonese reader recover the missing meaning?).
Run: python -I -X utf8 scripts/04b_extra_batches.py bare|canto
"""
import json, os, random, sys, re
import pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = f'{ROOT}/judge'
items = [json.loads(l) for l in open(f'{J}/items.jsonl', encoding='utf8')]
if sys.argv[1] == 'bare':
    random.seed(11)
    core = [i for i in items if i['grp'] == 'core' and not i.get('dropped')]
    pick = random.sample(core, 300)
    with open(f'{J}/batches_extra/bare.txt', 'w', encoding='utf8') as f:
        for it in pick:
            t = it['text']
            if it['lang'] == 'ja':
                m = re.match(r'Japanese (\S+) \[([^\]]*)\].*\|\| Chinese (\S+) \[([^\]]*)\]', t)
                s = f'Japanese {m.group(1)} [{m.group(2)}] || Chinese {m.group(3)} [{m.group(4)}]'
            else:
                m = re.match(r'Korean (\S+) \(([^,]+), ([^)]+)\).*\|\| Chinese (\S+) \[([^\]]*)\]', t)
                s = f'Korean {m.group(1)} ({m.group(2)}, {m.group(3)}) || Chinese {m.group(4)} [{m.group(5)}]'
            f.write(f'{it["id"]}\t{s}\n')
    print('bare', len(pick))
else:
    ja = {json.loads(l)['form']: json.loads(l) for l in open(f'{ROOT}/data/ja_items.jsonl', encoding='utf8')}
    ko = {'|'.join((x['hangul'], x['hanja'], x['pos'])): x for x in map(json.loads, open(f'{ROOT}/data/ko_items.jsonl', encoding='utf8'))}
    out = []
    for lang, src in (('ja', ja), ('ko', ko)):
        lab = pd.read_csv(f'{ROOT}/out/labels_{lang}.csv', encoding='utf-8')
        lab = lab[lab.prov.isin(['judges_agree', 'judges_disagree']) & lab.c_worst.isin(['partly', 'wrong'])]
        for k in lab.key:
            x = src.get(k)
            if not x or not x.get('yue_gl'): continue
            it = next(i for i in items if i['lang'] == lang and i['key'] == k)
            out.append((it['id'], it['text'] + ' || Cantonese senses of the same characters (CC-Canto): ' + '; '.join(x['yue_gl'][:6])))
    with open(f'{J}/batches_extra/canto.txt', 'w', encoding='utf8') as f:
        for i, t in out: f.write(f'{i}\t{t}\n')
    print('canto', len(out))
