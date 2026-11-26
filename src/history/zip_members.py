"""Archive member selection shared by screening and extraction."""

from pathlib import PurePosixPath


def trip_members(archive):
    for member in archive.infolist():
        name = member.filename
        path = PurePosixPath(name)
        if (member.is_dir() or "__MACOSX" in path.parts
                or any(part.startswith("._") for part in path.parts)):
            continue
        if "\\" in name or path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Unsafe ZIP member: {name}")
        suffix = path.suffix.lower()
        if suffix in (".csv", ".zip"):
            yield member, suffix[1:]
