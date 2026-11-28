"""Audit extended M3U line structure and local media targets without opening media."""
from __future__ import annotations
import argparse
import json
import math
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PureWindowsPath
from urllib.parse import urlsplit

DURATION_RE = re.compile(r'^#EXTINF:([+-]?(?:\d+(?:\.\d*)?|\.\d+)),(.*)$', re.IGNORECASE)

@dataclass
class Issue:
    line: int
    code: str

@dataclass
class Report:
    path: str
    entries: int
    external_entries: int
    issues: list[Issue]

def audit_text(text: str, playlist_dir: Path, root_dir: Path | None = None, path: str = '<input>') -> Report:
    base = playlist_dir.resolve()
    root = (root_dir or playlist_dir).resolve()
    lines = text.lstrip('\ufeff').splitlines()
    issues: list[Issue] = []
    if not lines or lines[0].strip().upper() != '#EXTM3U':
        issues.append(Issue(1, 'missing_header'))
    pending_duration_line = None
    entries = external = 0
    for line_number, raw in enumerate(lines[1:] if lines and lines[0].strip().upper() == '#EXTM3U' else lines, 2 if lines and lines[0].strip().upper() == '#EXTM3U' else 1):
        line = raw.strip()
        if not line:
            continue
        if line.upper().startswith('#EXTINF:'):
            if pending_duration_line is not None:
                issues.append(Issue(pending_duration_line, 'missing_entry'))
            match = DURATION_RE.fullmatch(line)
            if not match:
                issues.append(Issue(line_number, 'invalid_extinf'))
                pending_duration_line = None
                continue
            try:
                duration = float(match.group(1))
            except ValueError:
                duration = float('nan')
            if not math.isfinite(duration) or duration < -1:
                issues.append(Issue(line_number, 'invalid_duration'))
            pending_duration_line = line_number
            continue
        if line.startswith('#'):
            continue
        entries += 1
        if pending_duration_line is not None:
            pending_duration_line = None
        windows_path = PureWindowsPath(line)
        if line.startswith('/') or windows_path.drive or windows_path.is_absolute():
            issues.append(Issue(line_number, 'absolute_path'))
            continue
        try:
            parts = urlsplit(line)
        except ValueError:
            issues.append(Issue(line_number, 'invalid_target'))
            continue
        if parts.scheme or parts.netloc:
            external += 1
            continue
        target = (base / Path(line.replace('\\', '/'))).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            issues.append(Issue(line_number, 'outside_root'))
            continue
        if not target.is_file():
            issues.append(Issue(line_number, 'missing_target'))
    if pending_duration_line is not None:
        issues.append(Issue(pending_duration_line, 'missing_entry'))
    return Report(path, entries, external, issues)

def audit_file(path: Path, root: Path | None = None) -> Report:
    text = path.read_text(encoding='utf-8-sig', errors='strict')
    return audit_text(text, path.parent, root, path.name)

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Check local M3U playlist entries without fetching URLs or opening media files.')
    parser.add_argument('playlist', type=Path)
    parser.add_argument('--root', type=Path, help='allowed media directory (defaults to playlist directory)')
    args = parser.parse_args(argv)
    try:
        report = audit_file(args.playlist, args.root)
    except UnicodeError:
        print(json.dumps(asdict(Report(args.playlist.name, 0, 0, [Issue(0, 'invalid_encoding')]))))
        return 2
    except OSError as exc:
        print(f'error: cannot read playlist ({exc.__class__.__name__})', file=sys.stderr)
        return 2
    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return 1 if report.issues else 0

if __name__ == '__main__':
    raise SystemExit(main())
