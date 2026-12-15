
import re
import unicodedata
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as file:
    CONFIG = yaml.safe_load(file)

INTERIM = ROOT / CONFIG["paths"]["interim"]
REPORTS = ROOT / CONFIG["paths"]["reports"]


TARGET_PATTERNS = {
    "cholera": r"\bcholera\b",
    "measles": r"\bmeasles\b",
    "dengue": r"\bdengue\b",
    "mpox": r"\b(?:mpox|monkeypox)\b"
}


PROTECTED_NAMES = [
    "United Kingdom of Great Britain and Northern Ireland",
    "Trinidad and Tobago",
    "Bosnia and Herzegovina",
    "Antigua and Barbuda",
    "Saint Kitts and Nevis",
    "Saint Vincent and the Grenadines",
    "Sao Tome and Principe"
]


def normalize_text(text):

    if pd.isna(text):
        return ""

    text = unicodedata.normalize(
        "NFKC", str(text)
    )

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def split_title(title):

    title = normalize_text(title)

    parts = re.split(
        r"\s+-\s*|-\s+|\s*[–—]\s*",
        title,
        maxsplit=1
    )

    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()

    # Handle separators without spaces.
    parts = re.split(
        r"(?<=[a-z)])-(?=[A-Z])",
        title,
        maxsplit=1
    )

    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()

    return title, ""


def classify_scope(location):

    location = normalize_text(location)

    if not location:
        return "unknown"

    if re.search(
        r"\b(global|multi.country|multiple countries|"
        r"region|hemisphere|worldwide)\b",
        location,
        flags=re.IGNORECASE
    ):
        return "regional_or_global"

    return "country_candidate"


def split_countries(location):

    location = normalize_text(location)

    protected = {}

    for index, name in enumerate(PROTECTED_NAMES):

        token = f"PROTECTEDCOUNTRY{index}"

        if re.search(
            re.escape(name),
            location,
            flags=re.IGNORECASE
        ):

            location = re.sub(
                re.escape(name),
                token,
                location,
                flags=re.IGNORECASE
            )

            protected[token] = name

    countries = re.split(
        r"\s+(?:and|&)\s+|[,;]",
        location,
        flags=re.IGNORECASE
    )

    results = []

    for country in countries:

        for token, name in protected.items():
            country = country.replace(token, name)

        country = re.sub(
            r"^the\s+",
            "",
            country.strip(),
            flags=re.IGNORECASE
        )

        if country and country not in results:
            results.append(country)

    return results


def detect_target_diseases(text):

    text = normalize_text(text)

    matches = []

    for disease, pattern in TARGET_PATTERNS.items():

        if re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        ):
            matches.append(disease)

    return "|".join(matches)


def process_reports(df):

    results = []

    for _, row in df.iterrows():

        title = row["title_raw"]

        disease, location = split_title(title)

        scope = classify_scope(location)

        targets = detect_target_diseases(disease)

        if scope == "country_candidate":
            countries = split_countries(location)
        else:
            countries = []

        country_count = len(countries)

        if not countries:
            countries = [None]

        for country in countries:

            record = row.to_dict()

            record.update({
                "disease_raw": disease,
                "location_raw": location,
                "country_raw": country,
                "scope_type": scope,
                "country_count": country_count,
                "is_multi_country": country_count > 1,
                "target_diseases": targets
            })

            results.append(record)

    return pd.DataFrame(results)


def main():

    input_path = INTERIM / "outbreaks_raw.csv"

    df = pd.read_csv(input_path)

    if df.empty:
        raise ValueError("No outbreak reports found")

    processed = process_reports(df)

    output_path = INTERIM / "outbreaks_text.csv"

    processed.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig"
    )

    multi = processed[
        processed["is_multi_country"]
    ]

    review = processed[
        processed["scope_type"] != "country_candidate"
    ]

    review.to_csv(
        INTERIM / "outbreaks_scope_review.csv",
        index=False,
        encoding="utf-8-sig"
    )

    multi_count = multi["report_id"].nunique()

    review_count = review["report_id"].nunique()

    extra_rows = len(processed) - len(df)

    REPORTS.mkdir(parents=True, exist_ok=True)

    report_lines = [
        "# Text Processing Report",
        "",
        f"- Original reports: {len(df)}",
        f"- Rows after country splitting: {len(processed)}",
        f"- Multi-country reports: {multi_count}",
        f"- Additional rows: {extra_rows}",
        f"- Unresolved geographic scope: {review_count}",
        "",
        "## Rules",
        "",
        "- Preserve original titles and report IDs.",
        "- Normalize whitespace and Unicode characters.",
        "- Handle inconsistent dash separators.",
        "- Protect country names containing 'and'.",
        "- Split explicitly named countries.",
        "- Detect target diseases using regular expressions.",
        "- Do not assign countries to global reports.",
        "- Country candidates require cleaning and validation.",
        "",
        "## Reconciliation",
        "",
        f"{len(df)} + {extra_rows} = {len(processed)}"
    ]

    report_path = REPORTS / "text_processing_report.md"

    report_path.write_text(
        "\n".join(report_lines),
        encoding="utf-8"
    )

    print("\n--- TEXT PROCESSING SUMMARY ---")
    print(f"Original reports: {len(df)}")
    print(f"Processed rows: {len(processed)}")
    print(f"Multi-country reports: {multi_count}")
    print(f"Additional rows: {extra_rows}")
    print(f"Unresolved scope: {review_count}")
    print(f"Columns: {len(processed.columns)}")

    print("\n--- MULTI-COUNTRY EXAMPLES ---")

    print(
        multi[
            ["report_id", "disease_raw", "country_raw"]
        ].to_string(index=False)
    )

    print("\n--- SCOPE SUMMARY ---")

    print(processed["scope_type"].value_counts())

    print(f"\nSaved: {output_path}")
    print("TEXT PROCESSING COMPLETED")


if __name__ == "__main__":
    main()
