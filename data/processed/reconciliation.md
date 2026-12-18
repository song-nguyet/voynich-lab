# Transcription reconciliation

Token-level comparison of the primary transcription against each replication. Unstable loci mark disagreement in token identity or word boundaries; they are flags for sensitivity checks, not proof that either reading is wrong.

| Replication | Loci | Stable | Unstable | Missing | Extra | Boundary-only | Edit distance | Exact match |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IT2a-n | 5386 | 2488 | 2898 | 171 | 1 | 704 | 0.1701 | 0.8299 |
| RF1b-er | 5385 | 2869 | 2516 | 0 | 0 | 733 | 0.1382 | 0.8618 |

`missing` = primary loci absent from the replication; `extra` = replication loci absent from the primary; `boundary-only` = same concatenated glyph string but different word boundaries; edit distance is normalized token-level Levenshtein distance.
