
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
import yaml
from bs4 import BeautifulSoup

from src.manifest import (
    register_file,
    read_manifest,
    calculate_hash
)

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "config.yaml", encoding="utf-8") as file:
    CONFIG = yaml.safe_load(file)

RAW = ROOT / CONFIG["paths"]["raw"]
BASE_URL = CONFIG["sources"]["who_news"]
SNAPSHOT = CONFIG["snapshot_date"]

DELAY = max(
    2, CONFIG["scraping"]["delay_seconds"]
)

TIMEOUT = CONFIG["api"]["timeout"]

SESSION = requests.Session()

AGENT = "UniversityDataWranglingBot"


def configure_session():
    email = os.environ.get("WHO_CONTACT_EMAIL")

    if not email or "@" not in email:
        raise ValueError("Set WHO_CONTACT_EMAIL first")

    SESSION.headers.update({
        "User-Agent": (
            f"{AGENT}/1.0 ({email})"
        )
    })


def get_article_links(html, page_url):
    soup = BeautifulSoup(html, "html.parser")
    links = set()

    for anchor in soup.find_all("a", href=True):

        url = urljoin(page_url, anchor["href"])
        parsed = urlparse(url)

        if (
            parsed.netloc == "www.who.int"
            and "/disease-outbreak-news/item/"
            in parsed.path
        ):
            clean_url = parsed._replace(
                query="", fragment=""
            ).geturl()

            links.add(clean_url)

    return sorted(links)


def read_cached(filename, url):
    path = RAW / filename

    record = next(
        (
            row for row in read_manifest(RAW)
            if row["file"] == filename
        ),
        None
    )

    if record is None:
        raise ValueError("Unregistered cache file")

    if record["source_url"] != url:
        raise ValueError("Cache URL mismatch")

    if calculate_hash(path) != record["sha256"]:
        raise ValueError("Modified cache file")

    print(f"CACHE: {filename}")

    return path.read_bytes()


def save_snapshot(filename, url, content, rows, notes):
    path = RAW / filename

    with open(path, "xb") as file:
        file.write(content)

    register_file(
        filename=filename,
        source_url=url,
        rows=rows,
        retrieved_at_utc=datetime.now(
            timezone.utc
        ).isoformat(),
        notes=notes,
        raw_dir=RAW
    )


def check_robots(url):
    robots_url = urljoin(url, "/robots.txt")
    filename = f"{SNAPSHOT}_who_robots.txt"

    if (RAW / filename).exists():
        content = read_cached(filename, robots_url)

    else:
        response = SESSION.get(
            robots_url,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        content = response.content

        save_snapshot(
            filename,
            robots_url,
            content,
            0,
            "Robots policy; not dataset records"
        )

        time.sleep(DELAY)

    robots = RobotFileParser()

    robots.parse(
        content.decode(
            "utf-8", errors="replace"
        ).splitlines()
    )

    allowed = robots.can_fetch(AGENT, url)

    print(f"Robots allowed: {allowed}")

    if not allowed:
        raise PermissionError(
            "Scraping prohibited by robots.txt"
        )

    return robots


def fetch_listing():
    filename = f"{SNAPSHOT}_who_listing_001.html"

    if (RAW / filename).exists():
        return read_cached(filename, BASE_URL)

    robots = check_robots(BASE_URL)

    delay = max(
        DELAY,
        robots.crawl_delay(AGENT) or 0,
        robots.crawl_delay("*") or 0
    )

    time.sleep(delay)

    response = SESSION.get(
        BASE_URL,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    print(f"Status Code: {response.status_code}")

    links = get_article_links(
        response.content, BASE_URL
    )

    save_snapshot(
        filename,
        BASE_URL,
        response.content,
        len(links),
        "WHO listing page"
    )

    return response.content


def inspect_listing(html):
    soup = BeautifulSoup(html, "html.parser")

    links = get_article_links(
        html, BASE_URL
    )

    print("\n--- LISTING INSPECTION ---")
    print(f"Article links found: {len(links)}")

    for link in links[:10]:
        print(link)

    print("\n--- PAGINATION CANDIDATES ---")

    for anchor in soup.find_all("a", href=True):

        href = anchor["href"]
        text = anchor.get_text(
            " ", strip=True
        )

        if (
            "page=" in href.lower()
            or "next" in text.lower()
            or "page/" in href.lower()
        ):
            print(text, href)

    print("\n--- RELEVANT SCRIPTS ---")

    for script in soup.find_all("script", src=True):
        src = script["src"]

        if any(
            word in src.lower()
            for word in [
                "outbreak",
                "sitefinity",
                "pagination",
                "listing"
            ]
        ):
            print(src)

    if not links:
        print(
            "\nNo article links found in static HTML."
        )
        print(
            "The listing may use JavaScript."
        )

    return links


def main():
    configure_session()

    html = fetch_listing()
    inspect_listing(html)

    print("\nLISTING INSPECTION COMPLETED")


if __name__ == "__main__":
    main()
