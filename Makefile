.PHONY: test fetch phase1 clean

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

clean:
	rm -rf data/processed reports/figures
