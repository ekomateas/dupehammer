#!/usr/bin/env python3
"""DupeHammer: conservative visual duplicate grouping without modifying originals."""
import argparse
import csv
from datetime import datetime
from pathlib import Path
import shutil
import sys

try:
    from PIL import Image, ImageOps
    import imagehash
except ImportError:
    sys.exit('Missing dependencies. Run: python3 -m pip install Pillow ImageHash')

EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff'}


def unique_path(directory, filename):
    candidate = directory / filename
    i = 2
    while candidate.exists():
        candidate = directory / f'{Path(filename).stem}__{i}{Path(filename).suffix}'
        i += 1
    return candidate


def scan(folder):
    records = []
    for path in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
        if not path.is_file() or path.suffix.lower() not in EXTS:
            continue
        try:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                w, h = img.size
                phash = imagehash.phash(img, hash_size=16)
                dhash = imagehash.dhash(img, hash_size=16)
            records.append({'path': path, 'width': w, 'height': h,
                            'bytes': path.stat().st_size, 'phash': phash, 'dhash': dhash})
        except (OSError, ValueError) as exc:
            print(f'WARNING: skipping {path.name}: {exc}', file=sys.stderr)
    return records


def similar(a, b, threshold):
    # Both structural fingerprints must agree. Conservative, not infallible.
    return (a['phash'] - b['phash'] <= threshold and
            a['dhash'] - b['dhash'] <= threshold)


def group_records(records, threshold):
    # Greedy complete-link groups: every pair in a group must match.
    # Sort by quality first, ensuring the group representative is its best image.
    ordered = sorted(records, key=lambda r: (-r['width'] * r['height'], -r['bytes'], r['path'].name.casefold()))
    groups = []
    for record in ordered:
        for group in groups:
            if all(similar(record, other, threshold) for other in group):
                group.append(record)
                break
        else:
            groups.append([record])
    return groups


def main():
    parser = argparse.ArgumentParser(description='Find near-identical photos, keep the best resolution.')
    parser.add_argument('folder', type=Path, help='Folder containing photos (non-recursive)')
    parser.add_argument('--threshold', type=int, default=8, help='Max hash distance (0-256; default: 8)')
    parser.add_argument('--dry-run', action='store_true', help='Report only; do not create or copy files')
    args = parser.parse_args()
    source = args.folder.expanduser().resolve()
    if not source.is_dir():
        parser.error(f'Not a directory: {source}')
    if not 0 <= args.threshold <= 256:
        parser.error('--threshold must be between 0 and 256')
    records = scan(source)
    if not records:
        print('No readable supported photos found.')
        return
    groups = group_records(records, args.threshold)
    output = source.parent / f'dupehammer-output-{datetime.now():%Y%m%d%H%M%S}'
    if not args.dry_run:
        # Never overwrite an existing run, even if launched twice within a second.
        if output.exists():
            parser.error(f'Output directory already exists: {output}')
        (output / 'clean').mkdir(parents=True)
        (output / 'duplicates').mkdir()
    rows = []
    duplicate_groups = 0
    for group in groups:
        best = group[0]
        group_name = best['path'].stem
        if len(group) > 1:
            duplicate_groups += 1
        if not args.dry_run:
            clean_dest = unique_path(output / 'clean', best['path'].name)
            shutil.copy2(best['path'], clean_dest)
            if len(group) > 1:
                dup_dir = output / 'duplicates' / group_name
                if dup_dir.exists():
                    idx = 2
                    while (output / 'duplicates' / f'{group_name}__{idx}').exists():
                        idx += 1
                    dup_dir = output / 'duplicates' / f'{group_name}__{idx}'
                dup_dir.mkdir()
                shutil.copy2(best['path'], dup_dir / best['path'].name)
                for other in group[1:]:
                    shutil.copy2(other['path'], unique_path(dup_dir, '--' + other['path'].name))
        for item in group:
            rows.append({'filename': item['path'].name, 'width': item['width'],
                         'height': item['height'], 'bytes': item['bytes'],
                         'group': group_name, 'selected': item is best,
                         'phash_distance_to_selected': item['phash'] - best['phash'],
                         'dhash_distance_to_selected': item['dhash'] - best['dhash']})
        if len(group) > 1:
            print(f'GROUP {group_name}: ' + ', '.join(item['path'].name for item in group))
    if not args.dry_run:
        with (output / 'report.csv').open('w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f'Photos: {len(records)} | Unique selections: {len(groups)} | Duplicate groups: {duplicate_groups}')
    print('DRY RUN: no files created.' if args.dry_run else f'Output: {output}')


if __name__ == '__main__':
    main()
