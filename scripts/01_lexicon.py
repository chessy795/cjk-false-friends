"""Step 1. Build the Chinese-character homograph lexicon: Japanese (JMdict) and Korean (KRDict) words whose
characters also form a Chinese headword (CC-CEDICT, plus CC-Canto for the Cantonese reader).

Outputs (data/):
  zh_lex.json   form -> list of {trad, simp, py, gl[], proper}   (CC-CEDICT; keyed by traditional AND simplified form)
  yue_lex.json  traditional form -> list of {jy, gl[]}            (CC-CEDICT-style entries of CC-Canto with glosses)
  ja_items.jsonl  one row per Japanese kanji spelling (pure-kanji or kanji stem + okurigana)
  ko_items.jsonl  one row per KRDict Sino-Korean headword (Hangul + hanja)
Run: python -I -X utf8 scripts/01_lexicon.py
"""
import json, re, os, collections, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
SRC = {
    'cedict': 'inputs/cedict/cedict_1_0_ts_utf-8_mdbg.txt',
    'cccanto': 'inputs/cccanto/cccanto-webdist.txt',
    'jmdict': 'inputs/jmdict/jmdict-all-3.6.2.json',
    'krdict': 'inputs/krdict_hf/train.parquet',
    'unihan': 'inputs/unihan/',
}
HAN = r'\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff'
RE_HAN = re.compile(f'^[{HAN}]+$')
RE_OKURI = re.compile(f'^([{HAN}]+)([ぁ-ゖ]{{1,3}})$')  # kanji stem + at most 3 kana

# ---------- Unihan: Japanese shinjitai -> old (traditional) form; Japanese on'yomi ----------
old, onyomi, kunyomi, semvar = {}, collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
def cp(u): return chr(int(u[2:], 16))
for line in open(SRC['unihan'] + 'Unihan_Variants.txt', encoding='utf8'):
    if line.startswith('#') or not line.strip(): continue
    c, k, v = line.rstrip('\n').split('\t')
    if k == 'kJapaneseOldVariant': old[cp(c)] = cp(v.split()[0].split('<')[0])
    if k in ('kSemanticVariant', 'kZVariant', 'kTraditionalVariant'):
        for x in v.split(): semvar[cp(c)].add(cp(x.split('<')[0]))
def kata2hira(s): return ''.join(chr(ord(ch) - 0x60) if 0x30A1 <= ord(ch) <= 0x30F6 else ch for ch in s)
for line in open(SRC['unihan'] + 'Unihan_Readings.txt', encoding='utf8'):
    if line.startswith('#') or not line.strip(): continue
    c, k, v = line.rstrip('\n').split('\t')
    if k == 'kJapaneseOn': onyomi[cp(c)] |= {kata2hira(x) for x in v.split()}
    if k == 'kJapaneseKun': kunyomi[cp(c)] |= set(v.split())

# Unihan kJapaneseOn is romanized in some versions; detect and convert
_sample = next(iter(onyomi.values()))
ROMAJI = all(re.match(r'^[A-Za-z]+$', x) for x in _sample)
if ROMAJI:
    KANA = {}
    # minimal Hepburn->hiragana table for on'yomi syllables
    tbl = ('a あ i い u う e え o お ka か ki き ku く ke け ko こ ga が gi ぎ gu ぐ ge げ go ご sa さ shi し su す se せ so そ '
           'za ざ ji じ zu ず ze ぜ zo ぞ ta た chi ち tsu つ te て to と da だ de で do ど na な ni に nu ぬ ne ね no の '
           'ha は hi ひ fu ふ he へ ho ほ ba ば bi び bu ぶ be べ bo ぼ pa ぱ pi ぴ pu ぷ pe ぺ po ぽ ma ま mi み mu む me め mo も '
           'ya や yu ゆ yo よ ra ら ri り ru る re れ ro ろ wa わ n ん kya きゃ kyu きゅ kyo きょ gya ぎゃ gyu ぎゅ gyo ぎょ '
           'sha しゃ shu しゅ sho しょ ja じゃ ju じゅ jo じょ cha ちゃ chu ちゅ cho ちょ nya にゃ nyu にゅ nyo にょ hya ひゃ hyu ひゅ hyo ひょ '
           'bya びゃ byu びゅ byo びょ pya ぴゃ pyu ぴゅ pyo ぴょ mya みゃ myu みゅ myo みょ rya りゃ ryu りゅ ryo りょ').split()
    KANA = dict(zip(tbl[0::2], tbl[1::2]))
    def rom2kana(r):
        r = r.lower(); out = ''; i = 0
        while i < len(r):
            for L in (3, 2, 1):
                if r[i:i + L] in KANA: out += KANA[r[i:i + L]]; i += L; break
            else: return None
        return out
    onyomi = collections.defaultdict(set, {c: {k for k in (rom2kana(x) for x in v) if k} for c, v in onyomi.items()})

