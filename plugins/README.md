# Store Organizer plugin catalogue

The application checks the [GitHub index](https://raw.githubusercontent.com/desalvo/store-organizer/main/plugins/catalog.json) from Admin → Plugin once an hour on access or on request. The checked-in copy is also shipped in the container. A package is a UTF-8 JSON file. The database stores installed definitions and switches. Never include credentials or site data in a package.

## Publish an API 1 report

1. Copy an example such as riordino-1.0.0.json. Use a unique lowercase identifier and a new three-part version. Keep previous files and their index entries for older servers. Set minimum and maximum to the tested inclusive application versions.
2. Select one source. Column numbers are zero-based in the standard CSV header order defined by app/reports.py. The engine allows only inventory fields. All reports inherit the current filters. Article reports support all or low, lot reports support all, count or no-cost, and movement reports support all or negative. Count uses the first selected field for sorting and adds two blank columns.
3. Save as ID-VERSION.json. Copy the six metadata fields into catalog.json and add the SHA-256 from the exact published bytes. Run `python -m pytest -q tests/test_operations.py` and check desktop and phone layouts. Submit the package and index together for review on GitHub.
4. Refresh the catalogue, install, enable, verify output, disable and remove. Confirm that older servers select the highest compatible package. No executable files, arbitrary URLs, imports, raw SQL or scripts are accepted.

The main branch and HTTPS endpoint are the trust boundary. The digest checks the package against that index. The index itself is not separately signed. If the repository is unavailable, the last valid index and bundled files can be used.
