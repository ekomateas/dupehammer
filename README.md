# DupeHammer 🔨

**DupeHammer** is a Python command-line tool that finds visually near-identical photos in a directory, keeps the highest-resolution version of each group, and organizes the alternatives for review.

It can identify photos that differ slightly in brightness, contrast, compression, or dimensions. Similarity detection is heuristic: results should be reviewed, especially when using a higher threshold.

## Features

- Detects near-duplicates using **pHash and dHash** (via ImageHash).
- Prefers the image with the most pixels (`width × height`); uses file size as a tie-breaker.
- Copies one selected image per group into `clean/`.
- Copies every member of a duplicate group into `duplicates/<selected-filename-without-extension>/`.
  - The selected image retains its filename.
  - Other versions receive a `--` filename prefix.
- Writes a `report.csv` with image dimensions, file sizes, selections, and hash distances.
- Displays scanning, comparison, and copying progress, plus elapsed time.
- Offers `--dry-run` and an adjustable `--threshold` (default: **16**).
- **Never modifies or deletes source images.**

> **Scope:** DupeHammer scans files directly inside the supplied directory. It does **not** recursively scan subdirectories.

## Requirements

- Python 3
- [Pillow](https://pypi.org/project/pillow/)
- [ImageHash](https://pypi.org/project/ImageHash/)

## Installation

Clone or download this repository, then from its directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install Pillow ImageHash
```

On Windows, the virtual-environment activation command is `.venv\Scripts\activate`.

## Usage

```bash
python3 dupehammer.py /path/to/photos
```

Preview detected groups without creating output files:

```bash
python3 dupehammer.py /path/to/photos --dry-run
```

Adjust the similarity threshold:

```bash
python3 dupehammer.py /path/to/photos --threshold 12
```

Show command-line help:

```bash
python3 dupehammer.py --help
```

### Threshold

The default threshold is **16**. Both the pHash and dHash distances must be at or below this value for two images to be considered similar. Lower values are stricter; higher values can catch more altered versions but also increase false positives. The supported range is `0` to `256`.

## Output

A normal run creates a timestamped directory **next to the input directory**:

```text
photos/
├── photo001.jpg
├── photo001_edit.jpg
├── photo001_small.jpg
├── sunset.jpg
└── landscape.jpg

dupehammer-output-20261216174859/
├── clean/
│   ├── photo001.jpg
│   ├── sunset.jpg
│   └── landscape.jpg
├── duplicates/
│   └── photo001/
│       ├── photo001.jpg
│       ├── --photo001_edit.jpg
│       └── --photo001_small.jpg
└── report.csv
```

This is an illustrative example; which version is selected depends on resolution and file size, and which photos are grouped depends on hash similarity.

Only groups with more than one image appear under `duplicates/`. Images without detected duplicates appear only under `clean/`.

### `report.csv`

The report includes:

- `filename`
- `width`, `height`
- `bytes`
- `group`
- `selected`
- `phash_distance_to_selected`
- `dhash_distance_to_selected`

## Supported formats

JPEG (`.jpg`, `.jpeg`), PNG, WebP, BMP, TIFF (`.tif`, `.tiff`). Files that cannot be read are skipped with a warning.

## Important notes

- **Review the results** before relying on the cleaned collection. Perceptual hashes are approximate, not proof that two images are identical.
- The script does not assess subjective image quality. Resolution is the primary selection criterion; file size is only a tie-breaker.
- Photos are compared within the specified directory only, not across subdirectories.
- `--dry-run` reports duplicate groups in the terminal and creates no output directory or CSV.
- A normal run copies files; it does not move or delete originals.

## License

No license has been specified yet. Add a `LICENSE` file if you intend to define reuse permissions.
