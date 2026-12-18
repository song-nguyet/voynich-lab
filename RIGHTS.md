# Rights and attribution

## Manuscript images

- Beinecke Rare Book & Manuscript Library, Yale University, MS 408.
- Yale IIIF manifest: <https://collections.library.yale.edu/manifests/2002046>
  (HTTP 403 from this environment; recorded as an error in the manifest).
- Wikimedia Commons `File:Voynich_Manuscript.pdf` is marked public domain.
  The Commons file page and its metadata are the attribution record. The
  frozen PDF is 56,222,755 bytes and 209 pages.
- Raw images are stored outside git; only URLs, hashes, and notes are tracked.

## Transcriptions

- ZL3b (EVA), IT2a, RF1b-er, CD2a, GC2a: René Zandbergen and contributors,
  <https://www.voynich.nu/data/>. Consult each file header and the site for
  authorship and version terms. They are not relicensed by this project.
- Raw transcription files are stored in gitignored `data/raw/transcriptions/`
  and are not redistributed by this repository.

## Known-language control corpora

These Universal Dependencies treebanks are used only as statistical controls.
Raw files live in gitignored `data/raw/controls/` and are not redistributed
in this repository. Each source is pinned to an upstream commit recorded in
`data/sources.json` and hashed in `data/manifest.json`.

- **Latin (`lat`)**: `UD_Latin-PROIEL`, commit
  `56e6e8c8f6b1c6388dba17c807a9da19f6141b23`, CC BY-NC-SA 4.0.
  Attribution: Universal Dependencies UD_Latin-PROIEL treebank contributors
  (PROIEL project), <https://github.com/UniversalDependencies/UD_Latin-PROIEL>.
- **Italian (`ita`)**: `UD_Italian-ISDT`, commit
  `155bd688b87b02a0df4dfc36908546a3cf274688`, CC BY-NC-SA 3.0.
  Attribution: Universal Dependencies UD_Italian-ISDT treebank contributors
  (ISDT / Italian National Corpus),
  <https://github.com/UniversalDependencies/UD_Italian-ISDT>.
- **German (`deu`)**: `UD_German-GSD`, commit
  `f223fbc336bcbf445ccc3a9c05d5833023cb6148`, CC BY-SA 4.0.
  Attribution: Universal Dependencies UD_German-GSD treebank contributors,
  <https://github.com/UniversalDependencies/UD_German-GSD>.
- **Hebrew (`heb`)**: `UD_Hebrew-HTB`, commit
  `9c6125f816a5f94e9db7f7e700197b1362e300d0`, CC BY-NC-SA 4.0.
  Attribution: Universal Dependencies UD_Hebrew-HTB treebank contributors,
  <https://github.com/UniversalDependencies/UD_Hebrew-HTB>.
- **Arabic (`arb`)**: `UD_Arabic-PADT`, commit
  `30c8a6fc7f16adee5b2986632d3786b56aef2e6c`, CC BY-NC-SA 3.0.
  Attribution: Universal Dependencies UD_Arabic-PADT treebank contributors
  (Prague Arabic Dependency Treebank),
  <https://github.com/UniversalDependencies/UD_Arabic-PADT>.

The non-commercial (NC) and share-alike terms apply to the upstream corpora.
Derived aggregate statistics in this repository are reported for research
and do not relicense the upstream data.

## Papers and bibliography

- Bibliographic metadata and links only. Copyrighted PDFs are not committed.

## Project code and text

- Code: MIT.
- Text, figures, and reports: CC BY 4.0, unless a source says otherwise.
