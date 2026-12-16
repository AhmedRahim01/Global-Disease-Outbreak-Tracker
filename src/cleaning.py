
import re
import unicodedata
from pathlib import Path

import pandas as pd
import yaml

from rapidfuzz import fuzz, process
from src.profiling import load_data

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as file:
    CONFIG = yaml.safe_load(file)

RAW = ROOT / CONFIG["paths"]["raw"]
INTERIM = ROOT / CONFIG["paths"]["interim"]
REJECTED = ROOT / CONFIG["paths"]["rejected"]
REPORTS = ROOT / CONFIG["paths"]["reports"]

SNAPSHOT = CONFIG["snapshot_date"]
THRESHOLD = CONFIG["cleaning"]["fuzzy_threshold"]


COUNTRY_EXCEPTIONS = {
    "Kingdom of Saudi Arabia": "SAU",
    "United Republic of Tanzania": "TZA",
    "United States of America": "USA",
    "United Kingdom of Great Britain and Northern Ireland": "GBR",
    "Democratic Republic of the Congo": "COD",
    "Republic of the Congo": "COG",
    "Congo": "COG",
    "Iran (Islamic Republic of)": "IRN",
    "Plurinational State of Bolivia": "BOL",
    "Bolivia": "BOL",
    "Viet Nam": "VNM",
    "Northern China": "CHN",
    "Republic of Korea": "KOR",
    "Egypt": "EGY",
    "La Réunion": "REU",
    "Mayotte": "MYT",
    "Timor-Leste": "TLS"
}


DISEASE_RULES = [
    (r"\b(?:mpox|monkeypox)\b", "Mpox"),
    (r"\bcholera\b", "Cholera"),
    (r"\bmeasles\b", "Measles"),
    (r"\bdengue\b", "Dengue"),
    (r"\bchikungunya\b", "Chikungunya"),
    (r"\bmarburg\b", "Marburg Virus Disease"),
    (r"\b(?:ebola|ebolavirus)\b", "Ebola Virus Disease"),
    (r"\bsudan virus disease\b", "Ebola Virus Disease"),
    (r"\b(?:mers|middle east respiratory syndrome)\b", "MERS"),
    (r"\bavian influenza\b", "Avian Influenza"),
    (r"\binfluenza\b", "Influenza"),
    (r"\b(?:polio|poliovirus|poliomyelitis|cvdpv2)\b", "Polio"),
    (r"\bnipah\b", "Nipah Virus Infection"),
    (r"\byellow fever\b", "Yellow Fever"),
    (r"\brift valley fever\b", "Rift Valley Fever"),
    (r"\bmeningococcal\b", "Meningococcal Disease"),
    (r"\bfungal meningitis\b", "Fungal Meningitis"),
    (r"\bpneumococcal meningitis\b", "Pneumococcal Meningitis"),
    (r"\bhepatitis e\b", "Hepatitis E"),
    (r"\btyphoid fever\b", "Typhoid Fever"),
    (r"\bshigellosis\b", "Shigellosis"),
    (r"\boropouche\b", "Oropouche Virus Disease"),
    (r"\bmalaria\b", "Malaria"),
    (r"\bbotulism\b", "Botulism"),
    (r"\bdiphtheria\b", "Diphtheria"),
    (r"\brabies\b", "Rabies"),
    (r"\banthrax\b", "Anthrax"),
    (r"\bzika\b", "Zika Virus Disease"),
    (r"\bcovid[- ]?19\b", "COVID-19"),
    (r"\bwest nile\b", "West Nile Virus"),
    (r"\benterovirus\b", "Enterovirus Infection"),
    (r"\bwestern equine encephalitis\b", "Western Equine Encephalitis")
]


def clean_text(value):

    if pd.isna(value):
        return ""

    return re.sub(
        r"\s+", " ", str(value)
    ).strip()


def normalize_name(value):

    value = clean_text(value)

    value = unicodedata.normalize(
        "NFKD", value
    )

    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    value = value.casefold()

    value = re.sub(
        r"[^\w\s]", " ", value
    )

    value = re.sub(
        r"^the\s+", "", value
    )

    return re.sub(
        r"\s+", " ", value
    ).strip()


def normalize_disease(value):

    value = clean_text(value)

    if not value:
        return ""

    matches = []

    for pattern, disease in DISEASE_RULES:

        if re.search(
            pattern, value, re.IGNORECASE
        ):

            # Keep avian influenza separate.
            if (
                disease == "Influenza"
                and "Avian Influenza" in matches
                and "coinfection" not in value.lower()
            ):
                continue

            if disease not in matches:
                matches.append(disease)

    if matches:
        return " | ".join(matches)

    return value.title()


