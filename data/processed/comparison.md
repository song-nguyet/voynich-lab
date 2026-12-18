# Voynich Phase 1 comparison

Descriptive comparison against known-language controls, null models, page-block bootstrap and permutation tests. No decipherment claim is made.

## Known-language controls

Balanced sample: 10490 tokens per text (seed 1).

| Metric | arb | deu | heb | ita | lat | IT2a-n | RF1b-er | ZL3b-n | Control range | Transcription sides | Stable outside |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| n_types | 3729 | 3710 | 3137 | 3728 | 4099 | 3312 | 3374 | 3296 | 3137.0000–4099.0000 | IT2a-n=within, RF1b-er=within, ZL3b-n=within | no |
| n_glyphs | 58 | 45 | 42 | 52 | 62 | 23 | 26 | 27 | 42.0000–62.0000 | IT2a-n=below, RF1b-er=below, ZL3b-n=below | yes |
| entropy_glyph | 4.5170 | 4.2286 | 4.4466 | 4.1461 | 4.0277 | 3.8700 | 3.8744 | 3.8784 | 4.0277–4.5170 | IT2a-n=below, RF1b-er=below, ZL3b-n=below | yes |
| entropy_glyph_conditional | 3.7789 | 3.1289 | 3.8080 | 3.1155 | 3.1842 | 2.1228 | 2.1393 | 2.1146 | 3.1155–3.8080 | IT2a-n=below, RF1b-er=below, ZL3b-n=below | yes |
| entropy_word | 10.0209 | 9.9109 | 9.1372 | 9.4084 | 10.3093 | 10.0512 | 10.0710 | 9.9815 | 9.1372–10.3093 | IT2a-n=within, RF1b-er=within, ZL3b-n=within | no |
| index_of_coincidence | 0.0653 | 0.0703 | 0.0580 | 0.0719 | 0.0734 | 0.0767 | 0.0767 | 0.0770 | 0.0580–0.0734 | IT2a-n=above, RF1b-er=above, ZL3b-n=above | yes |
| zipf_slope | -0.6994 | -0.6972 | -0.7368 | -0.6269 | -0.6735 | -0.8069 | -0.7961 | -0.8024 | -0.7368–-0.6269 | IT2a-n=below, RF1b-er=below, ZL3b-n=below | yes |
| mean_word_length | 4.1540 | 5.6369 | 3.3336 | 4.7282 | 5.3827 | 5.0522 | 5.0370 | 4.9990 | 3.3336–5.6369 | IT2a-n=within, RF1b-er=within, ZL3b-n=within | no |

### Effect size vs controls

| Metric | Transcription | Value | Side | Cohen's d |
| --- | --- | --- | --- | --- |
| n_types | IT2a-n | 3312.0000 | within | -1.0685 |
| n_types | RF1b-er | 3374.0000 | within | -0.8888 |
| n_types | ZL3b-n | 3296.0000 | within | -1.1149 |
| n_glyphs | IT2a-n | 23.0000 | below | -3.4131 |
| n_glyphs | RF1b-er | 26.0000 | below | -3.0576 |
| n_glyphs | ZL3b-n | 27.0000 | below | -2.9391 |
| entropy_glyph | IT2a-n | 3.8700 | below | -1.9682 |
| entropy_glyph | RF1b-er | 3.8744 | below | -1.9467 |
| entropy_glyph | ZL3b-n | 3.8784 | below | -1.9270 |
| entropy_glyph_conditional | IT2a-n | 2.1228 | below | -3.5823 |
| entropy_glyph_conditional | RF1b-er | 2.1393 | below | -3.5363 |
| entropy_glyph_conditional | ZL3b-n | 2.1146 | below | -3.6051 |
| entropy_word | IT2a-n | 10.0512 | within | 0.6181 |
| entropy_word | RF1b-er | 10.0710 | within | 0.6596 |
| entropy_word | ZL3b-n | 9.9815 | within | 0.4714 |
| index_of_coincidence | IT2a-n | 0.0767 | above | 1.4280 |
| index_of_coincidence | RF1b-er | 0.0767 | above | 1.4145 |
| index_of_coincidence | ZL3b-n | 0.0770 | above | 1.4710 |
| zipf_slope | IT2a-n | -0.8069 | below | -2.9722 |
| zipf_slope | RF1b-er | -0.7961 | below | -2.7035 |
| zipf_slope | ZL3b-n | -0.8024 | below | -2.8588 |
| mean_word_length | IT2a-n | 5.0522 | within | 0.4334 |
| mean_word_length | RF1b-er | 5.0370 | within | 0.4171 |
| mean_word_length | ZL3b-n | 4.9990 | within | 0.3765 |

