"""Extract validated trip CSVs into reusable, versioned Bronze files."""

import shutil
import tempfile
import zipfile


def extract_archive(zip_path, destination):
    files = []

    def walk(path, chain=()):
        if len(chain) > 8:
            raise ValueError("More than eight nested ZIP levels")
        with zipfile.ZipFile(path) as archive:
            for member, kind in trip_members(archive):
                parts = (*chain, member.filename)
                try:
                    if kind == "zip":
                        with tempfile.TemporaryDirectory() as directory:
                            nested = Path(directory) / "nested.zip"
                            with archive.open(member) as reader, nested.open("wb") as writer:
                                shutil.copyfileobj(reader, writer, length=1024 * 1024)
                            walk(nested, parts)
                        continue

                    with archive.open(member) as stream:
                        columns = read_csv_header(stream)
                    if not header_columns(columns):
                        raise ValueError(f"Expected the modern RideID schema, found {columns!r}")
                    name = f"{len(files) + 1:05d}.csv"
                    output = destination / name
                    with archive.open(member) as reader, output.open("wb") as writer:
                        shutil.copyfileobj(reader, writer, length=1024 * 1024)
                    size = output.stat().st_size
                    if size != member.file_size:
                        raise IOError(f"Persisted size mismatch for {output}")
                    files.append({"path": name, "members": list(parts), "columns": columns, "bytes": size})
                except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
                    raise ValueError(f"{member.filename}: {error}") from error

    walk(zip_path)
    if not files:
        raise ValueError("No trip CSV members")
    return files


def cached_extraction(files, state, raw_root, item):
    version = item["source_version"]
    if not re.fullmatch(r"[a-f0-9]{64}", version):
        raise ValueError(f"Invalid archive version for {item['key']}")
    base = state / "bronze" / str(EXTRACTION_VERSION) / version
    receipt = base / "_metadata.json"
    if receipt.is_file():
        cached = read_record(receipt)
        if (cached["key"] == item["key"] and cached["files"]
                and all(contained(files, row["path"]).is_file()
                        and contained(files, row["path"]).stat().st_size == row["bytes"]
                        for row in cached["files"])):
            return cached["files"], True

    artifact = contained(raw_root, item["artifact_path"])
    if not artifact.is_file() or artifact.stat().st_size != item["size"]:
        raise ValueError(f"Missing or changed landed archive: {artifact}")
    destination = base / uuid4().hex
    destination.mkdir(parents=True)
    try:
        records = extract_archive(artifact, destination)
        for record in records:
            record["path"] = (destination / record["path"]).relative_to(files).as_posix()
            record["source_key"] = item["key"]
        write_record(receipt, {"key": item["key"], "files": records})
        return records, False
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def extract_run(files, state, run):
    landing = read_record(run / "landing.json")
    raw_root = contained(files, "raw/citibike/trips")
    keys = {item["key"]: item["source_version"] for item in landing["archives"]}
    if (landing["run_id"] != run.name or keys != landing["versions"]
            or len(keys) != len(landing["archives"])):
        raise ValueError("Landing manifest does not match this run or its source versions")

    records = []
    summary = {"run_id": run.name, "reused_archives": 0, "extracted_archives": 0}
    try:
        for item in landing["archives"]:
            try:
                rows, reused = cached_extraction(files, state, raw_root, item)
            except Exception as error:
                raise ValueError(f"Cannot extract {item['key']}: {error}") from error
            records.extend(rows)
            summary["reused_archives" if reused else "extracted_archives"] += 1
            print(f"{'Reused' if reused else 'Extracted'}: {item['key']} ({len(rows)} CSVs)")
        if not records:
            raise ValueError("No CSVs available for curation")
        write_record(run / "extraction.json", {
            "run_id": run.name, "fingerprint": landing["fingerprint"], "files": records,
        })
        summary.update(status="ready", csv_files=len(records))
    except Exception as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        write_record(run / "extraction_summary.json", {**summary, "finished_at": timestamp()})
        print(json.dumps(summary, indent=2))
