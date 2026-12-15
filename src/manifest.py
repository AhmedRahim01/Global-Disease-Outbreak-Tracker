
import csv
import hashlib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

FIELDS = [
    "file",
    "source_url",
    "retrieved_at_utc",
    "sha256",
    "rows",
    "notes"
]


def calculate_hash(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(8192), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def read_manifest(raw_dir=RAW_DIR):
    manifest_path = raw_dir / "MANIFEST.csv"

    if not manifest_path.exists():
        return []

    with open(
        manifest_path, "r", encoding="utf-8", newline=""
    ) as file:
        return list(csv.DictReader(file))


def register_file(
    filename,
    source_url,
    rows,
    retrieved_at_utc,
    notes="",
    raw_dir=RAW_DIR
):
    raw_dir = Path(raw_dir).resolve()
    file_path = (raw_dir / filename).resolve()

    if not file_path.is_relative_to(raw_dir):
        raise ValueError("File must be inside data/raw")

    if file_path == raw_dir / "MANIFEST.csv":
        raise ValueError("Cannot register the manifest itself")

    if not file_path.is_file():
        raise FileNotFoundError(file_path)

    filename = file_path.relative_to(raw_dir).as_posix()
    current_hash = calculate_hash(file_path)
    records = read_manifest(raw_dir)

    for record in records:
        if record["file"] == filename:
            if record["sha256"] != current_hash:
                raise ValueError(
                    f"Raw file was modified: {filename}"
                )

            print(f"Already registered: {filename}")
            return

    timestamp = datetime.fromisoformat(
        retrieved_at_utc.replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:
        raise ValueError("Retrieval time must include timezone")

    records.append({
        "file": filename,
        "source_url": source_url,
        "retrieved_at_utc": timestamp.astimezone(
            timezone.utc
        ).isoformat(),
        "sha256": current_hash,
        "rows": rows,
        "notes": notes
    })

    with open(
        raw_dir / "MANIFEST.csv",
        "w",
        encoding="utf-8",
        newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)

    print(f"Registered: {filename}")


def verify_manifest(raw_dir=RAW_DIR):
    records = read_manifest(raw_dir)

    if not records:
        print("No registered raw files.")
        return False

    all_valid = True

    for record in records:
        file_path = raw_dir / record["file"]

        if not file_path.is_file():
            print(f"MISSING: {record['file']}")
            all_valid = False

        elif calculate_hash(file_path) != record["sha256"]:
            print(f"MODIFIED: {record['file']}")
            all_valid = False

        else:
            print(f"OK: {record['file']}")

    return all_valid


if __name__ == "__main__":
    success = verify_manifest()
    raise SystemExit(0 if success else 1)
