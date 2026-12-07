"""Check every DOI in paper/draft.md References against Crossref and every
other URL with an HTTP request. Writes paper/refs_check.md."""
import re, json, sys, urllib.request, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
txt = (ROOT/'paper/draft.md').read_text(encoding='utf-8')
refs = txt.split('## References', 1)[1].strip().split('\n\n')
UA = {'User-Agent': 'ref-check/1.0 (research script)'}
def get(url, accept=None):
    h = dict(UA)
    if accept: h['Accept'] = accept
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30)
    return r.status, r.read()
out = ['# Reference check', '', '| Reference | Link | Result |', '|---|---|---|']
bad = 0
for ref in refs:
    ref = ref.strip()
    if not ref: continue
    head = ref[:60].replace('|', '/')
    m = re.search(r'https://doi\.org/(\S+)', ref)
    if m:
        doi = m.group(1).rstrip('.')
        try:
            _, b = get('https://api.crossref.org/works/' + urllib.parse.quote(doi))
            w = json.loads(b)['message']
            title = (w.get('title') or [''])[0]
            yr = (w.get('issued', {}).get('date-parts') or [[None]])[0][0]
            fam = [a.get('family', '') for a in w.get('author', [])]
            # crude match: first author family name and some title words
            first_ok = bool(fam) and fam[0].split()[-1].lower() in ref.lower()
            words = [x for x in re.findall(r'[A-Za-z]{5,}', title)][:4]
            title_ok = all(x.lower() in ref.lower() for x in words) if words else True
            res = f"Crossref OK: {fam[:3]} ({yr}) \"{title[:70]}\"; author {'match' if first_ok else 'CHECK'}, title {'match' if title_ok else 'CHECK'}"
            if not (first_ok and title_ok): bad += 1
        except Exception as e:
            try:  # non-Crossref DOI (DataCite, e.g. Zenodo)
                st, _ = get('https://doi.org/' + doi)
                res = f'DOI resolves (HTTP {st}), not in Crossref'
            except Exception as e2:
                res = f'FAIL {e2}'; bad += 1
        out.append(f'| {head} | doi:{doi} | {res} |')
    else:
        m = re.search(r'https?://\S+', ref)
        url = m.group(0).rstrip('.') if m else ''
        try:
            st, b = get(url)
            extra = ''
            if 'aclanthology' in url:
                t = re.search(rb'<title>(.*?)</title>', b, re.S)
                extra = ' ' + (t.group(1).decode('utf-8', 'replace')[:80] if t else '')
            res = f'HTTP {st}{extra}'
        except Exception as e:
            res = f'FAIL {e}'; bad += 1
        out.append(f'| {head} | {url} | {res} |')
out += ['', f'Items needing a look: {bad}']
(ROOT/'paper/refs_check.md').write_text('\n'.join(out)+'\n', encoding='utf-8')
print('\n'.join(out))
