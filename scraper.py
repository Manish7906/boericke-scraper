"""
Boericke's Homoeopathic Materia Medica Web Scraper
Jarvis.care Engineering Assignment
"""

import json
import time
import re
import os
from typing import Optional
import requests
from bs4 import BeautifulSoup

BASE_URL = "http://homeoint.org/books/boericmm/"
OUTPUT_FILE = "boericke_remedies.json"
FAILED_FILE = "failed_urls.txt"
DELAY = 0.75  # seconds between requests


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


def fetch_page(url: str, retries: int = 3) -> Optional[BeautifulSoup]:
    """
    Fetch a URL and return a BeautifulSoup object.

    Args:
        url: The URL to fetch.
        retries: Number of retry attempts on failure.

    Returns:
        BeautifulSoup object if successful, None otherwise.
    """
    for attempt in range(retries):
        try:
            response = requests.get(url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            # homeoint.org uses latin-1 encoding
            response.encoding = response.apparent_encoding or "latin-1"
            return BeautifulSoup(response.text, "html.parser")
        except Exception as e:
            if attempt == retries - 1:
                print(f"  [ERROR] Failed to fetch {url}: {e}")
                return None
            time.sleep(1)
    return None


def clean_text(text: str) -> str:
    """
    Clean extracted text: collapse whitespace and strip.

    Args:
        text: Raw text string.

    Returns:
        Cleaned text string.
    """
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch_letter_index(letter: str) -> BeautifulSoup | None:
    """
    Fetch the index page for a given letter.

    Args:
        letter: A single uppercase letter A–Z.

    Returns:
        BeautifulSoup object of the letter index page, or None on failure.
    """
    url = f"{BASE_URL}{letter.lower()}.htm"
    return fetch_page(url)


def parse_remedy_links(soup: BeautifulSoup, letter: str) -> list[dict]:
    """
    Parse remedy abbreviations and URLs from a letter index page.

    Args:
        soup: BeautifulSoup object of the letter index page.
        letter: The current letter being processed.

    Returns:
        List of dicts with keys 'abbreviation', 'url'.
    """
    remedies = []
    # Remedy links are inside <blockquote> tags as <a> elements
    blockquotes = soup.find_all("blockquote")
    for bq in blockquotes:
        for a_tag in bq.find_all("a", href=True):
            href = a_tag["href"].strip()
            abbreviation = clean_text(a_tag.get_text())
            if not abbreviation or not href:
                continue
            # Build absolute URL
            if href.startswith("http"):
                full_url = href
            else:
                full_url = BASE_URL + href.lstrip("/")
                # Handle relative paths like "a/abies-c.htm"
                if not full_url.startswith("http://homeoint.org/books/boericmm/"):
                    full_url = BASE_URL + href
            remedies.append({
                "abbreviation": abbreviation.upper(),
                "url": full_url,
                "letter": letter.upper(),
            })
    return remedies


def scrape_remedy_page(url: str, abbreviation: str, letter: str) -> Optional[dict]:
    """
    Scrape an individual remedy page and extract structured data.

    Args:
        url: URL of the remedy page.
        abbreviation: Remedy abbreviation (e.g., 'ABIES-C').
        letter: Letter category (e.g., 'A').

    Returns:
        Dict matching the required schema, or None on failure.
    """
    soup = fetch_page(url)
    if soup is None:
        return None

    # --- Extract full name and common name ---
    full_name = ""
    common_name = None

    # The remedy name is usually in a <b> or <h2> near the top, or the first <p><b>
    # Strategy: find the first large bold text or heading
    body = soup.find("body")
    if not body:
        body = soup

    # Try to find the main title — usually the first <b> tag with ALL CAPS content
    all_bold = body.find_all("b")
    for b in all_bold:
        txt = clean_text(b.get_text())
        if txt and len(txt) > 3 and txt == txt.upper() and not txt.startswith("--"):
            full_name = txt
            # Common name often follows in parentheses or on the next line
            # Check sibling text or parent text
            parent_text = clean_text(b.parent.get_text()) if b.parent else ""
            # Look for text in parentheses after the name
            paren_match = re.search(r"\(([^)]+)\)", parent_text)
            if paren_match:
                common_name = paren_match.group(1).strip()
            break

    # Fallback: try the page <title>
    if not full_name:
        title_tag = soup.find("title")
        if title_tag:
            full_name = clean_text(title_tag.get_text())

    # --- Extract general text and sections ---
    # Sections are separated by bold headings like "Head.--" or "Stomach.--"
    # Strategy: collect all top-level text nodes and <b>-tagged headings

    general_parts = []
    sections: dict[str, str] = {}
    relationships: Optional[str] = None
    current_section: Optional[str] = None
    current_text_parts: list[str] = []

    # We walk through all elements in reading order
    # Find the main content area — usually everything after the title bold
    content_started = False

    def flush_section():
        nonlocal current_section, current_text_parts, relationships
        if current_section is None:
            return
        text = clean_text(" ".join(current_text_parts))
        if current_section.lower().startswith("relation"):
            relationships = text if text else None
        elif text:
            sections[current_section] = text
        current_text_parts = []

    # Iterate over all elements in document order using recursion
    def process_node(node):
        nonlocal content_started, current_section, current_text_parts, full_name, common_name

        if hasattr(node, "children"):
            tag_name = node.name if node.name else ""

            # Check if this is a section heading bold tag
            if tag_name == "b":
                txt = clean_text(node.get_text())
                # Section headings look like "Head.--" or "Stomach.--" or just "Head"
                # They are short (1-3 words) and often end with ".--" or "."
                section_match = re.match(
                    r"^([A-Z][A-Za-z\s\-/&]{1,40?})\.?(?:--|—)?$", txt
                )
                is_heading = (
                    txt
                    and len(txt) < 50
                    and (
                        txt.endswith(".--")
                        or txt.endswith("--")
                        or txt.endswith(".")
                        or (txt.istitle() and len(txt.split()) <= 4)
                        or (txt[0].isupper() and len(txt.split()) <= 3)
                    )
                    and not txt.isupper()  # not the full name itself
                    and content_started
                )

                if is_heading and content_started:
                    flush_section()
                    # Clean heading: remove trailing ".--" or "."
                    heading = re.sub(r"\.?--$", "", txt).rstrip(".").strip()
                    current_section = heading
                    return  # don't add heading text to content

            for child in node.children:
                process_node(child)
        else:
            # Text node
            txt = str(node)
            txt = clean_text(txt)
            if not txt or txt in ("-", "--", "—"):
                return

            if not content_started:
                # Skip until we've seen the full_name
                if full_name and full_name[:10].upper() in txt.upper():
                    content_started = True
                return

            if current_section is None:
                # Still in general section
                general_parts.append(txt)
            else:
                current_text_parts.append(txt)

    # Walk the body
    for child in body.children:
        process_node(child)

    flush_section()

    general = clean_text(" ".join(general_parts))

    # If full_name still empty, use abbreviation
    if not full_name:
        full_name = abbreviation

    return {
        "abbreviation": abbreviation,
        "full_name": full_name,
        "common_name": common_name,
        "source_url": url,
        "letter": letter,
        "general": general,
        "sections": sections,
        "relationships": relationships,
    }


def load_existing_output(filepath: str) -> tuple[list[dict], set[str]]:
    """
    Load existing output file for resumable scraping.

    Args:
        filepath: Path to the existing JSON output file.

    Returns:
        Tuple of (list of existing remedy dicts, set of already-scraped URLs).
    """
    if not os.path.exists(filepath):
        return [], set()
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    scraped_urls = {r["source_url"] for r in data}
    return data, scraped_urls


def save_output(remedies: list[dict], filepath: str) -> None:
    """
    Save the remedies list to a JSON file.

    Args:
        remedies: List of remedy dicts.
        filepath: Output file path.
    """
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(remedies, f, ensure_ascii=False, indent=2)


def log_failed_url(url: str, filepath: str = FAILED_FILE) -> None:
    """
    Append a failed URL to the failed URLs log file.

    Args:
        url: The URL that failed.
        filepath: Path to the failed URLs log file.
    """
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(url + "\n")


def run_scraper() -> None:
    """
    Main entry point: scrape all A–Z remedy pages and save to JSON.
    """
    print("=" * 60)
    print("Boericke's Materia Medica Scraper — jarvis.care")
    print("=" * 60)

    # Load existing output for resumability
    remedies, scraped_urls = load_existing_output(OUTPUT_FILE)
    print(f"Loaded {len(remedies)} existing remedies from {OUTPUT_FILE}")

    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    for letter in letters:
        print(f"\n[{letter}] Fetching letter index...")
        soup = fetch_letter_index(letter)
        if soup is None:
            print(f"  [ERROR] Could not fetch index for letter {letter}")
            log_failed_url(f"{BASE_URL}{letter.lower()}.htm")
            continue

        remedy_links = parse_remedy_links(soup, letter)
        total = len(remedy_links)
        print(f"  Found {total} remedies for letter {letter}")

        time.sleep(DELAY)

        for idx, entry in enumerate(remedy_links, start=1):
            url = entry["url"]
            abbreviation = entry["abbreviation"]

            if url in scraped_urls:
                print(f"  [{letter}] Skipping {abbreviation} (already scraped)")
                continue

            print(f"  [{letter}] Scraping {idx}/{total} - {abbreviation} ...")
            remedy = scrape_remedy_page(url, abbreviation, letter)

            if remedy is None:
                print(f"  [ERROR] Failed to scrape {url}")
                log_failed_url(url)
            else:
                remedies.append(remedy)
                scraped_urls.add(url)
                # Save incrementally
                save_output(remedies, OUTPUT_FILE)

            time.sleep(DELAY)

    print("\n" + "=" * 60)
    print(f"Done! Total remedies scraped: {len(remedies)}")
    print(f"Output saved to: {OUTPUT_FILE}")
    print("=" * 60)


if __name__ == "__main__":
    run_scraper()
