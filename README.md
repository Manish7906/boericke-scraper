# Boericke's Homoeopathic Materia Medica Scraper

A Python web scraper that extracts all remedy entries from [Boericke's Homoeopathic Materia Medica](http://homeoint.org/books/boericmm/index.htm) and outputs a clean, structured JSON dataset — built for the **jarvis.care** AI clinical assistant.

---

## Project Structure

```
boericke-scraper/
├── scraper.py               # Main scraper script
├── requirements.txt         # Pinned dependencies
├── README.md                # This file
├── boericke_remedies.json   # Full output (all A–Z remedies, generated on run)
├── sample_output.json       # 5 remedies sample (pre-included for review)
└── failed_urls.txt          # URLs that failed during scraping (empty = all good)
```

---

## Setup

### 1. Clone the repo

```bash
git clone <your-repo-url>
cd boericke-scraper
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate      # Mac/Linux
venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> Requires **Python 3.9+**

---

## Running the Scraper

```bash
python scraper.py
```

The script will:

1. Crawl all **26 letter index pages** (`a.htm` → `z.htm`)
2. Collect every remedy link from each index
3. Fetch and parse each individual remedy page
4. Save results incrementally to `boericke_remedies.json`
5. Log any failed URLs to `failed_urls.txt`

Progress is printed to stdout:

```
[A] Fetching letter index...
  Found 87 remedies for A
  [A] Scraping 1/87 - ABIES-C ...
  [A] Scraping 2/87 - ABIES-N ...
  ...
```

**Estimated runtime:** ~2–3 hours for the full A–Z run (respectful 0.75s delay between requests).

---

## Resuming an Interrupted Run

The scraper is **resumable**. If `boericke_remedies.json` already exists, it reads all previously scraped `source_url` values and skips them automatically. Simply re-run:

```bash
python scraper.py
```

---

## Output Schema

Each remedy in `boericke_remedies.json` follows this schema:

```json
{
  "abbreviation": "ABIES-C",
  "full_name": "ABIES CANADENSIS-PINUS CANADENSIS",
  "common_name": "Hemlock Spruce",
  "source_url": "http://homeoint.org/books/boericmm/a/abies-c.htm",
  "letter": "A",
  "general": "Mucous membranes are affected by Abies can...",
  "sections": {
    "Head": "Feels light-headed, tipsy. Irritable.",
    "Stomach": "Canine hunger with torpid liver...",
    "Dose": "First to third potency."
  },
  "relationships": "Compare: Abies-n, Puls, Helon, Alst, Con."
}
```

| Field           | Required | Description |
|----------------|----------|-------------|
| `abbreviation`  | Yes      | Uppercase remedy code (e.g. `ABIES-C`) |
| `full_name`     | Yes      | Full Latin remedy name |
| `common_name`   | No       | English/common name, `null` if absent |
| `source_url`    | Yes      | URL of the individual remedy page |
| `letter`        | Yes      | Single uppercase letter `A`–`Z` |
| `general`       | Yes      | Opening description before any section headings |
| `sections`      | Yes      | Map of section title → section text (e.g. `Head`, `Stomach`) |
| `relationships` | No       | Cross-references to other remedies; `null` if absent |

---

## Code Architecture

| Function | Description |
|---|---|
| `fetch_page(url)` | HTTP GET with retries and browser User-Agent |
| `clean_text(text)` | Collapses whitespace, strips HTML artefacts |
| `fetch_letter_index(letter)` | Fetches `a.htm`–`z.htm` index pages |
| `parse_remedy_links(soup, letter)` | Extracts abbreviation + URL pairs from `<blockquote>` |
| `scrape_remedy_page(url, abbr, letter)` | Parses full remedy content into schema |
| `load_existing_output(filepath)` | Loads existing JSON for resumable runs |
| `save_output(remedies, filepath)` | Saves incrementally after each remedy |
| `log_failed_url(url)` | Appends failed URLs to `failed_urls.txt` |
| `run_scraper()` | Orchestrates the full A–Z crawl |

---

## Dependencies

```
requests==2.31.0
beautifulsoup4==4.12.3
```

---

## Notes

- **Polite crawling:** 0.75-second delay between all requests to respect the server.
- **Error handling:** HTTP errors and parse failures are caught, logged to `failed_urls.txt`, and skipped — the run continues.
- **Encoding:** The source site uses Latin-1 encoding; the scraper detects and handles this automatically.
- **Text cleaning:** All HTML tags are stripped; whitespace/newlines are collapsed to single spaces; punctuation is preserved as-is.

---

*Built for jarvis.care Engineering Team — Assignment v1.0*
