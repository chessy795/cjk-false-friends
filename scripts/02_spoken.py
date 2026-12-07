"""Step 2. Spoken token counts from YODAS manual (human-uploaded) YouTube captions (subsets ja000, ko000; CC BY 3.0).
Japanese: fugashi + UniDic-lite short units, keyed by the written base form (orthBase); runs of adjacent kanji
tokens are merged when the joined string is a JMdict spelling (so 図書+館 -> 図書館).
Korean: Kiwi morphemes; adjacent nouns written without a space are merged when the joined string is a KRDict
headword. Hada-verbs count once, as their noun (공부/NNG + 하/XSV -> 공부).
Per caption file a JSON of counts is cached in out/counts/<lang>/, so the run resumes. No caption text is saved.
Run: python -I -X utf8 scripts/02_spoken.py ja|ko   (4 worker processes at most)
"""
import os, sys, json, re, glob, collections, time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = {'ja': 'inputs/yodas/data/ja000/text', 'ko': 'inputs/yodas/data/ko000/text',
          # film/TV subtitles (OpenSubtitles 2018 monolingual text, Lison & Tiedemann 2016): validity and sensitivity check
          'ja_os': 'inputs/opensubs/ja.txt.gz', 'ko_os': 'inputs/opensubs/ko.txt.gz'}
NPARTS = 16
OUT = os.path.join(ROOT, 'out', 'counts')
HAN = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々]')
ALLHAN = re.compile(r'^[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々]+$')
JA_CONTENT = {'名詞', '動詞', '形容詞', '副詞', '形状詞', '代名詞', '連体詞', '感動詞'}
KO_CONTENT = {'NNG', 'NNP', 'NNB', 'NR', 'NP', 'VV', 'VA', 'MAG', 'MAJ', 'MM', 'XR', 'IC'}
KO_SKIP = {'SF', 'SP', 'SS', 'SE', 'SO', 'SW', 'SSO', 'SSC', 'W_URL', 'W_EMAIL', 'W_HASHTAG', 'W_MENTION', 'W_SERIAL', 'W_EMOJI', 'Z_CODA', 'Z_SIOT', 'USER0', 'USER1'}
FORMS = None
# Kiwi tag -> KRDict part of speech (품사)
KO_POS = {'NNG': '명사', 'NNP': '명사', 'XR': '명사', 'NNB': '의존 명사', 'NP': '대명사', 'NR': '수사', 'MAG': '부사', 'MAJ': '부사',
          'MM': '관형사', 'IC': '감탄사'}

def init(lang):
    global FORMS, TAG
    if lang == 'ja':
        FORMS = {json.loads(l)['form'] for l in open(os.path.join(ROOT, 'data', 'ja_items.jsonl'), encoding='utf8')}
        import fugashi
        TAG = fugashi.Tagger()
    else:
        FORMS = {json.loads(l)['hangul'] for l in open(os.path.join(ROOT, 'data', 'ko_items.jsonl'), encoding='utf8')}

def lines(path):
    if isinstance(path, tuple):  # (gz path, part): every NPARTS-th line, pseudo video id = part
        import gzip
        gz, part = path
        for i, ln in enumerate(gzip.open(gz, 'rt', encoding='utf8', errors='replace')):
            if i % NPARTS == part and ln.strip(): yield f'os{part:02d}', ln.rstrip(chr(10))
        return
    for ln in open(path, encoding='utf8', errors='replace'):
        p = ln.rstrip('\n').split(' ', 1)
        if len(p) == 2 and p[1].strip(): yield p[0][:11], p[1]