def load_country_reference():

    files = sorted(
        RAW.glob(
            f"{SNAPSHOT}_wb_countries_page_*.json"
        )
    )

    if not files:
        raise FileNotFoundError(
            "World Bank country files not found"
        )

    df = pd.concat(
        [load_data(file) for file in files],
        ignore_index=True
    )

    original_count = len(df)

    # Remove regional aggregates.
    df = df[
        df["region.value"].notna()
        & (
            df["region.value"].str.lower()
            != "aggregates"
        )
    ].copy()

    df = df[
        df["id"].astype(str).str.fullmatch(
            r"[A-Z]{3}", na=False
        )
    ].copy()

    if df["id"].duplicated().any():
        raise ValueError(
            "Duplicate World Bank country codes"
        )

    reference = df[
        ["id", "name", "region.value", "incomeLevel.value"]
    ].rename(columns={
        "id": "country_code",
        "name": "country",
        "region.value": "region",
        "incomeLevel.value": "income_group"
    })

    excluded = original_count - len(reference)

    return reference, excluded


def match_country(value, reference):

    key = normalize_name(value)

    aliases = {
        normalize_name(name): code
        for name, code in COUNTRY_EXCEPTIONS.items()
    }

    names = reference.set_index(
        "country_code"
    )["country"].to_dict()

    normalized = {
        code: normalize_name(name)
        for code, name in names.items()
    }

    # First: reviewed manual exceptions.
    if key in aliases:

        code = aliases[key]

        if code in names:
            return code, "manual_exception", 100

        # Do not substitute another country
        # when the reference code is unavailable.
        return None, "reference_code_missing", 0

    # Second: exact normalized match.
    exact = [
        code for code, name in normalized.items()
        if name == key
    ]

    if len(exact) == 1:
        return exact[0], "exact", 100

    # Third: fuzzy suggestions for human review.
    if not key:
        return None, "missing_country", 0

    best = process.extractOne(
        key,
        normalized,
        scorer=fuzz.ratio
    )

    if best is None:
        return None, "unmatched", 0

    _, score, code = best

    if score >= THRESHOLD:
        return code, "fuzzy_review_required", round(score, 2)

    return code, "low_similarity", round(score, 2)


def clean_reports(df, reference):

    accepted = []
    rejected = []
    review = []
    changes = []
    seen = set()

    names = reference.set_index(
        "country_code"
    )["country"].to_dict()

    def log_change(record, step, column, before, after, rule):

        changes.append({
            "report_id": record["report_id"],
            "text_row_id": record["text_row_id"],
            "step": step,
            "column": column,
            "rule": rule,
            "rows_affected": 1,
            "before": before,
            "after": after
        })

    def reject(record, reason):

        record = record.copy()
        record["reject_reason"] = reason
        rejected.append(record)

        log_change(
            record, "reject", "row",
            "retained for processing",
            "rejected", reason
        )

    for index, (_, row) in enumerate(
        df.iterrows(), start=1
    ):

        record = row.to_dict()
        record["text_row_id"] = index

        raw_disease = clean_text(
            record.get("disease_raw")
        )

        disease = normalize_disease(raw_disease)

        record["disease"] = disease

        if raw_disease != disease:
            log_change(
                record,
                "disease_normalization",
                "disease",
                raw_disease,
                disease,
                "Disease vocabulary and regex rules"
            )

        if not disease:
            reject(record, "missing_disease")
            continue

        if record["scope_type"] != "country_candidate":

            reject(
                record,
                "unresolved_geographic_scope"
            )

            continue

        country_raw = clean_text(
            record.get("country_raw")
        )

        if not country_raw:

            reject(
                record, "missing_country"
            )

            continue

        code, method, score = match_country(
            country_raw, reference
        )

        record["match_method"] = method
        record["match_score"] = score

        # Never accept an unreviewed fuzzy match.
        if method not in (
            "exact", "manual_exception"
        ):

            review.append({
                "report_id": record["report_id"],
                "text_row_id": index,
                "country_raw": country_raw,
                "suggested_country": names.get(code, ""),
                "suggested_code": code,
                "similarity_score": score,
                "status": method
            })

            reject(record, method)
            continue

        record["country_code"] = code
        record["country"] = names[code]

        if country_raw != names[code]:

            log_change(
                record,
                "country_normalization",
                "country",
                country_raw,
                names[code],
                method
            )

        log_change(
            record,
            "country_code_assignment",
            "country_code",
            "",
            code,
            method
        )

        key = (
            record["report_id"],
            code
        )

        if key in seen:

            reject(
                record,
                "duplicate_report_country"
            )

            continue

        seen.add(key)
        accepted.append(record)

    return (
        pd.DataFrame(accepted),
        pd.DataFrame(rejected),
        pd.DataFrame(review, columns=[
            "report_id",
            "text_row_id",
            "country_raw",
            "suggested_country",
            "suggested_code",
            "similarity_score",
            "status"
        ]),
        pd.DataFrame(changes)
    )


