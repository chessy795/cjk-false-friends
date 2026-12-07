"""Step 4d (history). The judge texts showed at most 8 Chinese glosses. For characters with long CC-CEDICT entries this cut
shared senses (行 'to do; to perform' is its 11th gloss). Every judged item with more than 8 Chinese glosses is shown again
with the full gloss list (judge/batches_extra/fullgloss.txt); both judges label it again, and those labels replace the
earlier ones (05_labels.py). items.jsonl records the flag `fullgloss` and the new text `text_full`.
Run: python -I -X utf8 scripts/04d_fullgloss.py
"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = f'{ROOT}/judge'
src = open(f'{ROOT}/scripts/04_batches.py', encoding='utf8').read()
ns = {'__file__': f'{ROOT}/scripts/04_batches.py'}
exec(src.split('items = []')[0], ns)
exec('def _x(): pass\n' + src.split('items = []')[1].split('for grp, fs in')[0].replace("short(x['zh_gl'], 8)", "short(x['zh_gl'], 60)").replace("short(e['zh_gl'], 8)", "short(e['zh_gl'], 60)"), ns)
ja, ko_ent = ns['ja'], {ns['ekey'](e): e for es in ns['ko'].values() for e in es if 'zh_gl' in e}
items = [json.loads(l) for l in open(f'{J}/items.jsonl', encoding='utf8')]
out = []
for it in items:
    if it.get('dropped'): continue
    x = ja.get(it['key']) if it['lang'] == 'ja' else ko_ent.get(tuple(it['key'].split('|')))
    if x and len(x['zh_gl']) > 8:
        it['fullgloss'] = True
        it['text_full'] = ns['ja_text'](x) if it['lang'] == 'ja' else ns['ko_text'](x)
        out.append(it)
with open(f'{J}/items.jsonl', 'w', encoding='utf8') as f:
    for it in items: f.write(json.dumps(it, ensure_ascii=False) + '\n')
with open(f'{J}/batches_extra/fullgloss.txt', 'w', encoding='utf8') as f:
    for it in out: f.write(f'{it["id"]}\t{it["text_full"]}\n')
print('fullgloss', len(out))
