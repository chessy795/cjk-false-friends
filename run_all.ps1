# Reruns every step that needs no model judge. Model labels in judge/haiku, judge/gemini_h, judge/*_extra and judge/haiku_retest are inputs.
# Steps 04/04b/04c built the judge batches and are not rerun (their outputs, judge/items.jsonl and judge/batches*, are fixed inputs).
# 08 needs data/ext/JKVC_ver3_0.xlsx and the StingrayBench csv files (validation only, not redistributed; see README).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
foreach ($s in @('01_lexicon.py', '02_spoken.py ja', '02_spoken.py ko', '02_spoken.py ja_os', '02_spoken.py ko_os', '03_join.py',
                 '05_labels.py', '06_coverage.py', '07_extra.py', '08_external.py')) {
    Write-Host "== $s"
    $parts = $s.Split(' ')
    python -I -X utf8 ("scripts/" + $parts[0]) @($parts | Select-Object -Skip 1)
    if ($LASTEXITCODE -ne 0) { throw "failed: $s" }
}
