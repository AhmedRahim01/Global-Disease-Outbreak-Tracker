
import json
import argparse
from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def load_data(file_path):
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension == ".csv":
        return pd.read_csv(path)

    elif extension == ".xlsx":
        return pd.read_excel(path)

    elif extension == ".json":
        with open(path, encoding="utf-8-sig") as file:
            data = json.load(file)

        # WHO OData API
        if isinstance(data, dict) and "value" in data:
            return pd.json_normalize(data["value"])

        # World Bank API
        if (
            isinstance(data, list)
            and len(data) == 2
            and isinstance(data[0], dict)
            and "pages" in data[0]
            and isinstance(data[1], list)
        ):
            return pd.json_normalize(data[1])

        return pd.json_normalize(data)

    else:
        raise ValueError(
            f"Unsupported file format: {extension}"
        )


def profile_dataframe(df):
    profile = {
        "rows": len(df),
        "columns": len(df.columns),
        "duplicates": int(df.duplicated().sum()),
        "missing_values": {},
        "data_types": {},
        "numeric_ranges": {}
    }

    for column in df.columns:
        missing = int(df[column].isna().sum())

        profile["missing_values"][column] = {
            "count": missing,
            "percentage": round(
                missing / len(df) * 100, 2
            ) if len(df) else 0
        }

        profile["data_types"][column] = str(
            df[column].dtype
        )

    numeric_columns = df.select_dtypes(
        include="number"
    ).columns

    for column in numeric_columns:
        values = df[column].dropna()

        profile["numeric_ranges"][column] = {
            "min": float(values.min())
            if not values.empty else None,

            "max": float(values.max())
            if not values.empty else None,

            "mean": float(values.mean())
            if not values.empty else None
        }

    return profile


def generate_report(df, source_name, output_dir=REPORTS):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    figures_dir = output_dir / "figures"
    figures_dir.mkdir(exist_ok=True)

    profile = profile_dataframe(df)

    report_path = output_dir / (
        f"{source_name}_quality_report.md"
    )

    lines = [
        "# Data Quality Report",
        "",
        f"Source: {source_name}",
        "",
        "## Dataset Overview",
        "",
        f"- Rows: {profile['rows']}",
        f"- Columns: {profile['columns']}",
        f"- Duplicate rows: {profile['duplicates']}",
        "",
        "## Missing Values",
        "",
        "| Column | Missing | Percentage |",
        "|---|---:|---:|"
    ]

    for column, values in profile["missing_values"].items():
        lines.append(
            f"| {column} | {values['count']} | "
            f"{values['percentage']}% |"
        )

    lines.extend([
        "",
        "## Data Types",
        "",
        "| Column | Type |",
        "|---|---|"
    ])

    for column, dtype in profile["data_types"].items():
        lines.append(f"| {column} | {dtype} |")

    lines.extend([
        "",
        "## Numeric Ranges",
        "",
        "| Column | Min | Max | Mean |",
        "|---|---:|---:|---:|"
    ])

    for column, values in profile["numeric_ranges"].items():
        lines.append(
            f"| {column} | {values['min']} | "
            f"{values['max']} | {values['mean']} |"
        )

    report_path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    if len(df.columns):
        missing = (
            df.isna().mean() * 100
        ).fillna(0).sort_values()

        ax = missing.plot(
            kind="barh",
            figsize=(10, 6)
        )

        ax.set_title(
            f"Missing Values - {source_name}"
        )

        ax.set_xlabel("Missing Values (%)")
        ax.set_ylabel("Columns")

        plt.tight_layout()

        plt.savefig(
            figures_dir / f"{source_name}_missing.png",
            dpi=150
        )

        plt.close()

    print(f"Rows: {profile['rows']}")
    print(f"Columns: {profile['columns']}")
    print(f"Duplicate rows: {profile['duplicates']}")
    print(f"Report saved: {report_path}")

    return profile


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("file")
    parser.add_argument("--source", required=True)

    args = parser.parse_args()

    df = load_data(args.file)
    generate_report(df, args.source)
