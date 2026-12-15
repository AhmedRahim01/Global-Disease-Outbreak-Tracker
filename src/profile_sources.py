
from pathlib import Path

import pandas as pd
import yaml

from src.manifest import (
    read_manifest,
    verify_manifest
)

from src.profiling import (
    load_data,
    generate_report
)

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as file:
    CONFIG = yaml.safe_load(file)

RAW = ROOT / CONFIG["paths"]["raw"]
REPORTS = ROOT / CONFIG["paths"]["reports"]

SNAPSHOT = CONFIG["snapshot_date"]
START = CONFIG["date_range"]["start_year"]
END = CONFIG["date_range"]["end_year"]

SOURCES = {
    "world_bank_countries":
        f"{SNAPSHOT}_wb_countries_page_*.json",

    "world_bank_population":
        f"{SNAPSHOT}_wb_population_{START}_{END}_page_*.json",

    "who_gho":
        f"{SNAPSHOT}_who_gho_{START}_{END}_page_*.json"
}


def profile_all_sources():

    if not verify_manifest(RAW):
        raise RuntimeError("Raw data integrity check failed")

    manifest = {
        row["file"]: row
        for row in read_manifest(RAW)
    }

    summary = [
        "# Data Quality Report",
        "",
        "## API Sources - Before Cleaning",
        "",
        "| Source | Rows | Columns | Duplicates |",
        "|---|---:|---:|---:|"
    ]

    total_rows = 0

    for source_name, pattern in SOURCES.items():

        print(f"\n--- {source_name.upper()} ---")

        files = sorted(RAW.glob(pattern))

        if not files:
            raise FileNotFoundError(
                f"No files found for {source_name}"
            )

        frames = []

        for file in files:

            df = load_data(file)

            record = manifest.get(file.name)

            if record is None:
                raise ValueError(
                    f"Unregistered file: {file.name}"
                )

            if len(df) != int(record["rows"]):
                raise ValueError(
                    f"Row count mismatch: {file.name}"
                )

            frames.append(df)

        combined = pd.concat(
            frames,
            ignore_index=True
        )

        result = generate_report(
            combined,
            source_name,
            REPORTS / "profiling"
        )

        total_rows += result["rows"]

        summary.append(
            f"| {source_name} "
            f"| {result['rows']} "
            f"| {result['columns']} "
            f"| {result['duplicates']} |"
        )

    summary.extend([
        "",
        f"Total API records: {total_rows}",
        "",
        "## Detailed Reports",
        ""
    ])

    for source_name in SOURCES:

        summary.append(
            f"- [{source_name}]"
            f"(profiling/{source_name}_quality_report.md)"
        )

    summary.extend([
        "",
        "WHO Disease Outbreak News profiling "
        "will be added after scraping.",
        "",
        "These statistics describe raw API records, "
        "not the final cleaned outbreak dataset."
    ])

    REPORTS.mkdir(parents=True, exist_ok=True)

    report_path = REPORTS / "data_quality_report.md"

    report_path.write_text(
        "\n".join(summary),
        encoding="utf-8"
    )

    print("\n--- PROFILING COMPLETED ---")
    print(f"Total API records: {total_rows}")
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    profile_all_sources()