### Distribution divergence vs controls

| Control | Word-length JS | Word-length KL | Glyph JS | Glyph KL |
| --- | --- | --- | --- | --- |
| arb | 0.0579 | 0.2229 | 0.9993 | 35.9681 |
| deu | 0.1337 | 0.5192 | 0.2206 | 1.3330 |
| heb | 0.1361 | 0.5469 | 1.0000 | 41.1127 |
| ita | 0.1581 | 0.6074 | 0.1934 | 1.3313 |
| lat | 0.0881 | 0.3408 | 0.2368 | 1.7330 |

Glyph divergence is confounded by different script inventories and is reported descriptively only.

## Null models

Seeds: 1–20 (20 seeds).

| Model | Metric | Baseline | Null mean | Null sd | z / Cohen's d | Outside range |
| --- | --- | --- | --- | --- | --- | --- |
| bigram_markov | n_types | 8332.0000 | 6043.3000 | 46.2955 | 49.4368 | yes |
| bigram_markov | n_glyphs | 28.0000 | 27.7000 | 0.4702 | 0.6381 | no |
| bigram_markov | entropy_glyph | 3.8818 | 3.8821 | 0.0017 | -0.1777 | no |
| bigram_markov | entropy_glyph_conditional | 2.1305 | 2.1301 | 0.0045 | 0.0896 | no |
| bigram_markov | entropy_word | 10.4389 | 10.2645 | 0.0170 | 10.2615 | yes |
| bigram_markov | index_of_coincidence | 0.0767 | 0.0767 | 0.0001 | 0.1118 | no |
| bigram_markov | zipf_slope | -0.9000 | -1.0136 | 0.0032 | 35.0218 | yes |
| bigram_markov | mean_word_length | 4.9901 | 4.9879 | 0.0107 | 0.2038 | no |
| grille_generate | n_types | 8332.0000 | 264.9000 | 4.3758 | 1843.5838 | yes |
| grille_generate | n_glyphs | 28.0000 | 27.4500 | 0.6048 | 0.9094 | no |
| grille_generate | entropy_glyph | 3.8818 | 3.8520 | 0.0032 | 9.3128 | yes |
| grille_generate | entropy_glyph_conditional | 2.1305 | 2.1433 | 0.0119 | -1.0810 | no |
| grille_generate | entropy_word | 10.4389 | 5.7886 | 0.0084 | 555.6441 | yes |
| grille_generate | index_of_coincidence | 0.0767 | 0.0792 | 0.0003 | -9.8651 | yes |
| grille_generate | zipf_slope | -0.9000 | -2.2353 | 0.0194 | 68.8525 | yes |
| grille_generate | mean_word_length | 4.9901 | 1.4818 | 0.0033 | 1059.0335 | yes |
| self_citation | n_types | 8332.0000 | 9131.5000 | 86.9837 | -9.1914 | yes |
| self_citation | n_glyphs | 28.0000 | 28.0000 | 0.0000 | — | no |
| self_citation | entropy_glyph | 3.8818 | 4.1502 | 0.0030 | -90.9101 | yes |
| self_citation | entropy_glyph_conditional | 2.1305 | 2.9542 | 0.0092 | -89.7414 | yes |
| self_citation | entropy_word | 10.4389 | 11.7884 | 0.0263 | -51.4054 | yes |
| self_citation | index_of_coincidence | 0.0767 | 0.0677 | 0.0001 | 61.2680 | yes |
| self_citation | zipf_slope | -0.9000 | -0.8444 | 0.0044 | -12.7114 | yes |
| self_citation | mean_word_length | 4.9901 | 4.9846 | 0.0231 | 0.2389 | no |
| shuffle_glyphs_within_words | n_types | 8332.0000 | 23738.9000 | 25.3666 | -607.3701 | yes |
| shuffle_glyphs_within_words | n_glyphs | 28.0000 | 28.0000 | 0.0000 | — | no |
| shuffle_glyphs_within_words | entropy_glyph | 3.8818 | 3.8818 | 2.232e-16 | — | no |
| shuffle_glyphs_within_words | entropy_glyph_conditional | 2.1305 | 3.5904 | 0.0021 | -699.9707 | yes |
| shuffle_glyphs_within_words | entropy_word | 10.4389 | 13.5343 | 0.0023 | -1374.5121 | yes |
| shuffle_glyphs_within_words | index_of_coincidence | 0.0767 | 0.0767 | 0.0000 | — | no |
| shuffle_glyphs_within_words | zipf_slope | -0.9000 | -0.4478 | 0.0009 | -512.4789 | yes |
| shuffle_glyphs_within_words | mean_word_length | 4.9901 | 4.9901 | 0.0000 | — | no |
| shuffle_words | n_types | 8332.0000 | 8332.0000 | 0.0000 | — | no |
| shuffle_words | n_glyphs | 28.0000 | 28.0000 | 0.0000 | — | no |
| shuffle_words | entropy_glyph | 3.8818 | 3.8818 | 2.979e-16 | — | no |
| shuffle_words | entropy_glyph_conditional | 2.1305 | 2.1305 | 8.678e-16 | — | no |
| shuffle_words | entropy_word | 10.4389 | 10.4389 | 8.374e-15 | — | no |
| shuffle_words | index_of_coincidence | 0.0767 | 0.0767 | 0.0000 | — | no |
| shuffle_words | zipf_slope | -0.9000 | -0.9000 | 0.0000 | — | no |
| shuffle_words | mean_word_length | 4.9901 | 4.9901 | 0.0000 | — | no |
| unigram_random | n_types | 8332.0000 | 6033.0500 | 24.3883 | 94.2646 | yes |
| unigram_random | n_glyphs | 28.0000 | 27.6000 | 0.5026 | 0.7958 | no |
| unigram_random | entropy_glyph | 3.8818 | 3.8814 | 0.0014 | 0.2646 | no |
| unigram_random | entropy_glyph_conditional | 2.1305 | 2.1295 | 0.0035 | 0.3007 | no |
| unigram_random | entropy_word | 10.4389 | 10.2595 | 0.0123 | 14.5896 | yes |
| unigram_random | index_of_coincidence | 0.0767 | 0.0767 | 0.0001 | -0.0133 | no |
| unigram_random | zipf_slope | -0.9000 | -1.0149 | 0.0034 | 33.6207 | yes |
| unigram_random | mean_word_length | 4.9901 | 4.9860 | 0.0090 | 0.4578 | no |

