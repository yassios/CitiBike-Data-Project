"""Screen source archives and reuse the existing notebook's acquisition receipts."""

import io
from pathlib import PurePosixPath

ANNUAL_KEYS = {f"{year}-citibike-tripdata.zip" for year in range(2020, 2024)}


def archive_kind(key):
    basename = PurePosixPath(key).name.lower()
    if basename.startswith("jc-"):
        return "jersey_city"
    # Legacy names include both leading years and names such as CitiBike_2013....
    years = re.findall(r"(?<![0-9])(20[0-9]{2})(?=[^0-9]|[0-9]{2}(?![0-9])|$)", basename)
    if years and all(int(year) < 2020 for year in years):
        return "before_2020"
    if key in ANNUAL_KEYS:
        return "annual"
    if re.fullmatch(r"20[2-9][0-9](0[1-9]|1[0-2])-citibike-tripdata(?:\.csv)?\.zip", key):
        return "monthly"
    raise ValueError(f"Unrecognized archive key: {key}")


class RangeZip(io.RawIOBase):
    """Seekable, bounded view of a single S3 object version for zipfile."""

    block_size = 64 * 1024
    byte_limit = 8 * 1024 * 1024

    def __init__(self, record, config, opener):
        if not record["etag"] or record["size"] <= 0:
            raise ValueError("Archive screening requires a positive size and version ETag")
        self.size = record["size"]
        self.etag = record["etag"]
        self.config = config
        self.opener = opener
        self.url = config["source_base_url"] + urllib.parse.quote(record["key"], safe="/")
        self.position = 0
        self.blocks = {}
        self.requested_bytes = 0

    def tell(self):
        return self.position

    def seekable(self):
        return True

    def seek(self, offset, whence=0):
        position = {0: 0, 1: self.position, 2: self.size}[whence] + offset
        if position < 0:
            raise OSError("Negative seek position")
        self.position = position
        return position

    def block(self, start):
        if start in self.blocks:
            return self.blocks[start]
        end = min(start + self.block_size, self.size) - 1
        length = end - start + 1

        def fetch():
            self.requested_bytes += length
            if self.requested_bytes > self.byte_limit:
                raise ValueError("Archive exceeded its header-probe byte budget")
            request = urllib.request.Request(self.url, headers={
                "Range": f"bytes={start}-{end}", "If-Match": self.etag,
                "Accept-Encoding": "identity",
            })
            with self.opener(request, timeout=self.config["request_timeout_seconds"]) as response:
                if (response.status != 206
                        or response.headers.get("Content-Range") != f"bytes {start}-{end}/{self.size}"
                        or response.headers.get("ETag") != self.etag):
                    raise ValueError("Expected the requested HTTP 206 range and archive ETag")
                data = response.read(length + 1)
            if len(data) != length:
                raise IOError("Truncated or oversized HTTP range")
            return data

        data = retry_call(fetch, self.config["max_attempts"], self.config["backoff_seconds"])
        self.blocks[start] = data
        return data

    def read(self, size=-1):
        stop = self.size if size < 0 else min(self.size, self.position + size)
        result = bytearray()
        while self.position < stop:
            start = self.position // self.block_size * self.block_size
            data = self.block(start)
            offset = self.position - start
            part = data[offset:offset + stop - self.position]
            result.extend(part)
            self.position += len(part)
        return bytes(result)


def screen_monthly(record, config, opener):
    with RangeZip(record, config, opener) as remote, zipfile.ZipFile(remote) as archive:
        kinds = set()
        for member, kind in trip_members(archive):
            if kind == "zip":
                raise ValueError(f"Unexpected nested ZIP in a monthly archive: {member.filename}")
            try:
                with archive.open(member) as stream:
                    kinds.add(classify_header(read_csv_header(stream)))
            except ValueError as error:
                raise ValueError(f"{member.filename}: {error}") from error
    if len(kinds) != 1:
        raise ValueError("Expected one schema in a nonempty monthly ZIP")
    return kinds.pop()


