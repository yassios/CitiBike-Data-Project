"""Regenerate the Fabric imports from their Python source cells."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "src" / "history"
NOTEBOOKS = ROOT / "notebooks"
FILES_PARAMETERS = 'lakehouse_files_root = "/lakehouse/default/Files"\nrun_id = ""\n'

DISCOVERY_PARAMETERS = FILES_PARAMETERS + '''sample_month = ""
max_duration_minutes = 1440
return_to_pipeline = False
source_base_url = "https://s3.amazonaws.com/tripdata/"
max_workers = 2
max_attempts = 4
request_timeout_seconds = 120
chunk_bytes = 4 * 1024 * 1024
backoff_seconds = 2
verify_zip_crc = True
verify_existing_sha256 = False
'''

DISCOVERY_RUN = '''files, state, run = run_context(lakehouse_files_root, run_id)
contract = config_contract(spark, sample_month, max_duration_minutes, source_base_url)
config = {
    "source_base_url": source_base_url, "request_timeout_seconds": request_timeout_seconds,
    "max_attempts": max_attempts, "backoff_seconds": backoff_seconds,
    "chunk_bytes": chunk_bytes, "verify_zip_crc": verify_zip_crc,
    "verify_existing_sha256": verify_existing_sha256,
}
stage_decision = discover_and_land(spark, files, state, run, contract, config, max_workers)
'''


def markdown(source):
    return {"cell_type": "markdown", "metadata": {}, "source": source.splitlines(keepends=True)}


def code(source, parameters=False):
    compile(source, "<notebook cell>", "exec")
    return {
        "cell_type": "code", "metadata": {"tags": ["parameters"]} if parameters else {},
        "execution_count": None, "outputs": [], "source": source.splitlines(keepends=True),
    }


def source_cell(name):
    return code((SOURCES / name).read_text(encoding="utf-8"))


def serialize(cells):
    return json.dumps({
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "PySpark (Python)", "language": "python", "name": "synapse_pyspark"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 4,
    }, indent=1, ensure_ascii=False) + "\n"


def notebooks():
    original = json.loads((NOTEBOOKS / "01_ingest_trip_archives.ipynb").read_text(encoding="utf-8"))
    acquisition = "".join(original["cells"][3]["source"])
    if not all(f"def {name}(" in acquisition for name in ("discover_archives", "ingest_archive", "object_identity")):
        raise ValueError("Locate the ZIP acquisition helper cell in notebook 01")
    shared = source_cell("common.py")
    members = source_cell("zip_members.py")
    yield "05_discover_and_land_history.ipynb", [
        markdown("# Bronze · Discover and land NYC Citi Bike archives\n\n"
                 "Use PySpark in Fabric with the project Lakehouse attached as the default. "
                 "Pass a unique run ID or use the pipeline. Inspect the run's discovery summary under "
                 "`Files/history/citibike/runs/`. The source is the public Citi Bike S3 bucket. "
                 "A successful unchanged run returns `no_change`."),
        code(DISCOVERY_PARAMETERS, parameters=True),
        markdown("## ZIP acquisition\n\nReuse the paginated discovery, source versioning, and receipt helpers from notebook 01."),
        code(acquisition),
        shared,
        members,
        source_cell("discover.py"),
        code(DISCOVERY_RUN),
        code('if return_to_pipeline:\n    notebookutils.notebook.exit(stage_decision)\n'),
    ]
    yield "06_extract_history_csvs.ipynb", [
        markdown("# Bronze · Extract and validate trip CSVs\n\n"
                 "Use the same default Lakehouse and run ID as discovery. Read the landing manifest and "
                 "retain only CSVs with the modern header. Each reused or newly extracted archive has "
                 "an extraction receipt. Check the run's extraction summary and CSV manifest."),
        code(FILES_PARAMETERS, parameters=True),
        shared,
        members,
        source_cell("extract.py"),
        code("files, state, run = run_context(lakehouse_files_root, run_id)\nextract_run(files, state, run)\n"),
    ]
    yield "07_curate_and_publish_history.ipynb", [
        markdown("# Silver and Gold · Curate and publish NYC trips\n\n"
                 "Use the same default Lakehouse, Fabric Spark environment, and run ID as discovery. "
                 "Load only the extraction manifest's CSVs. Silver cleans and deduplicates trips by ride ID. "
                 "Gold includes typed trips and reporting fields, with a verified Delta readback. "
                 "Consult the publication summary for coverage, removals, and the Delta version."),
        code(FILES_PARAMETERS, parameters=True),
        shared,
        source_cell("curate.py"),
        code("files, state, run = run_context(lakehouse_files_root, run_id)\npublish_run(spark, files, state, run)\n"),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check committed notebooks for drift")
    args = parser.parse_args()
    stale = []
    for name, cells in notebooks():
        path = NOTEBOOKS / name
        expected = serialize(cells)
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                stale.append(name)
        else:
            path.write_text(expected, encoding="utf-8")
    if stale:
        raise SystemExit("Regenerate: " + ", ".join(stale))


if __name__ == "__main__":
    main()
