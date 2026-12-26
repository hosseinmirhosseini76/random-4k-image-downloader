# Changelog

All notable changes to this project will be documented in this file. See [standard-version](https://github.com/conventional-changelog/standard-version) for commit guidelines.


## [Unreleased]

### Added
 - CLI arguments for search slug, download count, output directory, and request delay
 - Search mode that downloads wallpapers from 4kwallpapers.com result pages
 - Unit tests for slug, URL, filename, and download-link helpers

### Fixed
 - Resolve relative wallpaper page URLs before requesting them
 - Sanitize filenames for Windows and keep the real image extension
 - Prefer the 4K download link when several resolution links share the same id
 - Add request timeouts, skip incomplete files, and write into the output directory without changing cwd

## [Unreleased] [2.0.0] - (2024-12-18)

### Changed
 - Migration to Python 3.12, using all the fancy new bells and whistles.
 - Modify requirements file to suit python 3.12 requirements
 - Further split up program into separate functions

### Added
 - Added a pyright configuration file
 - Added a 'development' requirements file
 - Added 'CONTRIBUTORS.md' file
 - Added documentation strings
 - Added type hints

### Removed
 - Removed python3.10 requirements file


## 1.0.0 - (2022-06-17)
 - Initial project release.
