# Judging task: do Japanese/Korean words and same-character Chinese words share meaning?

Each input line is: `ID<TAB>` a Japanese or Korean word with its numbered dictionary senses (English glosses), then `||`, then the Chinese word written with the same characters and its dictionary glosses (Mandarin, CC-CEDICT).

Judge from the glosses given (use your own knowledge only to read them correctly). Consider only the **main, everyday senses** of each word; ignore rare, archaic, slang or technical senses, and ignore nuances of register or part of speech (a noun "study" and a verb "to study" count as the same meaning).

Give one LABEL:
- `S` same: the main senses match on both sides.
- `C` Chinese broader: every main sense of the Japanese/Korean word is also a main sense of the Chinese word, and the Chinese word has further main senses.
- `T` target broader: every main sense of the Chinese word is also a sense of the Japanese/Korean word, and the Japanese/Korean word has further main senses.
- `O` overlapping: some main sense is shared, and each side has a main sense the other lacks.
- `D` different: no main sense is shared (a false friend), even if the meanings are related by metaphor or history.

And PRIMARY = `1` if the first (most basic) sense of the Japanese/Korean word is a sense of the Chinese word, else `0`.

Output exactly one line per input line, in the same order, nothing else:
`ID<TAB>LABEL<TAB>PRIMARY`

Examples (not in the data):
- Japanese 新聞 [しんぶん]: 1) newspaper || Chinese 新聞 [xin1 wen2]: news → `D	0`
- Japanese 図書館 [としょかん]: 1) library || Chinese 圖書館: library → `S	1`
- Korean 공부 (工夫, 명사): 1) study || Chinese 工夫 [gong1 fu5]: period of time; spare time; skill; labor; effort → `D	0`
- Japanese 見る [みる]: 1) to see; to look 2) to examine 3) to look after || Chinese 見 [jian4]: to see; to meet; to appear (to be sth); to interview → `O	1`