VOICE = dict(zip('かきくけこさしすせそたちつてとはひふへほ', 'がぎぐげござじずぜぞだぢづでどばびぶべぼ'))
def on_variants(r):
    out = {r}
    if r and r[0] in VOICE: out.add(VOICE[r[0]] + r[1:])
    if r and r[0] in 'はひふへほ': out.add('ぱぴぷぺぽ'['はひふへほ'.index(r[0])] + r[1:])
    if len(r) >= 2 and r[-1] in 'つちくき': out |= {x[:-1] + 'っ' for x in list(out)}
    return out
def is_onyomi(form, reading):
    """True if the kana reading splits into one on'yomi per character (rendaku, gemination allowed)."""
    chars = list(form)
    def rec(i, pos):
        if i == len(chars): return pos == len(reading)
        for r in onyomi.get(chars[i], ()):
            for v in on_variants(r):
                if reading.startswith(v, pos) and rec(i + 1, pos + len(v)): return True
        return False
    return rec(0, 0)

# ---------- CC-CEDICT ----------
RE_CE = re.compile(r'^(\S+) (\S+) \[([^\]]*)\] /(.*)/\s*$')
BAD_GL = re.compile(r'^(surname |(old |archaic |Japanese |also written |erhua )?variant of |see |CL:|abbr\. for |used in |pr\. )', re.I)
def clean_gl(gls):
    return [g for g in gls if g and not BAD_GL.match(g)]
zh = collections.defaultdict(list)
for line in open(SRC['cedict'], encoding='utf8'):
    if line.startswith('#'): continue
    m = RE_CE.match(line)
    if not m: continue
    tr, si, py, gl = m.groups()
    gls = gl.split('/')
    e = {'trad': tr, 'simp': si, 'py': py, 'gl': clean_gl(gls), 'raw': gls, 'proper': py[:1].isupper()}
    zh[tr].append(e)
    if si != tr: zh[si].append(e)

yue = collections.defaultdict(list)
RE_CC = re.compile(r'^(\S+) (\S+) \[([^\]]*)\] \{([^}]*)\} /(.*)/\s*$')
for line in open(SRC['cccanto'], encoding='utf8'):
    m = RE_CC.match(line)
    if not m: continue
    tr, si, py, jy, gl = m.groups()
    g = clean_gl(gl.split('/'))
    if g: yue[tr].append({'jy': jy, 'gl': g, 'simp': si})

def zh_lookup(forms_trad, form_ident):
    """Chinese entries for a word: first by the traditional (normalised) form, else by the identical glyph string."""
    for f in forms_trad:
        es = [e for e in zh.get(f, []) if e['trad'] == f]
        if es: return es, ('identical' if f == form_ident else 'normalised'), f
    es = zh.get(form_ident, [])
    if es: return es, 'identical', form_ident
    return [], None, None

RE_VAR = re.compile(r'variant of ([^\[|]+)(?:\|([^\[]+))?\[')
def follow_variant(e):
    """Entry whose only glosses are 'variant of X': borrow the glosses of X."""
    if e['gl']: return e
    for g in e['raw']:
        m = RE_VAR.search(g)
        if m:
            for f in (m.group(1), m.group(2)):
                for t in zh.get(f or '', []):
                    if t['gl'] and not t['proper']: return {**e, 'gl': t['gl'], 'via': f}
    return e
def zh_pack(es):
    """Gloss list for the judge: common-noun entries first; proper-name entries only if nothing else."""
    es = [follow_variant(e) for e in es]
    com = [e for e in es if not e['proper'] and e['gl']]
    use = com or [e for e in es if e['gl']]
    gl = []
    for e in use:
        for g in e['gl']:
            if g not in gl: gl.append(g)
    return gl, (not com and bool(use))

def pick(es):
    return next((e for e in es if not e['proper'] and (e['gl'] or follow_variant(e)['gl'])), es[0])