def do_ja(path):
    c, vids, cr = collections.Counter(), set(), collections.Counter()
    n = collections.Counter()
    for vid, t in lines(path):
        vids.add(vid)
        t = re.sub(r'(?<=[^\x00-\x7f]) +(?=[^\x00-\x7f])', '', t)
        n['chars'] += len(re.sub(r'\s', '', t))
        toks = []
        for w in TAG(t):
            f = w.feature
            p1 = f.pos1 or ''
            if p1 in ('補助記号', '空白'): continue
            base = getattr(f, 'orthBase', None) or w.surface
            if base in ('*', '', None): base = w.surface
            toks.append([w.surface, base, p1, getattr(f, 'kanaBase', None) or ''])
        i = 0
        while i < len(toks):
            s, base, p1, kb = toks[i]
            # merge runs of all-kanji tokens into the longest JMdict spelling (up to 4 tokens)
            if ALLHAN.match(s):
                for L in (4, 3, 2):
                    if i + L <= len(toks) and all(ALLHAN.match(x[0]) for x in toks[i:i + L]):
                        j = ''.join(x[0] for x in toks[i:i + L])
                        if j in FORMS: s = base = j; p1 = '名詞'; i += L - 1; break
            n['tok'] += 1
            if p1 in JA_CONTENT: n['content'] += 1
            if HAN.search(s):
                n['kanji_tok'] += 1
                c[base if HAN.search(base) else s] += 1
                if len(base) == 1 and HAN.search(base): cr[base + '	' + kb] += 1  # one-kanji words by reading (for JKVC rows)
            i += 1
    return {'n': dict(n), 'videos': len(vids), 'counts': dict(c), 'counts_read1': dict(cr)}

def do_ko(path):
    from kiwipiepy import Kiwi
    global KIWI
    if 'KIWI' not in globals(): KIWI = Kiwi(num_workers=0)
    c, vids, n = collections.Counter(), set(), collections.Counter()
    batch = list(lines(path))
    for vid, _ in batch: vids.add(vid)
    texts = [t for _, t in batch]
    for t in texts:
        toks = KIWI.tokenize(t)
        n['chars'] += len(re.sub(r'\s', '', t))
        toks = [x for x in toks if x.tag not in KO_SKIP]
        i = 0
        while i < len(toks):
            x = toks[i]; form, tag = x.form, x.tag
            if tag in ('NNG', 'NNP', 'XR'):
                for L in (3, 2):
                    seg = toks[i:i + L]
                    if len(seg) == L and all(y.tag in ('NNG', 'NNP', 'XR') for y in seg) and \
                            all(seg[k].start + seg[k].len == seg[k + 1].start for k in range(L - 1)):
                        j = ''.join(y.form for y in seg)
                        if j in FORMS: form = j; i += L - 1; break
            n['tok'] += 1
            if tag in KO_CONTENT: n['content'] += 1
            if tag in KO_POS:
                c[form + '	' + KO_POS[tag]] += 1
            i += 1
    return {'n': dict(n), 'videos': len(vids), 'counts': dict(c)}

def work(args):
    lang, path = args
    name = f'part{path[1]:02d}.json' if isinstance(path, tuple) else os.path.basename(path).replace('.txt', '.json')
    out = os.path.join(OUT, lang, name)
    if os.path.exists(out): return out
    base = lang.split('_')[0]
    if FORMS is None: init(base)
    r = (do_ja if base == 'ja' else do_ko)(path)
    json.dump(r, open(out + '.tmp', 'w', encoding='utf8'), ensure_ascii=False)
    os.replace(out + '.tmp', out)
    return out

if __name__ == '__main__':
    lang = sys.argv[1]
    os.makedirs(os.path.join(OUT, lang), exist_ok=True)
    files = [(CORPUS[lang], k) for k in range(NPARTS)] if lang.endswith('_os') else sorted(glob.glob(os.path.join(CORPUS[lang], '*.txt')))
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else len(files)
    t0 = time.time()
    with Pool(4, initializer=init, initargs=(lang.split('_')[0],)) as p:
        for k, o in enumerate(p.imap_unordered(work, [(lang, f) for f in files[:lim]])):
            if k % 10 == 0: print(k, round(time.time() - t0), 's', flush=True)
    print('done', len(files[:lim]), round(time.time() - t0), 's')
