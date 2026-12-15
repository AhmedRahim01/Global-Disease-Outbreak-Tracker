<div align="center">

# 🌐 OUTBREAK ATLAS

### Global Disease Outbreak Tracker

**From raw public-health reports to reproducible country-week analytics.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C)
![Project](https://img.shields.io/badge/Data%20Wrangling-Project%2006-0F766E)

**2023–2025 reporting window · Snapshot: 14 December 2026**

[Overview](#overview) · [Architecture](#pipeline-architecture) · [Dashboard](#dashboard) · [Run locally](#run-locally) · [Team](#team-and-contributions)

</div>

---

## Overview

Outbreak Atlas is an academic data wrangling project that combines published WHO Disease Outbreak News reports with World Bank country and population data and WHO Global Health Observatory indicators. The pipeline preserves raw snapshots, documents transformations, validates joins, and produces a country-week dataset for interactive exploration.

The aim is not simply to display charts: every accepted record can be followed through the original source, text processing, cleaning, integration, and aggregation stages. Cached source files allow the pipeline to be rebuilt without fetching live data.

> **Interpretation:** Counts represent published outbreak reports and their country associations, not confirmed cases, deaths, disease incidence, or real-time surveillance coverage. The project is an educational analysis, not a clinical or public-health decision system.

### Snapshot at a glance

| Raw registered files | Original WHO reports | Accepted report-country rows | Final country-week rows | Final columns |
| :---: | :---: | :---: | :---: | :---: |
| **363** | **154** | **132** | **131** | **52** |

| Coverage | Recorded result |
| --- | ---: |
| Countries in accepted dataset | 59 |
| Distinct accepted report IDs | 129 |
| Missing population values after integration | 0 |
| Missing MCV1 values after integration | 0 |
| Validation checks passed | 29 / 29 |
| Unit tests passed (local demonstration) | 41 / 41 |
| Recorded successful pipeline runtime | 15.38 seconds |

These are results from the December 2026 project snapshot and local demonstration, not live CI badges or a performance guarantee. Runtime depends on hardware and environment.

## Dashboard

### 01 / Outbreak analytics

![Actual dashboard: weekly reports, top diseases and income groups](docs/images/overview.png)

The Overview page supports country, disease, year, week and income-group filters. It presents weekly report trends, disease frequencies and the distribution of report-country records across income groups.

<details>
<summary><b>Explore country rankings and target diseases</b></summary>

![Actual dashboard: country rankings and target disease counts](docs/images/geography.png)

</details>

### 02 / Source provenance

![Actual dashboard: original sources and raw manifest](docs/images/sources.png)

Inspect source URLs, retrieval timestamps, raw-file metadata and SHA-256 fingerprints. Compare expected and computed hashes to detect changes in registered raw files. Profiling reports document schema, missing values, duplicates and numeric ranges.

### 03 / Cleaning and exceptions

![Actual dashboard: rejected rows and reasons](docs/images/cleaning.png)

The workflow splits explicitly named multi-country reports, standardizes disease labels, maps country names to reference codes, and records rejection reasons rather than silently dropping records.

<details>
<summary><b>Inspect country-code exceptions and unresolved matches</b></summary>

![Actual dashboard: country matching and reference-code review](docs/images/country-matching.png)

</details>

### 04 / Country-week transformation

![Actual dashboard: final dataset and transformation metrics](docs/images/weekly-dataset.png)

The final table groups accepted records by country code, ISO year and ISO week. Disease-specific counts are pivoted into separate columns.

### 05 / Visual analysis and quality

![Actual dashboard: income groups, missingness, population distribution and merge coverage](docs/images/quality-charts.png)

The six pipeline figures cover weekly report trends, top diseases, income groups, missing values before and after cleaning, population distribution, and merge-key coverage.

## Pipeline architecture

```mermaid
flowchart TD
    A[WHO Disease Outbreak News] --> D[Cached raw snapshots]
    B[WHO Global Health Observatory] --> D
    C[World Bank APIs] --> D
    D --> E[Manifest and source profiling]
    E --> F[Text extraction and multi-country split]
    F --> G[Country and disease normalization]
    G --> H[Accepted records]
    G --> R[Rejected rows and reasons]
    H --> I[Left joins with reference data]
    E --> I
    I --> J[ISO country-week aggregation and pivot]
    J --> K[Validation and figures]
    K --> L[Streamlit dashboard]
    R --> L
```

### Data lineage

| Stage | Recorded rows | What happens |
| --- | ---: | --- |
| Original reports | 154 | Extract published WHO reports in the selected period |
| Expanded records | 158 | Split four reports mentioning two explicitly named locations |
| Accepted records | 132 | Retain rows with usable country mappings |
| Rejected records | 26 | Preserve 24 unresolved geographic scopes and 2 missing reference codes separately |
| Integrated records | 132 | Attach country, population and health information without losing accepted rows |
| Final country-week table | 131 | Aggregate records by country and ISO week; retain the report count |

`154 → 158 → 132 → 132 → 131` describes different data grains, not a decline in actual disease cases. The sum of weekly report counts remains 132.

### Data sources

| Source | Data used | Official reference |
| --- | --- | --- |
| WHO Disease Outbreak News | Report IDs, titles, publication dates, article text | [WHO DON](https://www.who.int/emergencies/disease-outbreak-news) |
| WHO Global Health Observatory | MCV1: first-dose measles-containing vaccine coverage | [WHO GHO OData API](https://www.who.int/data/gho/info/gho-odata-api) |
| World Bank Countries API | Economy codes and country reference attributes | [Country API](https://api.worldbank.org/v2/country?format=json) |
| World Bank Population API | Annual total population, indicator `SP.POP.TOTL` | [Population indicator](https://data.worldbank.org/indicator/SP.POP.TOTL) |

The snapshot includes cached JSON and HTML files. Raw source metadata and SHA-256 fingerprints are registered in the manifest. Regional/global aggregates are excluded from the country reference used for joins; reference-only keys are not failed outbreak joins.

### Integration strategy

| Merge | Key | Cardinality |
| --- | --- | --- |
| Country reference | `country_code` | Many-to-one |
| Annual population | `country_code` + calendar year | Many-to-one |
| Annual health indicator | `country_code` + calendar year | Many-to-one |

Left joins preserve accepted outbreak rows. Country names may be matched directly or through reviewed manual exceptions. Fuzzy matching is used for review suggestions, not automatic acceptance. La Réunion and Mayotte have known codes but are excluded because those codes are absent from the selected reference.

The final aggregation uses `country_code`, `iso_year` and `iso_week`. ISO week 1 of 2025 begins on 30 December 2024. Annual indicators in the final weekly output use ISO year.

## Repository structure

```text
Global-Disease-Outbreak-Tracker/
├── app.py                       # Streamlit dashboard
├── src/
│   ├── manifest.py               # Raw-file registration and hashing
│   ├── profiling.py              # Dataset profiling
│   ├── profile_sources.py        # Source-level profiling
│   ├── api.py                    # API acquisition
│   ├── integration.py            # Reference-data preparation and joins
│   ├── scraper.py                # Web acquisition
│   ├── who_articles.py           # WHO report collection
│   ├── text_processing.py        # Title parsing and multi-country expansion
│   ├── cleaning.py               # Country and disease normalization
│   ├── transformation.py         # ISO weeks, aggregation and pivoting
│   ├── visualization.py          # Pipeline charts
│   ├── validation.py             # Quality checks
│   └── pipeline.py               # Reproducible offline workflow
├── data/                        # Raw, interim, rejected and final data
├── reports/                     # Profiling and quality evidence
├── logs/                        # Recorded execution evidence
├── tests/                       # Unit tests
├── .streamlit/                  # Dashboard configuration
├── docs/images/                 # Actual dashboard screenshots for this README
├── requirements.txt             # Project dependencies
└── README.md
```

The tree highlights primary files; it is not an exhaustive inventory. Preserve the configuration, source snapshots and any additional project files when cloning or packaging.

## Run locally

### 1. Clone the shared repository

Copy the HTTPS clone URL from the team's GitHub repository and run:

```bash
git clone <YOUR_REPOSITORY_URL>
cd Global-Disease-Outbreak-Tracker
```

### 2. Create a Python environment

Windows PowerShell (run from the repository root):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Use the project's existing Python environment if it is already configured. Keep the cached `data/raw` directory intact; the offline pipeline requires the original snapshots and manifest. If the requirements file does not cover dashboard dependencies, install them in a separate dashboard environment:

```powershell
python -m venv .dashboard-venv
.\.dashboard-venv\Scripts\python.exe -m pip install -r requirements.txt
.\.dashboard-venv\Scripts\python.exe -m pip install streamlit plotly
```

### 3. Verify and rebuild from cached data

```powershell
.\.venv\Scripts\python.exe -m src.manifest
.\.venv\Scripts\python.exe -m src.pipeline
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m src.validation
```

The pipeline uses saved raw files and blocks new HTTP requests during its offline rebuild. It regenerates derived outputs and logs. For a live offline demonstration, disconnect the network before rebuilding. Do not run fresh acquisition scripts if the goal is to reproduce the frozen snapshot.

### 4. Launch the dashboard

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
.\.dashboard-venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

Open **http://127.0.0.1:8503** locally. This is a local address, not a public deployment. If your original `.venv` also has the dashboard dependencies, it can be used instead.

## Quality assurance

- Raw-file SHA-256 verification and original snapshot preservation.
- Explicit reconciliation of expanded, accepted and rejected records.
- Reference-code and merge-cardinality checks.
- Unique country-week keys and valid ISO dates.
- Population and vaccination indicator validity checks.
- Recorded rejection reasons, change history and report-to-source links.
- Unit tests and end-to-end pipeline validation.

To demonstrate lineage, select a country-week in Traceability, open a linked report, and inspect the original snapshot and transformation evidence. Re-run the checks above to establish the current checkout's results rather than assuming historical results still apply.

## Team and contributions

Six technical workstreams form one shared project. The line counts below are the non-empty lines of the primary Python files reported by the team's local packaging command; tests, dashboard code and shared files are excluded. They describe module size, not verified individual authorship or effort.

| Role | Responsibility | Primary files in `src/` | Lines |
| --- | --- | --- | ---: |
| Person 1 | Data Sources & Profiling | `manifest.py`, `profiling.py`, `profile_sources.py` | 366 |
| Person 2 | API & Integration | `api.py`, `integration.py` | 632 |
| Person 3 | Web Scraping & Text Processing | `scraper.py`, `who_articles.py`, `text_processing.py` | 689 |
| Person 4 | Data Cleaning | `cleaning.py` | 463 |
| Person 5 | Transformation & Visualization | `transformation.py`, `visualization.py` | 510 |
| Person 6 | Validation & Pipeline | `validation.py`, `pipeline.py` | 518 |
| **Total** | **13 primary modules** | | **3,178** |

### Contribution workflow

1. The repository owner creates one shared GitHub repository and invites team members as collaborators.
2. Each member clones it, configures their own Git identity, and creates a descriptive feature branch.
3. Members review their assigned module, make their own genuine changes, run relevant tests, and commit only the files they actually changed.
4. Push the branch and open a pull request with a short description of changes and evidence of testing.
5. Review, resolve conflicts and merge into the shared main branch. Preserve the original commit history; do not fabricate or reassign authorship.

Example (replace the branch and file names for your own work):

```bash
git switch -c feature/person-4-cleaning
git add src/cleaning.py
git diff --cached
git commit -m "Improve and verify country matching rules"
git push -u origin feature/person-4-cleaning
```

Commit messages must describe actual changes. If a file is already identical to the main branch, Git will correctly report no changes; copying identical code does not create a new contribution.

### Repository hygiene

Keep raw data needed for reproducibility, configuration, code, documentation, tests and relevant outputs under version control where permitted. Exclude local environments (`.venv/`, `.dashboard-venv/`), caches (`__pycache__/`), credentials, `.env` files, and private machine-specific artifacts. Check data size and source terms before publishing; retain a manifest and legitimate access instructions if a source snapshot cannot be redistributed. Do not publish personal tokens or private contact information.

## Limitations

The dataset is limited to published WHO outbreak reports within the selected window. Reporting frequency differs across countries and time. Some geographic scopes cannot be mapped to a single country, and some places lack reference coverage. Report counts do not measure population risk or case counts. Annual indicators are contextual attributes, not causal explanations for outbreaks. Missingness after cleaning describes the accepted subset rather than proving the raw sources are complete.

---

<div align="center">

**OUTBREAK ATLAS** · Global Health Data Lab · Data Wrangling Project 06

Built for reproducible research, transparent data processing and collaborative academic demonstration.

</div>
