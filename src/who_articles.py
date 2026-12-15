
import argparse
import json
import re
import time
from urllib.parse import quote

import pandas as pd
import requests
from bs4 import BeautifulSoup

from src.scraper import (
    ROOT,
    RAW,
    CONFIG,
    SNAPSHOT,
    SESSION,
    AGENT,
    DELAY,
    TIMEOUT,
    configure_session,
    check_robots,
    read_cached,
    save_snapshot
)

API_URL = (
    "https://www.who.int/api/hubs/"
    "diseaseoutbreaknews"
)

ARTICLE_BASE = (
    "https://www.who.int/emergencies/"
    "disease-outbreak-news/item/"
)

START = CONFIG["date_range"]["start_year"]
END = CONFIG["date_range"]["end_year"]

INTERIM = ROOT / CONFIG["paths"]["interim"]

PAGE_SIZE = 50


def fetch_content(url, filename, robots, kind):

    if not robots.can_fetch(AGENT, url):
        raise PermissionError(
            f"Blocked by robots.txt: {url}"
        )

    if (RAW / filename).exists():
        return read_cached(filename, url)

    delay = max(
        DELAY,
        robots.crawl_delay(AGENT) or 0,
        robots.crawl_delay("*") or 0
    )

    time.sleep(delay)

    response = SESSION.get(
        url,
        timeout=TIMEOUT,
        allow_redirects=False
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"HTTP {response.status_code}: {url}"
        )

    if kind == "listing":

        data = response.json()
        rows = len(data["value"])

    else:

        soup = BeautifulSoup(
            response.content,
            "html.parser"
        )

        if not soup.find("h1"):
            raise ValueError(
                f"Article heading not found: {url}"
            )

        rows = 1

    save_snapshot(
        filename,
        url,
        response.content,
        rows,
        f"WHO DON {kind}"
    )

    print(f"Downloaded: {filename}")

    return response.content


def collect_listing(robots, sample=None):

    offset = 0
    records = []
    seen = set()
    expected_total = None

    while True:

        params = {
            "$top": PAGE_SIZE,
            "$skip": offset,
            "$count": "true",
            "$orderby":
                "PublicationDateAndTime desc,UrlName asc",
            "$select":
                "Title,UrlName,PublicationDate,PublicationDateAndTime",
            "$filter": (
                f"PublicationDateAndTime ge "
                f"{START}-01-01T00:00:00Z and "
                f"PublicationDateAndTime lt "
                f"{END + 1}-01-01T00:00:00Z"
            )
        }

        url = requests.Request(
            "GET",
            API_URL,
            params=params
        ).prepare().url

        filename = (
            f"{SNAPSHOT}_who_don_index_original_date_"
            f"{START}_{END}_{offset:05d}.json"
        )

        content = fetch_content(
            url,
            filename,
            robots,
            "listing"
        )

        data = json.loads(content)

        items = data["value"]
        total = int(data["@odata.count"])

        if expected_total is None:

            expected_total = total

        elif total != expected_total:

            raise ValueError(
                "Listing total changed during collection"
            )

        for index, item in enumerate(items):

            slug = item["UrlName"]

            if slug in seen:

                raise ValueError(
                    f"Repeated article: {slug}"
                )

            seen.add(slug)

            item["listing_file"] = filename
            item["listing_row"] = index + 1

            records.append(item)

        print(
            f"Listing records: "
            f"{len(records)}/{expected_total}"
        )

        if sample and len(records) >= sample:

            return records[:sample]

        if len(records) == expected_total:

            break

        if not items or len(records) > expected_total:

            raise ValueError(
                "Incomplete pagination"
            )

        offset += len(items)

    return records


def scrape_article(item, robots):

    slug = item["UrlName"]

    # Updated: allow parentheses in article slugs.
    if not re.fullmatch(
        r"[A-Za-z0-9_()-]+",
        slug
    ):

        raise ValueError(
            f"Unexpected article slug: {slug}"
        )

    # Updated: preserve parentheses in article URLs.
    url = ARTICLE_BASE + quote(
        slug,
        safe="()"
    )

    filename = (
        f"{SNAPSHOT}_who_article_{slug}.html"
    )

    content = fetch_content(
        url,
        filename,
        robots,
        "article"
    )

    soup = BeautifulSoup(
        content,
        "html.parser"
    )

    heading = soup.find("h1")

    if heading is None:

        raise ValueError(
            f"Missing article title: {slug}"
        )

    title = heading.get_text(
        " ",
        strip=True
    )

    date_element = soup.select_one(
        "time, .timestamp, .sf-date"
    )

    date_text = (
        date_element.get_text(
            " ",
            strip=True
        )
        if date_element
        else ""
    )

    article = (
        soup.find("main")
        or soup.find("article")
        or soup.body
    )

    if article is None:

        raise ValueError(
            f"Missing article body: {slug}"
        )

    for element in article.select(
        "script, style, nav, footer, header"
    ):

        element.decompose()

    article_text = article.get_text(
        " ",
        strip=True
    )

    return {
        "report_id": slug,
        "title_raw": title,
        "listing_title": item["Title"],
        "publication_date":
            item["PublicationDate"],
        "original_api_date": item["PublicationDateAndTime"],
        "date_text": date_text,
        "article_text": article_text,
        "source_url": url,
        "raw_file": filename,
        "listing_file":
            item["listing_file"],
        "listing_row":
            item["listing_row"]
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--sample",
        type=int,
        default=None
    )

    args = parser.parse_args()

    if args.sample is not None and args.sample < 1:

        raise ValueError(
            "Sample must be positive"
        )

    configure_session()

    robots = check_robots(API_URL)

    records = collect_listing(
        robots,
        args.sample
    )

    print(
        f"\nArticles selected: {len(records)}"
    )

    results = []

    for index, item in enumerate(records, 1):

        result = scrape_article(
            item,
            robots
        )

        results.append(result)

        print(
            f"[{index}/{len(records)}] "
            f"{result['title_raw']}"
        )

    df = pd.DataFrame(results)

    if df.empty:

        raise ValueError(
            "No articles collected"
        )

    INTERIM.mkdir(
        parents=True,
        exist_ok=True
    )

    output = INTERIM / (
        "outbreaks_sample.csv"
        if args.sample
        else "outbreaks_raw.csv"
    )

    df.to_csv(
        output,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n--- SCRAPING SUMMARY ---")
    print(f"Articles: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print(f"Saved: {output}")

    print("\nSCRAPING COMPLETED")


if __name__ == "__main__":
    main()
