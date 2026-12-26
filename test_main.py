"""Unit tests for URL, slug, and filename helpers."""

from pathlib import Path

from bs4 import BeautifulSoup

from main import (
    extract_wallpaper_page_urls,
    guess_extension,
    listing_max_page,
    normalize_slug,
    parse_args,
    pick_download_link,
    sanitize_filename,
    search_listing_url,
    wallpaper_id_from_url,
)


def test_normalize_slug_from_phrase() -> None:
    assert normalize_slug("  GTA 6  ") == "GTA-6"
    assert normalize_slug("nature") == "nature"


def test_search_listing_url_pages() -> None:
    assert search_listing_url("nature") == "https://4kwallpapers.com/search/?q=nature"
    assert (
        search_listing_url("gta-6", 2)
        == "https://4kwallpapers.com/search/gta-6?page=2"
    )


def test_extract_wallpaper_page_urls_resolves_relative_hrefs() -> None:
    html = """
    <a itemprop="url" href="/nature/lake-eibsee-island-28938.html"></a>
    <a itemprop="url" href="/cars/lamborghini-20292.html"></a>
    """
    soup = BeautifulSoup(html, "lxml")
    urls = extract_wallpaper_page_urls(soup, "https://4kwallpapers.com/search/?q=nature")
    assert urls == [
        "https://4kwallpapers.com/nature/lake-eibsee-island-28938.html",
        "https://4kwallpapers.com/cars/lamborghini-20292.html",
    ]


def test_sanitize_filename_strips_windows_invalid_characters() -> None:
    cleaned = sanitize_filename("Wicked: For Good, Ariana Grande")
    assert ":" not in cleaned
    assert "," not in cleaned
    assert sanitize_filename("???") == "wallpaper"


def test_pick_download_link_prefers_4k() -> None:
    html = """
    <a id="resolution" href="/images/wallpapers/sample-3840x2160-1.jpg">Download in 4K (3840x2160)</a>
    <a id="resolution" href="/images/wallpapers/sample-5120x2880-1.jpg">Download Original (5120x2880)</a>
    """
    href, label = pick_download_link(BeautifulSoup(html, "lxml"))
    assert href.endswith("3840x2160-1.jpg")
    assert "4K" in label


def test_guess_extension_from_url_and_magic() -> None:
    assert guess_extension("https://example.com/a.png", b"xxxx") == ".png"
    assert guess_extension("https://example.com/file", b"\xff\xd8\xff\xe0") == ".jpg"


def test_wallpaper_id_from_url() -> None:
    assert (
        wallpaper_id_from_url(
            "https://4kwallpapers.com/nature/lake-eibsee-island-28938.html"
        )
        == "28938"
    )


def test_listing_max_page() -> None:
    html = """
    <p class="pages">
      <strong class="active" data-page="1">1</strong>
      <strong data-page="2">2</strong>
      <strong data-page="84">84</strong>
    </p>
    """
    assert listing_max_page(BeautifulSoup(html, "lxml")) == 84


def test_parse_args_slug_and_count() -> None:
    args = parse_args(["nature", "--count", "5", "--output", "out"])
    assert args.slug == "nature"
    assert args.count == 5
    assert args.output == Path("out")
