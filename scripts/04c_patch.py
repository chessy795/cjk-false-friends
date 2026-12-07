"""Step 4c (history). After the first judging round started, four lexicon bugs were fixed in 01_lexicon.py (empty glosses of
variant-only CC-CEDICT entries, kana tails longer than 3, the repeat mark 々, pinyin of proper-name entries).
This script keeps every item id and batch position, rewrites each item's text from the fixed lexicon, marks items that
are no longer homographs as dropped, and writes the changed, still-valid items to judge/batches_extra/redo.txt so that
both judges label them again (their earlier labels for those ids are then replaced).
Run: python -I -X utf8 scripts/04c_patch.py
"""
import json, os, glob, importlib.util
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = f'{ROOT}/judge'
spec = importlib.util.spec_from_file_location('b', f'{ROOT}/scripts/04_batches.py')
src = open(f'{ROOT}/scripts/04_batches.py', encoding='utf8').read()
# reuse the text builders and lexicon loading of 04_batches without re-drawing the sample
ns = {'__file__': f'{ROOT}/scripts/04_batches.py'}
exec(src.split('items = []')[0], ns)
exec('def _x(): pass\n' + src.split('items = []')[1].split('for grp, fs in')[0], ns)
ja, ko_ent = ns['ja'], {ns['ekey'](e): e for es in ns['ko'].values() for e in es if 'zh_gl' in e}
items = [json.loads(l) for l in open(f'{J}/items_v1.jsonl', encoding='utf8')]
import re
def strip(t): return re.sub(r'\[[^\]]*\]', '', t)
changed = dropped = 0
redo = []
for it in items:
    if it['lang'] == 'ja':
        x = ja.get(it['key']); new = ns['ja_text'](x) if x else None
    else:
        e = ko_ent.get(tuple(it['key'].split('|'))); new = ns['ko_text'](e) if e else None
    if new is None: it['dropped'] = True; dropped += 1; continue
    if new != it['text']:
        it['text_v1'] = it['text']; it['text'] = new
        # only a change in the glosses (not in the pinyin shown) calls for a new label
        if strip(new) != strip(it['text_v1']): it['redo'] = True; changed += 1; redo.append(it)
with open(f'{J}/items.jsonl', 'w', encoding='utf8') as f:
    for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')
B = 250
for b in range(0, len(items), B):
    with open(f'{J}/batches/b{b // B:03d}.txt', 'w', encoding='utf8') as f:
        for it in items[b:b + B]: f.write(f'{it["id"]}\t{it["text"]}\n')
os.makedirs(f'{J}/batches_extra', exist_ok=True)
with open(f'{J}/batches_extra/redo.txt', 'w', encoding='utf8') as f:
    for it in redo: f.write(f'{it["id"]}\t{it["text"]}\n')
print('items', len(items), 'changed', changed, 'dropped', dropped)
