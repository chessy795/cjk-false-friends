# How much of spoken Japanese and Korean can a Chinese reader guess from the characters? Homograph meanings weighted by speech

Code and derived data for the preprint *How much of spoken Japanese and Korean can a Chinese reader guess from the characters? Homograph meanings weighted by speech* (Peter Pang, 2026).

**Links**
- Preprint (PsyArXiv): DOI to be added
- Archived release (Zenodo): https://doi.org/10.5281/zenodo.24922265
- Hugging Face dataset: https://huggingface.co/datasets/chessy795/cjk-false-friends
- Author: Peter Pang, Independent Researcher, Hong Kong, ORCID [0009-0006-5503-0604](https://orcid.org/0009-0006-5503-0604)

## Contents
- `scripts/` analysis code (01-11); `run_all.ps1` reruns every step that needs no model.
- `data/` derived lexicon (`*_items.jsonl`: dictionary strings and match fields) and whole-corpus spoken counts (`*_freq.json`).
- `out/counts/` per-shard spoken counts (token -> count, one file per caption shard), used by the bootstrap. Counts only: no caption or subtitle text.
- `judge/` judge prompt, items, batches as shown to the judges, and every raw label file (Haiku 5.5: `haiku_n` primary, `haiku` first-wrapper sensitivity, repeats; Gemini 4 Hydrogen High: `gemini_h`).
- `out/` final labels with provenance (`labels_*.csv`), spoken false-friend lists, and the result reports S1-S4 (`AGREEMENT.md`, `RESULTS.md`, `EXTRA.md`, `EXTERNAL.md`); `paper/fig/` figures.

Steps 05 and 06 rerun from the released files alone (`data/`, `judge/`, `out/counts/`) and reproduce every output file byte for byte. Step 07 also needs `Unihan_Variants.txt` in `inputs/unihan/`, and step 08 needs JKVC 3.0 in `data/ext/`. Steps 01-03 need the dictionaries and captions listed below.

## Rerun everything
```
python -I -X utf8 scripts/01_lexicon.py         # lexicon: JMdict / KRDict words with a same-character CC-CEDICT headword (~30 s)
python -I -X utf8 scripts/02_spoken.py ja       # spoken counts, YODAS ja000 (~20 s, 4 processes)
python -I -X utf8 scripts/02_spoken.py ko       # spoken counts, YODAS ko000 (~4 min, 4 processes)
python -I -X utf8 scripts/02_spoken.py ja_os    # film/TV subtitle counts (OpenSubtitles), second weighting
python -I -X utf8 scripts/02_spoken.py ko_os
python -I -X utf8 scripts/03_join.py            # token mass of homographs
# --- judge inputs (history; outputs are fixed and released, do not rerun) ---
#   04_batches.py      judge items + gloss-grounded batches (seed 20261207)
#   04c_patch.py       lexicon fix after labelling began: same ids, 50 dropped, 76 re-labelled (redo)
#   04b_extra_batches  bare (forms only, ablation) and canto (Cantonese senses added)
#   04d_fullgloss.py   items whose Chinese glosses were cut at 8, shown again in full
#   judges: Claude Haiku 5.5 -> judge/haiku_n (primary, neutral wrapper), judge/haiku (first run, sensitivity);
#           Gemini 4 Hydrogen High (Antigravity) -> judge/gemini_h; extra batches in judge/*_extra
python -I -X utf8 scripts/05_labels.py          # agreement, final labels with provenance -> out/labels_*.csv, out/AGREEMENT.md
python -I -X utf8 scripts/06_coverage.py        # coverage, bounds, bootstrap, figures -> out/RESULTS.md, paper/fig/
python -I -X utf8 scripts/07_extra.py           # subtitle weights, Cantonese, bare-word ablation, wrapper check -> out/EXTRA.md
python -I -X utf8 scripts/08_external.py        # JKVC 3.0 and StingrayBench validation -> out/EXTERNAL.md
```
`run_all.ps1` runs every step that needs no model (01-03, 05-08). No classifier or other model fills unlabelled words: every reported share rests on the two judges' labels.

## Inputs (not redistributed in this folder; paths set at the top of each script, relative to an `inputs/` folder you create)
- JMdict 3.6.2 (EDRDG, CC BY-SA 4.0), jmdict-simplified JSON.
- CC-CEDICT (MDBG, CC BY-SA 4.0); CC-Canto 2017-02-02 (Pleco, CC BY-SA 3.0).
- Korean Basic Dictionary 한국어기초사전 (National Institute of Korean Language, CC BY-SA 2.0 KR), Hugging Face dump `hac541309/basic_korean_dict`.
- Unicode Han Database (Unihan), Unicode 18.0 (Unicode License v3).
- YODAS manual-caption subsets ja000 and ko000 (Li et al., 2023; CC BY 3.0) and OpenSubtitles ja/ko monolingual text (Lison & Tiedemann, 2016). Only counts are kept; no caption or subtitle text is stored or released.
- Validation only, not redistributed: JKVC 3.0 (Matsushita et al., 2025; `data/ext/JKVC_ver3_0.xlsx`, from tatsumatsushita.com) and StingrayBench zh-ja (Cahyawijaya et al., 2025; CC BY-SA 4.0).

## Licence
Code: MIT (`LICENSE`). Derived lexicon, labels and counts: CC BY-SA 4.0 (`LICENSE-DATA.md`, which lists the source attributions).