def to_trad_ja(s):
    s2 = []
    for i, ch in enumerate(s):
        if ch == '々' and s2: s2.append(s2[-1]); continue
        s2.append(old.get(ch, ch))
    return ''.join(s2)

# ---------- JMdict ----------
jm = json.load(open(SRC['jmdict'], encoding='utf8'))
ja = {}
SKIP_KTAG = {'rK', 'sK', 'iK', 'oK'}  # ateji spellings are kept and flagged
for w in jm['words']:
    senses = []
    for s in w['sense']:
        g = [x['text'] for x in s['gloss'] if x.get('lang', 'eng') == 'eng']
        if not g: continue
        senses.append({'gl': g, 'pos': s.get('partOfSpeech', []), 'misc': s.get('misc', []),
                       'applies': s.get('appliesToKanji', ['*'])})
    if not senses: continue
    kana = [k['text'] for k in w['kana']]
    common = any(k.get('common') for k in w['kanji']) or any(k.get('common') for k in w['kana'])
    for k in w['kanji']:
        if set(k.get('tags', [])) & SKIP_KTAG: continue
        f = k['text']
        if '々' in f and RE_HAN.match(f.replace('々', '')):
            pass
        elif RE_HAN.match(f):
            pass
        elif RE_OKURI.match(f):
            pass
        else:
            continue
        ss = [s for s in senses if '*' in s['applies'] or f in s['applies']]
        if not ss: continue
        rd = [r['text'] for r in w['kana'] if '*' in r.get('appliesToKanji', ['*']) or f in r.get('appliesToKanji', [])] or kana
        row = ja.setdefault(f, {'form': f, 'entries': [], 'ateji': False})
        row['ateji'] |= 'ateji' in k.get('tags', [])
        row['entries'].append({'id': w['id'], 'read': rd[:3], 'common': common,
                               'senses': [{'gl': s['gl'], 'pos': s['pos'], 'misc': s['misc']} for s in ss]})

n_ja = collections.Counter()
with open(os.path.join(D, 'ja_items.jsonl'), 'w', encoding='utf8') as out:
    for f, row in ja.items():
        m = RE_OKURI.match(f)
        stem = m.group(1) if m else f.replace('々', '') if False else f
        kind = 'okurigana' if m else 'kanji'
        han = m.group(1) if m else f
        trad = to_trad_ja(han)
        es, mt, zf = zh_lookup([trad], han if '々' not in han else trad)
        if not es: n_ja[kind + '_nozh'] += 1; out.write(json.dumps({'form': f, 'kind': kind, 'han': han, 'zh': None}, ensure_ascii=False) + '\n'); continue
        gl, proper_only = zh_pack(es)
        r0 = row['entries'][0]['read'][0] if row['entries'][0]['read'] else ''
        if row['ateji']:
            rtype = 'ateji'
        elif kind == 'kanji':
            rtype = 'on' if is_onyomi(han.replace('々', ''), kata2hira(r0)) else 'kun/mixed'
        else:
            rtype = 'kun/mixed'
        arch = all(any(t in ('arch', 'obs') for t in s['misc']) for e in row['entries'] for s in e['senses'])
        n_ja[kind] += 1
        out.write(json.dumps({'form': f, 'kind': kind, 'han': han, 'nchar': len(han), 'rtype': rtype, 'match': mt,
                              'zh_form': zf, 'zh_simp': pick(es)['simp'], 'zh_py': pick(es)['py'], 'zh_gl': gl, 'zh_proper_only': proper_only,
                              'yue_gl': [g for e in yue.get(trad, []) for g in e['gl']],
                              'ja_read': row['entries'][0]['read'][:2], 'ja_common': any(e['common'] for e in row['entries']),
                              'ja_archaic': arch,
                              # four-character idioms are left to the companion idioms paper (yoji tag or CC-CEDICT '(idiom)')
                              'idiom4': len(han) == 4 and (any('yoji' in s['misc'] for e in row['entries'] for s in e['senses']) or any('(idiom)' in g for g in gl)),
                              'ja_senses': [{'gl': s['gl'][:4], 'misc': s['misc']} for e in row['entries'] for s in e['senses']][:8]},
                             ensure_ascii=False) + '\n')
print('JA', dict(n_ja))

