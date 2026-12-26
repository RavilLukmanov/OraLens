# Reproduce the OraLens benchmark

Use Python 3.9+ and Node.js 22+ from the repository root. No database or credentials are required.

```sh
python3 benchmarks/public.py --export cases.jsonl
python3 -m benchmarks.review
```

The first command checks the corpus, compares the engines and creates a new UTF-8 JSON Lines file. Omit the export option for a read-only run. Each row has an id, a synthetic SQL string and the expected Python rule codes. The exporter never takes an input file. Delete or rename a prior export before repeating.

The [generator](../core/corpus.py) creates 500 positive cases and 500 paired controls. Python uses [synthetic column metadata](../core/columns.csv) for the 35-rule reference run. For parity both engines run without a catalog and compare only 25 shared codes, including repeated findings and one-based Unicode code-point coordinates. A positive catalog test need not be positive in the browser.

On the December 26 review, 1,000 unique statements matched their expected code lists. There were no shared-code or coordinate mismatches after the fixes. These are curated regression cases. They cannot establish accuracy on unseen SQL or production performance. The second command measures local processing of repeated synthetic statements, excluding browser rendering and transport.

To report a discrepancy, include the case id, revision, Python and Node versions, and the expected and observed codes or positions. Use synthetic data only.
