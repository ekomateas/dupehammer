#!/usr/bin/env python3
"""DupeHammer: identify near-identical photos, preserving the originals."""
import argparse
import csv
from datetime import datetime
from pathlib import Path
import shutil
import sys
import time

try:
    from PIL import Image, ImageOps
    import imagehash
except ImportError:
    sys.exit('Missing dependencies. Run: python3 -m pip install Pillow ImageHash')

EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff'}


def progress(stage, current, total):
    percent = current * 100 // total if total else 100
    print(f'\r{stage}: {current}/{total} ({percent:3d}%)', end='', flush=True)
    if current == total:
        print(flush=True)


def unique_path(directory, filename):
    candidate = directory / filename
    i = 2
    while candidate.exists():
        candidate = directory / f'{Path(filename).stem}__{i}{Path(filename).suffix}'
        i += 1
    return candidate


def scan(folder):
    paths = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTS),
                   key=lambda p: p.name.casefold())
    print(f'Found {len(paths)} candidate photos.', flush=True)
    records = []
    for i, path in enumerate(paths, 1):
        try:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                w, h = img.size
                phash = imagehash.phash(img, hash_size=16)
                dhash = imagehash.dhash(img, hash_size=16)
            records.append({'path': path, 'width': w, 'height': h,
                            'bytes': path.stat().st_size, 'phash': phash, 'dhash': dhash})
        except (OSError, ValueError) as exc:
            print(f'\nWARNING: skipping {path.name}: {exc}', file=sys.stderr, flush=True)
        progress('Scanning', i, len(paths))
    return records


def similar(a, b, threshold):
    return (a['phash'] - b['phash'] <= threshold and
            a['dhash'] - b['dhash'] <= threshold)


def group_records(records, threshold):
    ordered = sorted(records, key=lambda r: (-r['width'] * r['height'], -r['bytes'], r['path'].name.casefold()))
    groups = []
    for i, record in enumerate(ordered, 1):
        for group in groups:
            if all(similar(record, other, threshold) for other in group):
                group.append(record)
                break
        else:
            groups.append([record])
        progress('Comparing', i, len(ordered))
    return groups


def main():
    parser = argparse.ArgumentParser(description='Find near-identical photos, keep the best resolution.')
    parser.add_argument('folder', type=Path, help='Folder containing photos (non-recursive)')
    parser.add_argument('--threshold', type=int, default=16, help='Max hash distance (0-256; default: 16)')
    parser.add_argument('--dry-run', action='store_true', help='Report only; do not create or copy files')
    args = parser.parse_args()
    source = args.folder.expanduser().resolve()
    if not source.is_dir():
        parser.error(f'Not a directory: {source}')
    if not 0 <= args.threshold <= 256:
        parser.error('--threshold must be between 0 and 256')
    started = time.monotonic()
    print(f'DupeHammer | Source: {source} | Threshold: {args.threshold}', flush=True)
    records = scan(source)
    if not records:
        print('No readable supported photos found.')
        return
    groups = group_records(records, args.threshold)
    output = source.parent / f'dupehammer-output-{datetime.now():%Y%m%d%H%M%S}'
    if not args.dry_run:
        if output.exists():
            parser.error(f'Output directory already exists: {output}')
        (output / 'clean').mkdir(parents=True)
        (output / 'duplicates').mkdir()
    rows = []
    duplicate_groups = 0
    for i, group in enumerate(groups, 1):
        best = group[0]
        group_name = best['path'].stem
        if len(group) > 1:
            duplicate_groups += 1
        if not args.dry_run:
            shutil.copy2(best['path'], unique_path(output / 'clean', best['path'].name))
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
        if args.dry_run and len(group) > 1:
            print(f'GROUP {group_name}: ' + ', '.join(item['path'].name for item in group), flush=True)
        if not args.dry_run:
            progress('Copying', i, len(groups))
    if not args.dry_run:
        with (output / 'report.csv').open('w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f'Photos: {len(records)} | Unique selections: {len(groups)} | Duplicate groups: {duplicate_groups}')
    print(f'Elapsed: {time.monotonic() - started:.1f} seconds')
    print('DRY RUN: no files created.' if args.dry_run else f'Output: {output}')


if __name__ == '__main__':
    main()
