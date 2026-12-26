"""
Download 4K wallpapers from 4kwallpapers.com.

Without a slug the program saves images from the Random listing.
With a slug it searches the site and downloads images from the result pages.

Program: random-4k-image-downloader
License: MIT
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import time
from pathlib import Path
from typing import Generator, Iterable
from urllib.parse import quote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

BLOCK_SIZE = 1024 * 1024  # 1 MB
WALLPAPER_URL = "https://4kwallpapers.com"
RANDOM_WALLPAPERS_URL = f"{WALLPAPER_URL}/random-wallpapers/"
DEFAULT_OUTPUT_DIR = Path.home() / "Pictures"
DEFAULT_COUNT = 20
REQUEST_TIMEOUT = 30
DEFAULT_DELAY = 0.8
USER_AGENT = "random-4k-image-downloader/2.1 (personal wallpaper downloader)"
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
WALLPAPER_ID_RE = re.compile(r"-(\d+)\.html?$", re.IGNORECASE)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


def build_session() -> requests.Session:
    """Create an HTTP session with a stable timeout-friendly header set."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def fetch_html(session: requests.Session, url: str) -> BeautifulSoup:
    """Fetch the HTML content of a given URL."""
    try:
        response = session.get(url, allow_redirects=True, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")
    except requests.RequestException as err:
        logging.error("Failed to fetch HTML from %s: %s", url, err)
        raise


def normalize_slug(value: str) -> str:
    """Turn a user slug or phrase into the site search slug."""
    slug = value.strip().replace(" ", "-")
    slug = re.sub(r"-{2,}", "-", slug).strip("-")
    if not slug:
        raise ValueError("Search slug is empty")
    return slug


def search_listing_url(slug: str, page: int = 1) -> str:
    """Build the listing URL for a search slug and page number."""
    encoded = quote(slug, safe="-")
    if page <= 1:
        return f"{WALLPAPER_URL}/search/?q={encoded}"
    return f"{WALLPAPER_URL}/search/{encoded}?page={page}"


def listing_max_page(soup: BeautifulSoup) -> int:
    """Return the last page number advertised by a listing, or 1."""
    pages = [
        int(tag["data-page"])
        for tag in soup.select(".pages strong[data-page]")
        if str(tag.get("data-page", "")).isdigit()
    ]
    return max(pages) if pages else 1


def extract_wallpaper_page_urls(soup: BeautifulSoup, base_url: str) -> list[str]:
    """Collect absolute wallpaper page URLs from a listing page."""
    urls: list[str] = []
    seen: set[str] = set()
    for link in soup.find_all("a", itemprop="url"):
        href = link.get("href")
        if not href:
            continue
        absolute = urljoin(base_url, href)
        if absolute not in seen:
            seen.add(absolute)
            urls.append(absolute)
    return urls


def find_pages(
    session: requests.Session,
    slug: str | None,
    count: int,
    delay: float,
) -> Generator[str, None, None]:
    """Yield wallpaper page URLs from Random or from search results."""
    seen: set[str] = set()
    yielded = 0
    page = 1
    max_page = 1

    while True:
        listing_url = (
            search_listing_url(slug, page) if slug else RANDOM_WALLPAPERS_URL
        )
        logging.info("Reading listing %s", listing_url)
        soup = fetch_html(session, listing_url)
        if page == 1:
            max_page = 1 if not slug else listing_max_page(soup)
            heading = soup.find("h1")
            if heading:
                logging.info("%s", heading.get_text(" ", strip=True))

        page_urls = extract_wallpaper_page_urls(soup, listing_url)
        new_urls = [url for url in page_urls if url not in seen]
        if not new_urls:
            break

        for url in new_urls:
            seen.add(url)
            yield url
            yielded += 1
            if count > 0 and yielded >= count:
                return

        if not slug or page >= max_page:
            break
        page += 1
        if delay > 0:
            time.sleep(delay)


def sanitize_filename(name: str, fallback: str = "wallpaper") -> str:
    """Return a filesystem-safe file stem."""
    cleaned = INVALID_FILENAME_CHARS.sub("-", name)
    cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"\s+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(" .-")
    if not cleaned:
        cleaned = fallback
    if cleaned.upper() in WINDOWS_RESERVED_NAMES:
        cleaned = f"{cleaned}-wallpaper"
    return cleaned[:80]


def wallpaper_id_from_url(url: str) -> str | None:
    """Extract the numeric wallpaper id from a detail-page URL."""
    match = WALLPAPER_ID_RE.search(urlparse(url).path)
    return match.group(1) if match else None


def pick_download_link(soup: BeautifulSoup) -> tuple[str, str]:
    """Choose the 4K download link, falling back to the first available file."""
    links = soup.find_all("a", id="resolution")
    if not links:
        raise ValueError("Image resolution link not found")

    chosen = None
    for link in links:
        href = link.get("href") or ""
        text = link.get_text(" ", strip=True).lower()
        if "3840x2160" in href or "4k" in text:
            chosen = link
            break
    if chosen is None:
        chosen = links[0]

    href = chosen.get("href")
    if not href:
        raise ValueError("Image download URL is missing")
    label = chosen.get_text(" ", strip=True) or href
    return href, label


def image_title(soup: BeautifulSoup, page_url: str) -> str:
    """Build a readable title from page metadata."""
    keywords = soup.find("meta", itemprop="keywords")
    content = keywords.get("content") if keywords else None
    if content:
        return str(content)
    if soup.title and soup.title.string:
        return soup.title.string
    return Path(urlparse(page_url).path).stem or "wallpaper"


def guess_extension(image_url: str, first_bytes: bytes) -> str:
    """Pick a file extension from the URL or from image magic bytes."""
    suffix = Path(urlparse(image_url).path).suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return suffix
    if first_bytes.startswith(b"\xff\xd8"):
        return ".jpg"
    if first_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if first_bytes.startswith(b"RIFF") and first_bytes[8:12] == b"WEBP":
        return ".webp"
    if first_bytes.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    return ".jpg"


def unique_filepath(directory: Path, stem: str, extension: str) -> Path:
    """Return a non-colliding path inside the output directory."""
    candidate = directory / f"{stem}{extension}"
    if not candidate.exists():
        return candidate
    index = 2
    while True:
        candidate = directory / f"{stem}-{index}{extension}"
        if not candidate.exists():
            return candidate
        index += 1


def download_image(
    session: requests.Session, url: str, directory: Path, stem: str
) -> Path:
    """Download an image and save it with a progress bar."""
    tmp_path: Path | None = None
    try:
        with session.get(
            url, stream=True, timeout=REQUEST_TIMEOUT, allow_redirects=True
        ) as response:
            response.raise_for_status()
            total_size = int(response.headers.get("content-length", 0))
            chunks = response.iter_content(BLOCK_SIZE)
            first_chunk = next(chunks, b"")
            if not first_chunk:
                raise ValueError(f"Empty image response from {url}")

            extension = guess_extension(url, first_chunk)
            filepath = unique_filepath(directory, stem, extension)
            tmp_path = filepath.with_suffix(filepath.suffix + ".part")

            with open(tmp_path, "wb") as file, tqdm(
                total=total_size,
                unit="B",
                unit_scale=True,
                desc=filepath.name,
            ) as progress_bar:
                file.write(first_chunk)
                progress_bar.update(len(first_chunk))
                for chunk in chunks:
                    if not chunk:
                        continue
                    file.write(chunk)
                    progress_bar.update(len(chunk))

            tmp_path.replace(filepath)
            tmp_path = None
            return filepath
    except (requests.RequestException, OSError, ValueError) as err:
        logging.error("Failed to download %s: %s", url, err)
        raise
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def process_page(
    session: requests.Session, url: str, output_dir: Path
) -> Path:
    """Process a single wallpaper page and download the corresponding image."""
    soup = fetch_html(session, url)
    href, label = pick_download_link(soup)
    image_url = urljoin(WALLPAPER_URL, href)
    wallpaper_id = wallpaper_id_from_url(url)
    title = sanitize_filename(image_title(soup, url))
    stem = f"{wallpaper_id}-{title}" if wallpaper_id else title
    logging.info("Downloading %s (%s)", stem, label)
    return download_image(session, image_url, output_dir, stem)


def parse_args(argv: Iterable[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Download 4K wallpapers from 4kwallpapers.com. "
            "Pass a slug to search; omit it to use the Random listing."
        )
    )
    parser.add_argument(
        "slug_positional",
        nargs="?",
        help="Search slug, for example nature or gta-6",
    )
    parser.add_argument(
        "--slug",
        dest="slug_option",
        help="Search slug. Same as the positional argument.",
    )
    parser.add_argument(
        "-n",
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=(
            "Maximum number of wallpapers to download. "
            "Use 0 to download every result from the listing pages. "
            f"Default: {DEFAULT_COUNT}."
        ),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory. Default: {DEFAULT_OUTPUT_DIR}",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help=f"Seconds to wait between requests. Default: {DEFAULT_DELAY}.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.slug_positional and args.slug_option:
        parser.error("Pass the slug either positionally or with --slug, not both.")
    if args.count < 0:
        parser.error("--count must be 0 or greater.")
    if args.delay < 0:
        parser.error("--delay must be 0 or greater.")

    raw_slug = args.slug_option or args.slug_positional
    args.slug = normalize_slug(raw_slug) if raw_slug else None
    return args


def main(argv: Iterable[str] | None = None) -> int:
    """Entry point to the program."""
    args = parse_args(argv)
    output_dir = args.output.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    session = build_session()
    downloaded = 0
    failed = 0

    if args.slug:
        logging.info("Searching for slug %r", args.slug)
    else:
        logging.info("No slug given; using the Random listing")

    try:
        page_urls = find_pages(session, args.slug, args.count, args.delay)
        for index, page_url in enumerate(page_urls, start=1):
            try:
                logging.info("Processing page %s: %s", index, page_url)
                saved = process_page(session, page_url, output_dir)
                downloaded += 1
                logging.info("Saved %s", saved)
            except Exception as err:
                failed += 1
                logging.error("Error processing page %s: %s", page_url, err)
            if args.delay > 0:
                time.sleep(args.delay)
    except Exception as err:
        logging.error("Download run failed: %s", err)
        return 1

    logging.info(
        "Finished. Saved %s file(s) to %s. Failures: %s.",
        downloaded,
        output_dir,
        failed,
    )
    if downloaded == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
