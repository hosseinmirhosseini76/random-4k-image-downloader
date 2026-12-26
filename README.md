# random-4k-image-downloader

Download 4K wallpapers from [4kwallpapers.com](https://4kwallpapers.com).

Without a slug the script reads the Random listing. With a slug it searches the site and downloads images from the result pages.

## Install

```bash
python -m pip install -r requirements.txt
```

## Usage

Random wallpapers (default: 20 images) into `~/Pictures`:

```bash
python main.py
```

Search by slug and download matching results:

```bash
python main.py nature
python main.py gta-6 --count 10
python main.py --slug "one piece" --count 5 --output ./wallpapers
```

Useful options:

- `-n`, `--count`: maximum images to save. `0` means every result on the listing pages. Default: `20`.
- `-o`, `--output`: destination folder. Default: `~/Pictures`.
- `--delay`: pause between requests in seconds. Default: `0.8`.

Spaces in a slug are converted to hyphens, so `one piece` becomes `one-piece`.

## Notes

Images are saved with the wallpaper id and a sanitized title. Existing files are kept; a numeric suffix is added if a name is already taken.

Follow the site terms and copyright rules. Wallpapers are intended for personal use, and the images remain the property of their authors.
