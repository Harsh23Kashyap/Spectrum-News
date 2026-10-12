# GroundNews loader record isolation: 20 paired offline runs

Base: 1dc6af3becfd778a150496e4a8cb0234bbb47c2b (current main). One valid-JSON but non-object row or a malformed rating shape aborts _load_dataset and returns {}, discarding valid outlets before and after it. Validate record/outlet shapes and leave malformed ratings unrated instead of discarding the whole dataset.

Each row uses two fresh processes executing the actual loader module with temporary JSONL files. Six inserted records cover array, null, scalar, non-string outlet, malformed rating shapes, and malformed JSON. Valid Reuters and BBC neighbors must survive every case. Existing malformed-JSON recovery stays intact. Two tests pass, including six subcases and explicit unrated-field assertions. No network, model or deployed badge-quality claim.

Reproduce: python3 -m unittest discover -s tests -p test_groundnews_records.py -v; python3 tests/prove_groundnews_records.py.

| Run | Before neighbor-preservation cases | After neighbor-preservation cases |
| --- | --- | --- |
| 1 | 1/6 | 6/6 |
| 2 | 1/6 | 6/6 |
| 3 | 1/6 | 6/6 |
| 4 | 1/6 | 6/6 |
| 5 | 1/6 | 6/6 |
| 6 | 1/6 | 6/6 |
| 7 | 1/6 | 6/6 |
| 8 | 1/6 | 6/6 |
| 9 | 1/6 | 6/6 |
| 10 | 1/6 | 6/6 |
| 11 | 1/6 | 6/6 |
| 12 | 1/6 | 6/6 |
| 13 | 1/6 | 6/6 |
| 14 | 1/6 | 6/6 |
| 15 | 1/6 | 6/6 |
| 16 | 1/6 | 6/6 |
| 17 | 1/6 | 6/6 |
| 18 | 1/6 | 6/6 |
| 19 | 1/6 | 6/6 |
| 20 | 1/6 | 6/6 |
