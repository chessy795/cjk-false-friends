"""Assemble the release folder (code + derived data) next to the repo. Not pushed anywhere.
Checks: no caption/subtitle text (counts files hold token->count only), no JKVC or
StingrayBench item rows, no e-mail addresses."""
import json, re, shutil, glob
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DST = ROOT.parent / 'false_friends_release'
if DST.exists(): shutil.rmtree(DST)
keep = ['run_all.ps1', 'data/ja_freq.json', 'data/ko_freq.json', 'data/ja_items.jsonl',
        'data/ko_items.jsonl', 'data/lexicon_meta.json', 'judge/PROMPT.md', 'judge/items.jsonl',
        'judge/items_v1.jsonl', 'out/headline.json']
keep += [p for p in glob.glob('scripts/*.py', root_dir=ROOT)]
keep += [p for p in glob.glob('out/*.md', root_dir=ROOT) + glob.glob('out/*.csv', root_dir=ROOT)]
keep += [p for p in glob.glob('out/counts/*/*.json', root_dir=ROOT)]
keep += [p for p in glob.glob('paper/fig/*.png', root_dir=ROOT)]
for d in ['batches', 'batches_extra', 'gemini_h', 'gemini_h_extra', 'haiku', 'haiku_extra', 'haiku_n',
          'haiku_n_extra', 'haiku_n_repeat', 'haiku_retest']:
    keep += [p for p in glob.glob(f'judge/{d}/**/*', root_dir=ROOT, recursive=True) if (ROOT/p).is_file()]
for p in keep:
    (DST/p).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT/p, DST/p)
for f in ['README.md', 'LICENSE', 'LICENSE-DATA.md', 'CITATION.cff']:
    shutil.copy2(ROOT/'release_meta'/f, DST/f)
# redact long or multi-word tokens that are not dictionary entries (titles, lyric runs):
# they are pooled into one placeholder per POS, so every total and class share is unchanged
import collections
jforms = {json.loads(l)['form'] for l in open(ROOT/'data/ja_items.jsonl', encoding='utf-8')}
kforms = {json.loads(l)['hangul'] for l in open(ROOT/'data/ko_items.jsonl', encoding='utf-8')}
def redact(counts, lang):
    out, n = collections.Counter(), 0
    for k, v in counts.items():
        surf, _, pos = k.partition('	')
        known = surf in (jforms if lang == 'ja' else kforms)
        if not known and (len(surf) > 10 or ' ' in surf):
            k = '<redacted>' + ('	' + pos if pos else ''); n += 1
        out[k] += v
    return dict(out), n
nred = 0
for f in list(DST.glob('data/*_freq.json')) + list(DST.glob('out/counts/*/*.json')):
    lang = 'ko' if ('ko' in f.parent.name or f.name.startswith('ko')) else 'ja'
    d = json.load(open(f, encoding='utf-8'))
    d['counts'], n = redact(d['counts'], lang); nred += n
    json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
print('redacted keys:', nred)
# checks
bad = []
for f in DST.glob('out/counts/*/*.json'):
    d = json.load(open(f, encoding='utf-8'))
    assert set(d) <= {'n', 'videos', 'counts', 'counts_read1'}, (f, set(d))
    long = [k for k in d['counts'] if len(k) > 25]
    if long: bad.append((f.name, long[:3]))
mail = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
for f in DST.rglob('*'):
    if f.is_file() and f.suffix in {'.md', '.py', '.csv', '.json', '.jsonl', '.tsv', '.txt', '.cff', '.ps1'}:
        t = f.read_text(encoding='utf-8', errors='ignore')
        if mail.search(t.replace('noreply@example.invalid', '')): bad.append((str(f), 'email-like string'))
assert not list(DST.rglob('*.xlsx')) and not (DST/'data/ext').exists()
n = sum(1 for f in DST.rglob('*') if f.is_file()); mb = sum(f.stat().st_size for f in DST.rglob('*') if f.is_file())/1e6
print(f'{DST}: {n} files, {mb:.1f} MB; flags: {bad[:10]}')
