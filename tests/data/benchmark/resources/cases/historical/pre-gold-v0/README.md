<a id="casos-históricos-anteriores-a-official-gold-v0"></a>
# Historical cases prior to Official Gold v0

These six resources are the base line found in `postTFM` / `b9003cf`. They were preserved without altering when `official-gold-v0` was introduced on 15 October of 2026.

They should not be included in factual acceptance metrics: they contain synthetic cases, overlapping versions, statements without sources and annotations whose temporary scope or semantic involvement needs to be reviewed. They remain useful for the reproduction of old campaigns and compatibility tests.

To validate them expressly:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests:api .venv/bin/python \
  -m evaluation.pipeline \
  --dataset tests/data/benchmark/resources/cases/historical/pre-gold-v0 \
  --validate-only
```