def main():

    INTERIM.mkdir(
        parents=True, exist_ok=True
    )

    REJECTED.mkdir(
        parents=True, exist_ok=True
    )

    REPORTS.mkdir(
        parents=True, exist_ok=True
    )

    df = pd.read_csv(
        INTERIM / "outbreaks_text.csv"
    )

    reference, excluded = load_country_reference()

    clean, rejects, review, changes = clean_reports(
        df, reference
    )

    if len(df) != len(clean) + len(rejects):
        raise ValueError(
            "Row reconciliation failed"
        )

    clean.to_csv(
        INTERIM / "outbreaks_clean.csv",
        index=False,
        encoding="utf-8-sig"
    )

    rejects.to_csv(
        REJECTED / "outbreaks_rejected.csv",
        index=False,
        encoding="utf-8-sig"
    )

    reference.to_csv(
        INTERIM / "countries_reference.csv",
        index=False,
        encoding="utf-8-sig"
    )

    review.to_csv(
        REPORTS / "country_match_review.csv",
        index=False,
        encoding="utf-8-sig"
    )

    changes.to_csv(
        REPORTS / "cleaning_changelog.csv",
        index=False,
        encoding="utf-8-sig"
    )

    exceptions = pd.DataFrame([
        {
            "original_name": name,
            "country_code": code,
            "available_in_reference":
                code in set(reference["country_code"])
        }
        for name, code in COUNTRY_EXCEPTIONS.items()
    ])

    exceptions.to_csv(
        INTERIM / "country_name_exceptions.csv",
        index=False,
        encoding="utf-8-sig"
    )

    synonyms = df[["disease_raw"]].drop_duplicates().copy()

    synonyms["standard_disease"] = (
        synonyms["disease_raw"].apply(
            normalize_disease
        )
    )

    synonyms.to_csv(
        INTERIM / "disease_synonyms.csv",
        index=False,
        encoding="utf-8-sig"
    )

    report = [
        "# Data Cleaning Report",
        "",
        f"- Input rows: {len(df)}",
        f"- Clean rows: {len(clean)}",
        f"- Rejected rows: {len(rejects)}",
        f"- Country reference rows: {len(reference)}",
        f"- Excluded reference records: {excluded}",
        f"- Country matches requiring review: {len(review)}",
        f"- Fuzzy review threshold: {THRESHOLD}",
        "",
        "## Missing Value Policy",
        "",
        "- Never invent missing countries or diseases.",
        "- Preserve rejected records with explicit reasons.",
        "- Leave unresolved geographic scopes unassigned.",
        "- Do not automatically accept fuzzy matches.",
        "- Do not impute missing population or health values.",
        "- Preserve raw titles and report IDs.",
        "- Preserve multiple disease labels separated by |.",
        "",
        "## Reconciliation",
        "",
        f"{len(df)} = {len(clean)} + {len(rejects)}",
        "",
        "## Rejection Reasons",
        ""
    ]

    if not rejects.empty:

        for reason, count in (
            rejects["reject_reason"].value_counts().items()
        ):

            report.append(
                f"- {reason}: {count}"
            )

    (REPORTS / "cleaning_report.md").write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\n--- CLEANING SUMMARY ---")
    print(f"Input rows: {len(df)}")
    print(f"Clean rows: {len(clean)}")
    print(f"Rejected rows: {len(rejects)}")
    print(f"World Bank reference countries/economies: {len(reference)}")
    print(f"Excluded reference records: {excluded}")
    print(f"Country matches requiring review: {len(review)}")
    print(f"Cleaning changes: {len(changes)}")

    print("\n--- MATCH METHODS ---")

    if not clean.empty:
        print(clean["match_method"].value_counts())

    print("\n--- REJECTION REASONS ---")

    if not rejects.empty:
        print(rejects["reject_reason"].value_counts())

    print("\n--- COUNTRY MATCH REVIEW ---")

    if not review.empty:
        print(review.to_string(index=False))
    else:
        print("No unresolved country candidates")

    print("\n--- ROW RECONCILIATION ---")
    print(f"{len(df)} = {len(clean)} + {len(rejects)}")

    print("\nCLEANING COMPLETED")


if __name__ == "__main__":
    main()