### Word-length JS divergence from baseline

| Model | Mean | SD | Min | Max |
| --- | --- | --- | --- | --- |
| bigram_markov | 7.291e-05 | 2.620e-05 | 2.786e-05 | 0.0002 |
| grille_generate | 0.7609 | 0.0001 | 0.7607 | 0.7612 |
| self_citation | 0.0003 | 0.0001 | 0.0001 | 0.0006 |
| shuffle_glyphs_within_words | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| shuffle_words | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| unigram_random | 6.663e-05 | 2.404e-05 | 2.607e-05 | 0.0001 |

## Bootstrap 95% confidence intervals

Page-block bootstrap: 1000 replicates, seed 1, 227 pages. Method: bias-shifted page-block percentile bootstrap. Vocabulary-richness metrics are biased downward when page resampling omits rare types, so intervals are shifted by the bootstrap bias; raw percentile bounds are included.

| Metric | Estimate | 95% CI | Raw percentile | Bootstrap mean | Bias | Bootstrap sd |
| --- | --- | --- | --- | --- | --- | --- |
| n_types | 8332.0000 | 7896.7970–8767.0970 | 5590.0000–6460.3000 | 6025.2030 | -2306.7970 | 226.5213 |
| n_glyphs | 28.0000 | 26.4990–28.4990 | 26.0000–28.0000 | 27.5010 | -0.4990 | 0.7339 |
| entropy_glyph | 3.8818 | 3.8723–3.8912 | 3.8715–3.8904 | 3.8809 | -0.0008 | 0.0048 |
| entropy_glyph_conditional | 2.1305 | 2.0946–2.1668 | 2.0916–2.1638 | 2.1275 | -0.0030 | 0.0186 |
| entropy_word | 10.4389 | 10.3258–10.5484 | 10.1432–10.3658 | 10.2563 | -0.1826 | 0.0549 |
| index_of_coincidence | 0.0767 | 0.0760–0.0774 | 0.0760–0.0775 | 0.0767 | 5.530e-05 | 0.0004 |
| zipf_slope | -0.9000 | -0.9267–-0.8747 | -1.0405–-0.9885 | -1.0138 | -0.1138 | 0.0136 |
| mean_word_length | 4.9901 | 4.9341–5.0439 | 4.9335–5.0433 | 4.9895 | -0.0006 | 0.0282 |

