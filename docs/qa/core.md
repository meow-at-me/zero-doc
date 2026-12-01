# Core module QA — two measured rounds

Scope: package reader/inspection, typed patch schema, patch transaction and validation.
Synthetic packages intentionally test the engine contract, not Word/Hancom schema compliance.

## Round 1: package reader

Command: `python -m unittest discover -s tests -p test_core_package.py -v`
Before fixes: 7 tests, 4 failures + 2 errors, 1 pass. After fixes: all 7 pass.

| TC / input | Expected output | Before | Improvement |
| --- | --- | --- | --- |
| Non-ZIP bytes named DOCX | invalid_package input error | raw BadZipFile | structured error |
| Unclosed XML | invalid_xml input error | raw XMLSyntaxError | structured error without body logging |
| Unrelated XML document root | invalid_package | accepted as empty document | required format root checked |
| section2 and section10, no manifest | two, ten | ten, two | numeric fallback with unverified-order warning |
| HWPX spine orders section1 before section0 | first spine, first filename | filename order | manifest/spine order respected |
| Dangling spine idref | invalid_spine | silently ignored | inconsistent spine rejected |
| DTD with external entity | unsafe_xml | already passed | retained regression coverage |

Split `package.py` from `services.py`: ZIP/XML security, indexing and inspection now have one
testable boundary; existing services imports remain compatible. The reader computes its hash
from the same bounded byte snapshot it parsed. Missing manifests remain explicitly unverified.

## Round 2: patch, schema and publication

Command: `python -m unittest discover -s tests -p test_core_patch.py -v`
Before fixes: 10 tests, 3 failures + 1 error, 6 pass. After fixes: all 10 pass.

| TC / input | Expected output | Before | Improvement |
| --- | --- | --- | --- |
| One text run with bold/color and paragraph style | text replaced, properties identical | unsupported_node | preserve property trees while rejecting fields/links/objects |
| Unknown protected node ID | target_missing, no output | ignored and output written | protection list validated |
| NUL in replacement text | schema ValidationError | schema accepted | XML 1.0 character validator |
| ZIP comment | retained | discarded | preserve comment; validate it |
| Injected os.link failure | no output/temp leak | already passed | shared atomic publication keeps guarantee |
| Tampered opaque part | failed validation | already passed | retained regression coverage |
| Source file mutated after Package load | original snapshot hash | passed after round 1 | reader hash cannot describe later file bytes |
| format_only text change | mode_violation | already passed | retained regression coverage |
| Wrong expected_text | rejection, no output | already passed | retained regression coverage |
| Same plan applied again | stale_plan | already passed | retained regression coverage |

`atomic_io.py` exposes publish_file and publish_bytes for package/report writers. Serialization
and reparse happen before publication; same-directory hardlink creation is exclusive, fsync
precedes publication, and a finally block removes temporary files. Filesystems without hardlink
support fail explicitly. CLI owns policy/error wording; the helper raises standard OS exceptions.

Combined focused result: **17/17 pass**. Semantic, layout and full cross-part reference validation
remain not_checked; these checks do not establish that edited prose preserves meaning.
