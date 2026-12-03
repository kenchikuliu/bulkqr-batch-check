# BulkQR Batch Check

Check that every CSV row has the expected PNG filename and QR payload in a BulkQR export. The checker reads files locally and never opens the encoded URLs.

Useful when a batch looks complete but you need to confirm that no row, filename or URL query parameter was lost. It checks every valid row, including rows whose names become identical after filename cleanup.

## Quick start

Requires Python 3.10+, Node.js 18+ and Pillow. Intended for macOS and Linux; the deadline guard uses POSIX signals. The release package was checked on macOS with Python 3.13.3, Pillow 12.1.1 and Node.js 23.11.0.

Install Pillow yourself if needed; the checker never installs dependencies:

```sh
python3 -m pip install -r requirements.txt
```

Run the included three-row synthetic fixture:

```sh
mkdir -p .private-reports
python3 check_batch.py --csv examples/input.csv --zip examples/synthetic-output.zip --report .private-reports/example-check.json
```

Expected: exit 0, `pass: true`, three expected rows and three matches. Reports must use a new path; an existing report is never overwritten.

## Check your batch

Keep the CSV used for the export and select the same text and name columns:

```sh
python3 check_batch.py --csv input.csv --zip output.zip --report .private-reports/batch-check.json
```

For different column names:

```sh
python3 check_batch.py --csv input.csv --zip output.zip --text-column URL --name-column Label --report .private-reports/custom-columns.json
```

The CSV must use UTF-8, with a unique header row and non-empty names for valid records. BOM, quoted commas and quoted line breaks are supported. Empty text rows are skipped; numbering follows the remaining rows. Each ZIP image must match `row_number_cleaned_name_qr.png`. The filename convention was checked against BulkQR's QR-PNG export on 2026-12-03; other exporters or future conventions need separate review.

## Results

| Exit | Meaning |
| --- | --- |
| 0 | Every expected filename and decoded payload matches; no extra files |
| 1 | Missing/extra files, invalid PNGs, undecodable QR images or payload differences |
| 2 | The check cannot complete: ambiguous input, corrupt/unsupported archive, size limit, missing dependency or timeout |

The report lists row statuses, image dimensions and hashes. Source values and filenames are omitted by default. If you need them for local diagnosis, add `--include-values`; that changes the report, not the terminal summary. Reports are created with mode 0600. Keep them in the ignored `.private-reports/` directory.

The checker reads ZIP members in memory without extracting them, checks CRC, rejects duplicate names and path entries, and compares complete decoded strings. It does not follow redirects or remove query parameters.

## Scope and limits

Supported output: QR-only PNG ZIP files and their original CSV column mapping. PDF, XLSX, Code128 and mixed-mode exports are outside this version's scope.

This verifies digital row/file/payload correspondence. Paper layout, physical scanning, account access, payment and customer adoption require their own evidence. The included fixture uses three `example.com` targets from saved synthetic records; it is not a customer batch or a fresh account export.

Limits: 5,000 valid rows; CSV 8 MiB; ZIP 128 MiB; one member 8 MiB; total uncompressed data 256 MiB; one image 4,000,000 pixels; total processing 120 seconds.

## Origin and license

Created for the [BulkQR spreadsheet-to-QR workflow](https://bulkqrcodegenerator.art/bulk-qr-code-generator-from-excel). This repository is maintained by the product's owner; it has no account requirement or upload endpoint.

Original checker code, decoder wrapper and documentation: MIT, in [LICENSE](LICENSE). The unmodified jsQR 1.4.0 component is Apache-2.0, in [vendor/jsQR-LICENSE](vendor/jsQR-LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [PROVENANCE.md](PROVENANCE.md).

[中文说明](README.zh-CN.md)
