# Scripts

All scripts live in `scripts/`. They use project-relative paths via
`pathlib.Path(__file__).resolve().parent.parent`, so they can be run from
any working directory.

---

> **Moved to gemea (2026-11-16):** the transform package, its drivers (`run_gemea_transform.sh`, `run-transform-sector.sh`, `run_gemea_dryrun.sh`, `monitor_transform.sh`, `setup_venv.sh`), the N-Quads tools, the config generators and `link_gnd_works.py` now live in [gemea](https://github.com/anntanp/gemea/tree/develop/scripts/transform), with the lookup tables in `config/transform/`. Scripts that stay here and read those tables (`validate_dispatch.py`, `validate_sample.py`, `sample_type_dispatch.py`, `top10_dctype_per_htype.py`, `count_dctype_sparte004.py`) find them through `GEMEA_DIR` (default: the sibling checkout `../gemea`).

## Post-processing

### `split_nq.py`

Moved to gemea on 2026-11-16: [`scripts/transform/tools/split_nq.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/tools/split_nq.py).

## Ontology alignment (run in order)

### `profile_json_keys.py`
Profiles all non-`edm` JSON key paths across item records. Produces a CSV of
unique (sector, mediatype, chain, description) rows. Used to identify direct
JSON paths for `mocho:sector` (`provider-info.domains[0]`) and `mocho:mediaType`
(`preview.media`) without traversing the EDM RDF graph.

- **Input**: `data/items-excerpt-1000.json` (default; override with `--input`)
- **Output**: `output/edm_json_key_profile.csv`
- **Usage**: `python scripts/profile_json_keys.py`
- **Notes**: 341 unique chains, 2369 rows (sector × mediatype × chain).
  `preview.media` values: `image`, `audio`, `text`, `unknown` — direct
  mediatype signal, no RDF traversal needed.

### `profile_edm_fields.py`

Moved to gemea on 2026-11-16: [`scripts/transform/config_gen/profile_edm_fields.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/config_gen/profile_edm_fields.py).

### `align_ddbedm_to_mocho.py`

Moved to gemea on 2026-11-16: [`scripts/transform/config_gen/align_ddbedm_to_mocho.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/config_gen/align_ddbedm_to_mocho.py).

## Corpus-driven transformation design

Scripts that measure signal coverage in the corpus to inform dispatch design
before implementing the transform. Run once per corpus; outputs feed
`notes/transform-adr.md` D0 and `notes/transform-revised-plan.md` §1.1.

### `count_dctype_sparte004.py`
Frequency table of (mediatype, htype, dc:type) combinations for a given sector,
cross-referenced against `$GEMEA_DIR/config/transform/lookup_dctype_to_class.csv` to show current
dispatch class. Accepts `--sector` to target any sparte.

- **Input**: `data/items-all-goethe-faust.json`, `$GEMEA_DIR/config/transform/lookup_dctype_to_class.csv`
- **Output**: `output/dctype_<sector>.csv` (e.g. `dctype_sparte001.csv`)
- **Usage**: `python scripts/count_dctype_sparte004.py [--sector sparteNNN]`
- **Notes**: Default sector is sparte004. Run for all sectors before
  `top10_dctype_by_sector.py` or `dispatch_signal_ratio.py`.

### `count_htype_by_sector.py`
Aggregates htype counts per sector × mediatype across all `dctype_sparte*.csv`
files. Adds vocnet labels (htype, sector, media type) from `../gemea/data/reference/` (`GEMEA_ROOT` overrides the path).

- **Input**: `output/dctype_sparte*.csv`, `../gemea/data/reference/ddb-htypes.csv`, `ddb-sectors.csv`, `ddb-mediatypes.csv`
- **Output**: `output/htype_by_sector.csv`
  (columns: sector, sector_label, mediatype, htype, htype_label, count)
- **Usage**: `python scripts/count_htype_by_sector.py`

### `dispatch_signal_ratio.py`
**Step 1 of corpus-driven transformation design** (ADR D0). For each sector ×
mediatype stratum, computes the share of records carrying htype only / dc:type
only / both / neither. The dominant signal per stratum determines dispatch
priority in the transform.

- **Input**: `output/dctype_sparte*.csv`
- **Output**: `output/dispatch_signal_ratio.csv`
  (columns: sector, sector_label, mediatype, total, htype_only, htype_only_pct,
  dctype_only, dctype_only_pct, both, both_pct, neither, neither_pct)
- **Usage**: `python scripts/dispatch_signal_ratio.py`
- **Notes**: mt007 (NOT DIGITIZED) is included in counts but excluded from
  dispatch priority decisions — it always maps to `mocho:Manifestation`.

### `top10_dctype_by_sector.py`
For each sector × mediatype, aggregates dc:type rows across htypes and emits
the top-10 dc:types by summed count.

- **Input**: `output/dctype_sparte*.csv`
- **Output**: `output/top10_dctype_by_sector.csv`
  (columns: sector, mediatype, htypes, dc_types, count, rdf_type_w, rdf_type_m,
  notes, mapped)
- **Usage**: `python scripts/top10_dctype_by_sector.py`

---

## Transform pipeline (run in order)

### `transform_edm_to_mocho.py`

Moved to gemea on 2026-11-16: [`scripts/transform/ (python -m transform)`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/).

### `count_dctype_by_mediatype.py`
Frequency count of dc:type × sector across all mediatypes. Prerequisite for
populating image and video config JSONs before Phase B.

- **Input**: `data/items/*.json`
- **Output**: `output/dctype_frequency_all.csv` (columns: mediatype, sector, dc_type_de, count)
- **Usage**: `python count_dctype_by_mediatype.py`

### `gen_image_type2class.py`

Moved to gemea on 2026-11-16: [`scripts/transform/config_gen/gen_image_type2class.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/config_gen/gen_image_type2class.py).

### `gen_video_type2class.py`

Moved to gemea on 2026-11-16: [`scripts/transform/config_gen/gen_video_type2class.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/config_gen/gen_video_type2class.py).

### `count_dctype_gnd_coverage.py`
Measures what fraction of dc:type values have a controlled-vocabulary URI
(GND preferred, Getty AAT accepted) via `edm.RDF.Concept` prefLabel match.
Exports dc_type_de → vocab URI mapping for use as `dnb_uri` column in
`lookup_dctype_to_class.csv`.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/dctype_gnd_coverage.csv`, `output/dctype_to_gnd_uri.csv`
- **Usage**: `python scripts/count_dctype_gnd_coverage.py`
- **Notes**: 48.5% coverage corpus-wide; 356/1,033 unique dc:types have a vocab URI
  (237 GND, 119 Getty AAT). See `notes/transform-edm2mocho-plan.md` §3.0.

### `sample_type_dispatch.py`
Validates the dc:type dispatch table by sampling records per (mediatype, sector)
cell, running the three-level lookup (exact → any-sector → any-mediatype → D9
fallback) against `lookup_dctype_to_class.csv`, and reporting the assigned class.

- **Input**: `data/items-all-goethe-faust.json`, `$GEMEA_DIR/config/transform/lookup_dctype_to_class.csv`
- **Output**: `output/dctype_dispatch_sample.csv`, `output/dctype_dispatch_summary.csv`
- **Usage**: `python scripts/sample_type_dispatch.py [--sample-size N]`
- **Notes**: 76.0% matched (no fabio classes emitted); Photo 100% exact;
  Audio/Media Library 100% any-sector. See plan §3.2 for dispatch logic.

### `summarise_vocab_coverage.py`
Aggregates `output/dctype_gnd_coverage.csv` by (mediatype, sector) and writes
a human-readable summary of vocab URI coverage per cell.

- **Input**: `output/dctype_gnd_coverage.csv`
- **Output**: `output/vocab_coverage_summary.csv`
- **Usage**: `python scripts/summarise_vocab_coverage.py`
- **Notes**: 29 rows; columns: mediatype, sector, total, vocab_uri, pct.
  Source for the coverage table in `notes/transform-edm2mocho-plan.md` §3.0.

---

## Data pipeline (run in order)

### `gen_manifestation_types.py`
Emits `rdf:type` triples for every DDB object URI in the corpus. Items from
sector 2 (sparte002, library) or with a manifestation-level htype are typed as
`rda:Manifestation` (`rdaregistry.info/Elements/c/C10007`); all others as
`mocho:Manifestation`. Sector-2 check covers both the item's own
`provider-info.domains` and parent institution domains.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/mocho-goethe-faust.nt`
- **Usage**: `python scripts/gen_manifestation_types.py`
- **Notes**: Manifestation htypes: htype_007 (Volume), htype_013 (Manuscript),
  htype_014 (Issue), htype_020 (Multivolume Work), htype_021 (Monograph),
  htype_025 (Review). Stats printed on completion.

### `fetch-search-all.py`
Fetches all DDB search results for the query "goethe" via the DDB Solr API
and merges them into a single JSON file.

- **Input**: DDB Solr API (live network access required)
- **Output**: `data/ddb-search-goethe-all.json`
- **Usage**: `python scripts/fetch-search-all.py`
- **Notes**: `TOTAL` must match the actual result count; update if the
  dataset changes. 0.3 s delay between requests to avoid rate-limiting.

### `build_dataframe.py`
Builds a flat per-object DataFrame from the raw JSONL.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/items-dataframe.parquet` (115,398 × 10, 8.6 MB),
  `output/items-dataframe-sample.csv` (first 500 rows)
- **Columns**: `object_id`, `sector`, `provider_name`, `timespan_begin`,
  `timespan_end`, `dc_type` (list), `dc_subject` (list), `metadata_format`,
  `view_fields` (list), `digitized` (bool)
- **Usage**: `python scripts/build_dataframe.py`
- **Dependencies**: `pandas`, `pyarrow`
- **Notes**:
  - `YEAR_RE` handles both free-text years and compact YYYYMMDD dates
    (e.g. `18300213`) via two regex alternatives
  - `timespan_begin` priority: `edm.RDF.TimeSpan.begin` →
    `edm.RDF.TimeSpan.end` → `edm.RDF.ProvidedCHO.issued` (fallback)
  - After fixes: 12,958 records (~11.2%) still lack a `timespan_begin` year

---

## Analysis scripts

### `analyse_bucket.py`
Reports top N dc:type and dc:subject values for records within a given
`timespan_begin` year range. Reads from the parquet DataFrame.

- **Input**: `output/items-dataframe.parquet`
- **Output**: printed summary (or JSON with `--json`)
- **Usage**:
  ```
  python scripts/analyse_bucket.py --start 2000 --end 2024
  python scripts/analyse_bucket.py --start 2000 --end 2024 --top 10 --json
  ```
- **Dependencies**: `pandas`, `pyarrow`
- **Notes**: Useful for characterising anomalous buckets in `fig_years.png`
  (e.g. the 2000–2024 spike is dominated by Goethe-Universität Frankfurt
  institutional records — theses and working papers — rather than cultural
  heritage items)

### `analyse_items.py`
Aggregates item-level statistics across 6 dimensions from the raw JSONL.
Sector labels are the German `skos:prefLabel` at ddb.vocnet.org (fixed 2026-11-22; 003–007 were wrong);
test: `scripts/tests/test_analyse_items_labels.py`.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/items-analysis.json`
- **Usage**: `python scripts/analyse_items.py`

### `analyse_years.py`
Extracts creation years from `edm.RDF.TimeSpan`, selects an optimal bucket
size, and produces a bar chart. X-range restricted to 1600–present; linear
y-scale.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/fig_years.png`, `output/years-analysis.json`
- **Usage**: `python scripts/analyse_years.py`
- **Notes**:
  - `YEAR_RE` handles YYYYMMDD dates; 85.8% of records have a usable year
  - Auto-selects bucket size (5 / 10 / 25 / 50 / 100 yr) to keep ≤ 45 bins;
    25-year buckets selected (18 non-empty bins from 1600+)
  - Pre-1600 records (n = 2,551) omitted from chart; included in JSON
  - Goethe era (1749–1832) highlighted in red
  - Bar counts: inside bars (white) for tall bars; above for short bars

### `audit_timespan_coverage.py`
Audits temporal coverage: for records missing a `TimeSpan` year, checks
whether `dc:date`, `dc:issued` (and dcterms equivalents) in `ProvidedCHO`
could provide a fallback year. Also reports all `ProvidedCHO` keys present
in those records, to identify further date-bearing fields.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: printed summary (no files written)
- **Usage**: `python scripts/audit_timespan_coverage.py`
- **Notes**: Led to discovery that `YEAR_RE` was broken for YYYYMMDD dates
  and that `issued` is a viable fallback; both fixes applied to
  `build_dataframe.py` and `analyse_years.py`

### `match_objecttypes.py`
Maps DDB objecttype strings to FaBiO / DoCO ontology classes using a
4-tier pipeline: exact match → translated exact match → Levenshtein →
sentence embeddings.

- **Input**: `data/ddb-search-goethe-all.json`, `data/schemas/fabio.owl`,
  `data/schemas/doco.owl`
- **Output**: `output/ddb-type2fabio.json`
- **Usage**: `python scripts/match_objecttypes.py`
- **Dependencies**: `deep-translator`, `rapidfuzz`, `sentence-transformers`,
  `rdflib`

### `summarise_results.py`
Prints a human-readable summary of `ddb-type2fabio.json`.

- **Input**: `output/ddb-type2fabio.json`
- **Output**: printed summary (no files written)
- **Usage**: `python scripts/summarise_results.py`

### `gen_htype_doco_mapping.py`

Moved to gemea on 2026-11-16: [`scripts/transform/config_gen/gen_htype_doco_mapping.py`](https://github.com/anntanp/gemea/blob/develop/scripts/transform/config_gen/gen_htype_doco_mapping.py).

### `check_isbd_titles.py`
Checks how many `ProvidedCHO.title` values contain ISBD punctuation marks.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: console summary; optional Markdown report (`--report PATH`)
- **Usage**: `python check_isbd_titles.py [--report PATH]`

---

## Visualisation scripts

### `visualise_items.py`
Generates figures from `items-analysis.json` (German labels, pre-translation).

- **Input**: `output/items-analysis.json`
- **Output**: `output/fig1_metadata_format.png`, `output/fig2_sparte.png`,
  `output/fig3_providers_top20.png`, `output/fig4_dc_type_top20.png`,
  `output/fig5_dc_subject_top30.png`, `output/fig6_view_fields_top20.png`
- **Usage**: `python scripts/visualise_items.py`
- **Notes**: Labels remain in German. Use `translate_and_plot.py` or
  `plot_latex_figs.py` for English-translated versions.

### `translate_and_plot.py`
Translates German labels with Helsinki-NLP/opus-mt-de-en and regenerates
all figures with English labels. Reads from the parquet DataFrame.

- **Input**: `output/items-dataframe.parquet`
- **Output**: `output/fig2_sector.png`, `output/fig4_dc_type_top20.png`,
  `output/fig5_dc_subject_top30.png`, `output/fig6_view_fields_top20.png`,
  `output/dataset-summary.png`
- **Usage**:
  ```
  HF_HOME=data/hf-cache HF_HUB_DISABLE_XET=1 python scripts/translate_and_plot.py
  ```
- **Dependencies**: `transformers`, `pandas`, `pyarrow`, `matplotlib`
- **Notes**: Model cached in `data/hf-cache/`. Manual overrides in `OVERRIDES`
  dict for domain-specific terms (Hochschulschrift, Druckgraphik, etc.)

### `plot_latex_figs.py`
Regenerates 4 figures as square 7×7 in PNGs (1050×1050 px) for a LaTeX
2×2 subfigure layout. Translates German labels via opus-mt-de-en.

- **Input**: `output/items-dataframe.parquet`
- **Output**: `output/fig1_metadata_format.png`, `output/fig2_sector.png`,
  `output/fig4_dc_type_top20.png`, `output/fig5_dc_subject_top20.png`
- **Usage**:
  ```
  HF_HOME=data/hf-cache HF_HUB_DISABLE_XET=1 python scripts/plot_latex_figs.py
  ```
- **Dependencies**: `transformers`, `pandas`, `pyarrow`, `matplotlib`
- **Notes**: `fig5` is top-20 subjects (not top-30). `fig1` uses explicit
  subplot margins (not `bbox_inches="tight"`) to preserve square aspect ratio.

### `extract_view_id_name.py`
Extracts unique `(id, name)` pairs from `view.fields` across all items in a
JSON or NDJSON file.

- **Input**: any JSON array or NDJSON file of item objects
- **Output**: JSON array of `[id, name]` tuples, one per line, sorted by id
- **Usage**: `python scripts/extract_view_id_name.py <input> <output>`
- **Example**:
  ```
  python scripts/extract_view_id_name.py data/items-all-goethe-faust.json output/view_id_name.json
  ```

### `extract_view_fields.py`
Extracts and pretty-prints `view.fields` for a single item by ID.

- **Input**: `data/items/<item-id>.json`
- **Output**: `view-<item-id>.json` (project root)
- **Usage**: `python scripts/extract_view_fields.py <item-id>`
- **Example**:
  ```
  python scripts/extract_view_fields.py 222SF6AM6ZCXSJTNREHJUCX5SRTJDBK7
  ```

---

## Data-collection scripts

### `fetch-items.sh`
Fetches DDB item records by ID from the DDB API, saves each as an individual
JSON file, and appends compact single-line JSON to the JSONL file. Skips IDs
already present in the JSONL. Must be run from the `data/` directory.

- **Input**: `<ids-file>` (one ID per line), optional `[limit]` count
- **Output**: `data/items/<uuid>.json` per record; appends to
  `data/items-all-goethe-faust.json`
- **Usage**:
  ```
  cd data && bash ../scripts/fetch-items.sh ids-all-goethe-faust.txt
  cd data && bash ../scripts/fetch-items.sh ids-missing.txt   # re-fetch gap
  ```
- **Notes**: 0.2 s delay between requests. HTTP failures are logged but do not
  abort the run; failed IDs can be re-fetched by running again.

### `find_missing_items.py`
Compares `ids-all-goethe-faust.txt` against `items-all-goethe-faust.json` and
writes the gap — IDs present in the list but absent from the JSONL — to
`ids-missing.txt` for targeted re-fetching.

- **Input**: `data/ids-all-goethe-faust.txt`, `data/items-all-goethe-faust.json`
- **Output**: `data/ids-missing.txt`
- **Usage**:
  ```
  python scripts/find_missing_items.py
  cd data && bash ../scripts/fetch-items.sh ids-missing.txt
  ```

### `fetch-progress.sh`
Shell script to monitor fetch progress.

### `sample_validation.py`
Samples one DDB object per §1.1 dispatch rule for manual class-assignment validation.
For sparte005 rows, expands each mediatype to 3 sub-rows with distinct dc:type values.
Rules without a matching record in the corpus are emitted with `ddb_url=NO EXAMPLE FOUND`.

- **Input**: `data/items-all-goethe-faust.json`
- **Output**: `output/validation_sample.csv`
  (columns: sparte, mediatype, htype, dc_type, ddb_url, w_class, m_class)
- **Usage**:
  ```
  python scripts/sample_validation.py [--seed N]   # default seed=42
  ```

### `validate_sample.py`
Cross-checks `output/validation_sample.csv` against the three dispatch lookup CSVs
to flag mismatches between §1.1 RULES-encoded classes and lookup table classes.
Normalises full IRIs to prefixed notation; classifies results as MATCH, MATCH_EMPTY,
DC_TYPE_OVERRIDE (dc:type lookup overrides base mediatype dispatch — expected),
MISMATCH, NO_LOOKUP, or NO_EXAMPLE.

- **Inputs**: `output/validation_sample.csv`,
  `$GEMEA_DIR/config/transform/lookup_htype_doco_rico.csv`,
  `$GEMEA_DIR/config/transform/lookup_mediatype_class.csv`,
  `$GEMEA_DIR/config/transform/lookup_dctype_to_class.csv`
- **Output**: `output/validation_report.csv`
  (columns: sparte, mediatype, htype, dc_type, ddb_url,
  rule_w, rule_m, lookup_w, lookup_m, match, source)
- **Usage**:
  ```
  python scripts/validate_sample.py
  ```

## Paper analyses

### `count_rdf_types.py`
Counts the instances of each `rdf:type` class in an N-Triples file. Written for the node
colours of the SHMARQL entity graph view (classes of the Goethe-Faust store), 2026-12-04.

- **Input**: `output/ddbedm-goethe-faust.nt` (default; the DDB-EDM export loaded into the SHMARQL store)
- **Output** (`--out`): CSV with `class_iri`, `instances`, sorted by instances
- **Usage**: `python scripts/count_rdf_types.py --out data/processed/rdf-type-counts.csv [INPUT] [--limit N] [--dry-run] [--force]`
- **Dependencies**: standard library only; imports helpers from `count_ddbedm2014_elements.py`
- **Tests**: `scripts/tests/test_count_rdf_types.py`
- **Result (2026-12-04)**: 9 classes, one pass in about 4 s: `skos:Concept` 717,638;
  `edm:Agent` 421,995; `edm:WebResource` 312,037; `edm:Event` 158,407; `edm:Place` 117,327;
  `edm:ProvidedCHO` 115,432; `ore:Aggregation` 115,432; `edm:TimeSpan` 99,930;
  `edm:PhysicalThing` 55,771 (`data/processed/rdf-type-counts.csv`).

### `count_dc_relation.py`
Counts, per DDB sector and per mapping version, how the records fill `dc:relation`
(`edm.RDF.ProvidedCHO.relation`): with text, with a URI, or both. Written for the quality
entry `DDBEDM-19 dc:relation as text` (GeMeA structural inventory), 2026-11-28.

- **Input**: `data/items-all-goethe-faust.json.gz` (default; gzipped JSONL, one record per line)
- **Output** (directory given by `--out-dir`): `dc-relation-by-sector.csv` and
  `dc-relation-by-mapping-version.csv` (records, records with dc:relation, with a text value,
  with a URI value, with both; the sector file also has value counts and a total row)
- **Usage**: `python scripts/count_dc_relation.py --out-dir output/ [INPUT] [--limit N] [--dry-run] [--force]`
- **Dependencies**: standard library only; imports helpers from `count_ddbedm2014_elements.py`
- **Tests**: `scripts/tests/test_count_dc_relation.py`
- **Result (2026-11-28)**: 0 of 115,432 records hold a `relation` key. The corpus file
  (fetched by April 2026) lacks the key also for records whose API response of 2026-11-26
  has it at the same revision (e.g. P5QFMJZ33ZZ2NSSRBAH2LJOCHXRN6PCW, revision 18: 14 values
  in the API response, together with a `dcRights` key the corpus also lacks). The count
  therefore says that this snapshot predates the key, not that DDB records have no
  `dc:relation`.

### `count_ddbedm2014_elements.py`
Counts, per DDB sector, how many records still use the DDB-EDM elements that
Rühle, Schulze & Büchner (DC-2014) describe as DDB-specific or not yet
implemented by Europeana, and records per DDB mapping version. Written for
the TGDK paper (mocho), 2026-11-22.

- **Input**: `data/items-all-goethe-faust.json.gz` (default; gzipped JSONL, one record per line)
- **Output** (directory given by `--out-dir`):
  `ddbedm2014-elements-by-sector.csv` (sector, records, element, 2014 list,
  records with element, share) and `mapping-version-by-sector.csv` (sector,
  mapping version, records, first and last ingest date)
- **Usage**: `python scripts/count_ddbedm2014_elements.py --out-dir output/ [INPUT] [--limit N] [--dry-run] [--force]`
- **Dependencies**: standard library only
- **Tests**: `scripts/tests/test_count_ddbedm2014_elements.py`
  (`.venv/bin/python -m pytest scripts/tests -q`; pytest in `requirements-dev.txt`)
- **Result (2026-11-22)**: 114,102 of 115,432 records (98.8%) use at least one
  DDB-specific element; CSVs kept in the notes repo
  (`fiz/mocho/data/processed/`)
- **Notes**:
  - Sector = first URI in `provider-info.domains[]`, as in `analyse_items.py`;
    labels = English `skos:prefLabel` at ddb.vocnet.org (fetched 2026-11-22):
    sparte001 Archive, 002 Library, 003 Monument protection, 004 Research,
    005 Media, 006 Museum, 007 Other
  - `mapping-version` is DDB's per-dataset mapping version, not a DDB-EDM
    model version
  - A gzip stream cannot seek, so an interrupted run restarts from the start
    (one pass takes about 15 s)

### `inspect_json_schema.py`
Enumerates every leaf JSON path across the records of one JSON file and
classifies the observed value types.

- **Input**: a JSON array of records, given as the only argument
  (documented example: `data/items-excerpt-1000.json`)
- **Output**: stdout path list; `data/ddbedm/json_schema_paths.csv`
- **Usage**: `python3 scripts/inspect_json_schema.py data/items-excerpt-1000.json`
- **Dependencies**: standard library only
- **Notes**: the CSV does not record which input it was made from; the copy
  dated 2026-05-02 (also at `gemea/data/schema/json_schema_paths.csv`) lists
  the paths seen in a Goethe-Faust sample, not DDB's full schema (entry added
  2026-11-22)
