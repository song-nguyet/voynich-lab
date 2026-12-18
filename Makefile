.PHONY: test fetch phase1 clean

test:
	python3 -m unittest discover -s tests -v

fetch:
	python3 -m scripts.fetch --sources data/sources.json --raw-dir data/raw --manifest data/manifest.json

phase1:
	python3 -m scripts.pipeline \
		--primary data/raw/transcriptions/ZL3b-n.txt \
		--replication data/raw/transcriptions/IT2a-n.txt \
		--replication data/raw/transcriptions/RF1b-er.txt \
		--out data/processed

clean:
	rm -rf data/processed reports/figures