# ---------- KRDict (Korean Basic Dictionary, one row per sense) ----------
kd = pd.read_parquet(SRC['krdict'])
KEYS = ['표제어', '구분', '품사', '고유어 여부', '원어', '발음', '파생어', '어휘 등급', '의미 범주', '주제 및 상황 범주', '뜻풀이',
        '용례', '관련어', '전체 참고', '의미 참고', '문형', '활용', '영어 대역어', '영어 대역어 뜻풀이', '중국어 대역어', '중국어 대역어 뜻풀이',
        '일본어 대역어', '일본어 대역어 뜻풀이']
OTHER = ['몽골어', '베트남어', '타이어', '인도네시아어', '러시아어', '프랑스어', '스페인어', '아랍어']
allkeys = KEYS + [f'{l} 대역어' for l in OTHER] + [f'{l} 대역어 뜻풀이' for l in OTHER]
RE_K = re.compile('(?:^|, )(' + '|'.join(sorted(map(re.escape, allkeys), key=len, reverse=True)) + '): ')
def parse(t):
    parts = RE_K.split(t)
    d = {}
    for i in range(1, len(parts) - 1, 2): d.setdefault(parts[i], parts[i + 1].strip())
    return d
ko = collections.OrderedDict()
n_rows = 0
for t in kd.text:
    d = parse(t); n_rows += 1
    if d.get('구분') != '단어': continue
    hw = re.sub(r'\d+$', '', d.get('표제어', ''))
    key = (hw, d.get('원어', ''), d.get('품사', ''))
    row = ko.setdefault(key, {'hangul': hw, 'hanja': d.get('원어', ''), 'pos': d.get('품사', ''), 'origin': d.get('고유어 여부', ''),
                              'level': d.get('어휘 등급', ''), 'senses': []})
    row['senses'].append({'def': d.get('뜻풀이', ''), 'en': d.get('영어 대역어', ''), 'en_def': d.get('영어 대역어 뜻풀이', ''),
                          'zh_eq': d.get('중국어 대역어', ''), 'zh_def': d.get('중국어 대역어 뜻풀이', ''),
                          'ja_eq': d.get('일본어 대역어', '')})
n_ko = collections.Counter()
with open(os.path.join(D, 'ko_items.jsonl'), 'w', encoding='utf8') as out:
    for (hw, hj, pos), row in ko.items():
        hj2 = re.sub(r'[\s\-·]', '', hj)
        base = {'hangul': hw, 'hanja': hj2, 'pos': pos, 'origin': row['origin'], 'level': row['level']}
        if not hj2 or not RE_HAN.match(hj2) or len(hj2) != len(hw):
            n_ko['not_sino'] += 1
            out.write(json.dumps({**base, 'sino': False, 'zh': None}, ensure_ascii=False) + '\n'); continue
        es, mt, zf = zh_lookup([hj2], hj2)
        if not es:  # try Unihan semantic/Z variants character by character
            alt = ''.join(next(iter(sorted(semvar[c])), c) if c not in zh and semvar.get(c) else c for c in hj2)
            if alt != hj2: es, mt, zf = zh_lookup([alt], alt); mt = 'normalised' if es else None
        if not es:
            n_ko['sino_nozh'] += 1
            out.write(json.dumps({**base, 'sino': True, 'zh': None}, ensure_ascii=False) + '\n'); continue
        gl, proper_only = zh_pack(es)
        n_ko['sino_zh'] += 1
        out.write(json.dumps({**base, 'sino': True, 'match': mt, 'zh_form': zf, 'zh_simp': pick(es)['simp'], 'zh_py': pick(es)['py'],
                              'zh_gl': gl, 'zh_proper_only': proper_only, 'yue_gl': [g for e in yue.get(zf, []) for g in e['gl']],
                              'nchar': len(hj2), 'idiom4': len(hj2) == 4 and any('(idiom)' in g for g in gl),
                              'ko_senses': [{'en': s['en'], 'en_def': s['en_def'][:160]} for s in row['senses']][:8],
                              # held out from the judges: KRDict translators' Chinese and Japanese equivalents
                              'zh_eq': [s['zh_eq'] for s in row['senses']], 'ja_eq': [s['ja_eq'] for s in row['senses']]},
                             ensure_ascii=False) + '\n')
print('KO rows', n_rows, 'entries', len(ko), dict(n_ko))
json.dump({'onyomi_romaji_converted': ROMAJI}, open(os.path.join(D, 'lexicon_meta.json'), 'w'))