def screen_inventory(records, state, config, sample_month="", opener=urllib.request.urlopen):
    included = []
    excluded = []
    for record in records:
        key = record["key"]
        # A sample tests a single modern monthly archive in an isolated target.
        if sample_month and not PurePosixPath(key).name.startswith(f"{sample_month}-"):
            continue
        try:
            kind = archive_kind(key)
            if kind == "monthly":
                _, version = object_identity(record, config["source_base_url"])
                cache = state / "screened" / str(SCREEN_VERSION) / f"{version}.json"
                if cache.is_file():
                    decision = read_record(cache)["kind"]
                    if decision not in ("modern", "legacy"):
                        raise ValueError(f"Invalid cached screening outcome: {decision}")
                else:
                    decision = screen_monthly(record, config, opener)
                    write_record(cache, {"key": key, "kind": decision})
                kind = decision
            if kind in ("annual", "modern"):
                included.append(record)
            else:
                excluded.append({"key": key, "reason": kind})
        except (ValueError, OSError, zipfile.BadZipFile) as error:
            raise ValueError(f"Cannot screen {key}: {error}") from error
    if not included:
        raise ValueError("No eligible NYC archives; refusing an empty refresh")
    if sample_month and len(included) != 1:
        raise ValueError("Sample month must resolve to exactly one eligible archive")
    return included, excluded


def inventory_changes(previous, current):
    return {
        "added": sorted(current.keys() - previous.keys()),
        "revised": sorted(key for key in current.keys() & previous.keys() if current[key] != previous[key]),
        "removed": sorted(previous.keys() - current.keys()),
    }


def land_inventory(records, raw_root, config, max_workers, opener=urllib.request.urlopen):
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(ingest_archive, record, raw_root, config, opener): record["key"]
                   for record in records}
        for future in concurrent.futures.as_completed(futures):
            key = futures[future]
            try:
                results[key] = future.result()
            except Exception as error:
                results[key] = {"key": key, "status": "failed", "error": str(error)}
            print(f"{results[key]['status']}: {key}")
    return [results[key] for key in sorted(results)]


def discover_and_land(spark, files, state, run, contract, config, max_workers):
    summary = {"run_id": run.name, "started_at": timestamp()}
    try:
        inventory = discover_archives(config["source_base_url"], config["request_timeout_seconds"],
                                      config["max_attempts"], config["backoff_seconds"])
        write_record(run / "inventory.json", inventory)
        records, excluded = screen_inventory(inventory["archives"], state, config, contract["sample_month"])
        versions = {record["key"]: object_identity(record, config["source_base_url"])[1] for record in records}
        fingerprint = json_digest({"versions": versions, "contract": contract})
        snapshot = delta_snapshot(spark, contract["table"])
        current, last = last_publication(state, contract["table"], snapshot)
        summary.update(eligible_archives=len(versions), excluded=excluded, fingerprint=fingerprint,
                       archive_changes=inventory_changes(last["versions"] if last else {}, versions))
        if current and current["fingerprint"] == fingerprint:
            summary.update(status="no_change", delta=snapshot)
            return "no_change"

        raw_root = contained(files, "raw/citibike/trips")
        results = land_inventory(records, raw_root, config, max_workers)
        write_record(run / "landing_results.json", results)
        if any(result["status"] == "failed" for result in results):
            raise RuntimeError(f"Incomplete landing; see {run / 'landing_results.json'}")
        write_record(run / "landing.json", {
            "run_id": run.name, "contract": contract, "fingerprint": fingerprint, "versions": versions,
            "archive_changes": summary["archive_changes"], "base_delta": snapshot, "archives": results,
        })
        summary.update(status="ready", downloaded=sum(item["status"] == "downloaded" for item in results),
                       reused=sum(item["status"] == "reused" for item in results))
        return "rebuild"
    except Exception as error:
        summary.update(status="failed", error=str(error))
        raise
    finally:
        write_record(run / "discovery_summary.json", {**summary, "finished_at": timestamp()})
        print(json.dumps(summary, indent=2))
