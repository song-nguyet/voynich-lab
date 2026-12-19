.PHONY: test fetch phase1 phase2 report reproduce clean

test:
	python3 -m unittest discover -s tests -v

fetch:
	# --allow-fail keeps recorded HTTP 403 (Yale IIIF) as status=error while
	# still enforcing hash checks on every source that downloads.
	python3 -m scripts.fetch --sources data/sources.json --raw-dir data/raw --manifest data/manifest.json --allow-fail

phase1:
	python3 -m scripts.pipeline \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--control lat=data/raw/controls/la_proiel-ud-test.conllu \
		--control ita=data/raw/controls/it_isdt-ud-dev.conllu \
		--control deu=data/raw/controls/de_gsd-ud-dev.conllu \
		--control heb=data/raw/controls/he_htb-ud-test.conllu \
		--control arb=data/raw/controls/ar_padt-ud-test.conllu \
		--out data/processed

phase2:
	python3 -m scripts.phase2 \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--control lat=data/raw/controls/la_proiel-ud-test.conllu \
		--control ita=data/raw/controls/it_isdt-ud-dev.conllu \
		--control deu=data/raw/controls/de_gsd-ud-dev.conllu \
		--control heb=data/raw/controls/he_htb-ud-test.conllu \
		--control arb=data/raw/controls/ar_padt-ud-test.conllu \
		--phase1-dir data/processed \
		--out data/processed/phase2 \
		--hypotheses-file HYPOTHESES.md \
		--ledger LEDGER.md \
		--figure reports/figures/hypotheses.svg \
		--repo-root .

report:
	python3 -m scripts.final_report \
		--phase1-dir data/processed \
		--phase2-dir data/processed/phase2 \
		--manifest data/manifest.json \
		--out reports/final.md

reproduce:
	$(MAKE) fetch
	$(MAKE) phase1
	$(MAKE) phase2
	$(MAKE) report

clean:
	rm -rf data/processed reports/figures reports/final.md LEDGER.md