## Permutation tests

| Test | n_a | n_b | Observed diff | Cohen's d | p | q (BH) | n_perm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| currier_A_vs_B_word_length | 11620 | 24070 | -0.2653 | -0.1474 | 9.999e-05 | 9.999e-05 | 10000 |
| hand_3_vs_2_word_length | 12102 | 11302 | 0.2597 | 0.1459 | 9.999e-05 | 9.999e-05 | 10000 |
| line_initial_vs_medial_word_length | 5385 | 33641 | 0.5475 | 0.3008 | 9.999e-05 | 9.999e-05 | 10000 |
| section_herbal_vs_biological_word_length | 11588 | 6387 | -0.2314 | -0.1307 | 9.999e-05 | 9.999e-05 | 10000 |

## Feature stability summary

Rule: distinct = all transcriptions outside the control range on the same side AND the baseline outside the null range for at least half of the null models (descriptive only).

| Metric | Controls | Null outside | Outside models | Unstable models | Verdict |
| --- | --- | --- | --- | --- | --- |
| n_types | within_controls | 5/6 | bigram_markov, grille_generate, self_citation, shuffle_glyphs_within_words, unigram_random | — | mixed |
| n_glyphs | stable_below | 0/6 | — | — | distinct_vs_controls_only |
| entropy_glyph | stable_below | 2/6 | grille_generate, self_citation | — | distinct_vs_controls_only |
| entropy_glyph_conditional | stable_below | 2/6 | self_citation, shuffle_glyphs_within_words | — | distinct_vs_controls_only |
| entropy_word | within_controls | 5/6 | bigram_markov, grille_generate, self_citation, shuffle_glyphs_within_words, unigram_random | — | mixed |
| index_of_coincidence | stable_above | 2/6 | grille_generate, self_citation | — | distinct_vs_controls_only |
| zipf_slope | stable_below | 5/6 | bigram_markov, grille_generate, self_citation, shuffle_glyphs_within_words, unigram_random | — | distinct |
| mean_word_length | within_controls | 1/6 | grille_generate | — | mixed |

Caveats: null generators are approximations; control corpora use different scripts and licenses; transcriptions disagree on unstable loci; statistical separation is not meaning or decipherment.
