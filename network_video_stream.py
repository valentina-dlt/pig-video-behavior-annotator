"""Loopback-only, read-only MP4 byte-range relay for network-mounted recordings.

Chrome reads fixed-size HTTP ranges backed by a small read-ahead RAM cache.
Only the 4-byte type field of audio trak metadata is overlaid in responses.
Source recordings are exclusively opened 'rb' and never modified or copied.
"""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
import os
import re
import secrets
import struct
import time

BLOCK = 4 * 1024 * 1024
MAX_CACHE = 96 * 1024 * 1024
MAX_RESPONSE = 16 * 1024 * 1024
POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix="pig-media-read")
_lock = Lock()
_cache = OrderedDict()
_inflight = {}
_cache_bytes = 0
_tokens = {}
_verified_roots = {}


CONFIGURED_ROOT = None
PIG_SOURCE_LOOKUP = None

def root_for_pig(pig):
    return 'pig:'+str(pig) if PIG_SOURCE_LOOKUP and PIG_SOURCE_LOOKUP(str(pig)) else SERIES
SERIES = "Pens 1-12- Litter 2 and 3- Jan 23 onwards"
LIBRARY_PATH = (
    "INCR-SFARI_behaviour", "Projects", "CDKL5_Pigs", "Pigs",
    "Pig Videos", "Videos up to 10th March",
    "Pens 1-12, 13-24 up to 10 March"
)


def _boxes(buffer, start, stop):
    pos = start
    while pos + 8 <= stop:
        size, typ = struct.unpack_from(">I4s", buffer, pos)
        header = 8
        if size == 1:
            if pos + 16 > stop:
                raise ValueError("Truncated extended MP4 box")
            size = struct.unpack_from(">Q", buffer, pos + 8)[0]
            header = 16
        elif size == 0:
            size = stop - pos
        if size < header or pos + size > stop:
            raise ValueError("Invalid MP4 box layout")
        yield (typ, pos, pos + header, pos + size)
        pos += size
    if pos != stop:
        raise ValueError("Partial MP4 box")


def _audio_type_offsets(path):
    with path.open("rb") as source:
        file_size = os.fstat(source.fileno()).st_size
        cursor = 0
        movie = None
        for _ in range(2000):
            if cursor >= file_size:
                break
            source.seek(cursor)
            header = source.read(16)
            if len(header) < 8:
                break
            size, typ = struct.unpack_from(">I4s", header)
            if size == 1:
                if len(header) < 16:
                    break
                size = struct.unpack_from(">Q", header, 8)[0]
            elif size == 0:
                size = file_size - cursor
            if size < 8 or cursor + size > file_size:
                raise ValueError("Invalid MP4 top-level metadata")
            if typ == b"moov":
                if size > 64 * 1024 * 1024:
                    raise ValueError("MP4 movie metadata too large")
                source.seek(cursor)
                movie = source.read(size)
                if len(movie) != size:
                    raise ValueError("Incomplete MP4 movie metadata")
                break
            cursor += size
        if movie is None:
            raise ValueError("MP4 movie metadata missing")
    patches = []
    video_tracks = 0
    for typ, start, data, end in _boxes(movie, 8, len(movie)):
        if typ != b"trak":
            continue
        for mid_typ, _, mid_data, mid_end in _boxes(movie, data, end):
            if mid_typ != b"mdia":
                continue
            for sub_typ, _, sub_data, sub_end in _boxes(movie, mid_data, mid_end):
                if sub_typ != b"hdlr" or sub_data + 12 > sub_end:
                    continue
                kind = movie[sub_data + 8:sub_data + 12]
                if kind == b"vide":
                    video_tracks += 1
                elif kind == b"soun":
                    patches.append(cursor + start + 4)
    if video_tracks < 1:
        raise ValueError("No video track found in MP4")
    return tuple(patches)


def locate_series_root(root_name=SERIES):
    """Find the research library within a live macOS SMB mount.

    The university DataStore mount may contain department subfolders such as
    /Volumes/cmvm/cmvm/. Inspect at most one subdirectory beneath each mounted
    volume, then test only known library suffixes. No recursive volume scan.
    """
    if root_name.startswith("pig:"):
        source=PIG_SOURCE_LOOKUP(root_name[4:]) if PIG_SOURCE_LOOKUP else None
        if not source or not Path(source).is_dir():
            raise FileNotFoundError("Selected pig video source is unavailable")
        return Path(source)
    if CONFIGURED_ROOT is not None:
        if root_name != SERIES or not CONFIGURED_ROOT.is_dir():
            raise FileNotFoundError("Configured video source is unavailable")
        _verified_roots[root_name] = CONFIGURED_ROOT
        return CONFIGURED_ROOT
    if root_name != SERIES:
        raise FileNotFoundError("Automatic mounting is configured for this pig-video series only.")

    def is_usable(root):
        try:
            if not root.is_dir():
                return False
            # Checking a dated MP4 folder avoids accepting an unrelated
            # directory with the same name on another volume.
            with os.scandir(root) as entries:
                return any(entry.is_dir(follow_symlinks=False) and
                           (re.match(r"^\d{6}-\d{6}", entry.name) or
                            entry.name.startswith("2303"))
                           for entry in entries)
        except OSError:
            return False

    previous = _verified_roots.get(root_name)
    if previous is not None and is_usable(previous):
        return previous
    _verified_roots.pop(root_name, None)

    # Exact research-library location supplied from the mounted CMVM share.
    # The extra "sbms/groups" levels are required; they are NOT present
    # in LIBRARY_PATH, which previously caused false "share not mounted".
    volumes = Path("/Volumes")
    for mount_name in ("cmvm", "cmvm-1", "cmvm-2"):
        actual_root = volumes / mount_name / "sbms" / "groups"
        candidate = actual_root.joinpath(*LIBRARY_PATH, root_name)
        if is_usable(candidate):
            _verified_roots[root_name] = candidate
            return candidate

    volumes = Path("/Volumes")
    if not volumes.is_dir():
        raise FileNotFoundError("macOS /Volumes is not available")

    for mount in volumes.iterdir():
        try:
            if not mount.is_dir():
                continue
            mounts = [mount]
            # DataStore is often exposed under /Volumes/cmvm/cmvm,
            # /Volumes/cmvm/scs, etc. Only inspect the first level.
            with os.scandir(mount) as entries:
                mounts.extend(Path(entry.path) for entry in entries
                              if entry.is_dir(follow_symlinks=False))
            # Directory hierarchies beneath CMVM have an additional
            # department/groups level. Try that explicit prefix before the
            # older shallow-root fallbacks.
            for base in mounts:
                special = base / "groups"
                candidate = special.joinpath(*LIBRARY_PATH, root_name)
                if is_usable(candidate):
                    _verified_roots[root_name] = candidate
                    return candidate
                for skip in range(len(LIBRARY_PATH) + 1):
                    candidate = base.joinpath(*LIBRARY_PATH[skip:], root_name)
                    if is_usable(candidate):
                        _verified_roots[root_name] = candidate
                        return candidate
        except OSError:
            continue
    raise FileNotFoundError(
        "The university SMB share is mounted, but the PiG video library "
        "was not found in its expected research directory."
    )

def discover_catalogue(root_name, start_date, end_date):
    """Scan only this series and matching video dates, without reading MP4 bytes."""
    from datetime import date, datetime
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if (end - start).days not in range(1, 15):
        raise ValueError("Review interval must be between 1 and 14 days")
    root = locate_series_root(root_name)
    found = []
    scanned = 0
    def visit(folder, parts, depth):
        nonlocal scanned
        if depth > 7:
            return
        scanned += 1
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    matched = re.match(r"^(\d{6})-(\d{6})", entry.name)
                    if matched:
                        begin = datetime.strptime(matched.group(1), "%y%m%d").date()
                        finish = datetime.strptime(matched.group(2), "%y%m%d").date()
                        if finish < start or begin >= end:
                            continue
                    visit(entry.path, parts + [entry.name], depth + 1)
                elif entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".mp4"):
                    match = re.search(
                        r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2})-(\d{2})-(\d{2})",
                        entry.name
                    )
                    if not match:
                        continue
                    try:
                        date_only = date(*map(int, match.groups()[:3]))
                    except ValueError:
                        continue
                    if start <= date_only < end:
                        found.append({
                            "name": entry.name, "relative": "/".join(parts + [entry.name]),
                            "timestamp": "-".join(match.groups()[:3]) + "T" +
                                         ":".join(match.groups()[3:])
                        })
    visit(root, [], 0)
    return {"root": root_name, "mount": str(root), "items": found,
            "foldersScanned": scanned}


def _find_source(root_name, relative, expected_size):
    if root_name != SERIES and not root_name.startswith("pig:"):
        raise FileNotFoundError("No verified server mount mapping for this recording")
    if not isinstance(relative, str) or not relative or "\x00" in relative:
        raise ValueError("Invalid relative path")
    pieces = Path(relative).parts
    if (Path(relative).is_absolute() or Path(relative).drive or relative.startswith(("/", "\\")) or len(pieces) > 9 or
            any(part in ("..", ".", "") for part in pieces) or
            not relative.lower().endswith(".mp4")):
        raise ValueError("Video path must be an MP4 within the selected directory")
    if expected_size is not None and (not isinstance(expected_size, int) or expected_size <= 0):
        raise ValueError("Expected video size must be positive when provided")

    def validated(root):
        path = root.joinpath(*pieces)
        try:
            if not path.is_file() or (expected_size is not None and
                                      path.stat().st_size != expected_size):
                return None
            canonical_root = root.resolve(strict=True)
            canonical_path = path.resolve(strict=True)
            canonical_path.relative_to(canonical_root)
            return canonical_path
        except (OSError, ValueError):
            return None

    if CONFIGURED_ROOT is not None or root_name.startswith("pig:"):
        resolved = validated(locate_series_root(root_name))
        if resolved is None:
            raise FileNotFoundError("Video not found within configured source")
        return resolved

    # Candidate root is discovered anew after macOS remounts the share.
    try:
        locate_series_root(root_name)
    except FileNotFoundError:
        pass
    known = _verified_roots.get(root_name)
    if known is not None:
        resolved = validated(known)
        if resolved is not None:
            return resolved
        _verified_roots.pop(root_name, None)

    volumes = Path("/Volumes")
    if not volumes.is_dir():
        raise FileNotFoundError("No macOS /Volumes directory")
    for mount in volumes.iterdir():
        # SMB shares may expose the project hierarchy at different levels.
        # Try known anchored suffixes, never recursively walk the whole mount.
        for skip in range(len(LIBRARY_PATH) + 1):
            root = mount.joinpath(*LIBRARY_PATH[skip:], root_name)
            if not root.is_dir():
                continue
            resolved = validated(root)
            if resolved is not None:
                _verified_roots[root_name] = root
                return resolved
    raise FileNotFoundError("Matching video not found under a verified mounted share")

def register(payload):
    path = _find_source(payload.get("root"), payload.get("relative"),
                        payload.get("size"))
    stamp = path.stat()
    patches = _audio_type_offsets(path)
    token = secrets.token_urlsafe(24)
    with _lock:
        # Keep only recent registrations. No annotation/session data here.
        now = time.monotonic()
        expired = [key for key, entry in _tokens.items()
                   if now - entry["created"] > 7200]
        for key in expired:
            _tokens.pop(key, None)
        _tokens[token] = {
            "path": path, "size": stamp.st_size,
            "mtime": stamp.st_mtime_ns, "patches": patches, "created": now
        }
    return {"url": "/api/network-video?token=" + token,
            "audioTracksExcluded": len(patches), "bytes": stamp.st_size,
            "transport": "http-byte-ranges-with-bounded-read-ahead"}


def _read_and_cache(entry, block_num, key):
    global _cache_bytes
    # Worker fills and immediately caches prefetched blocks; completed
    # Futures never retain uncapped video data for other clips.
    try:
        offset = block_num * BLOCK
        required = min(BLOCK, entry["size"] - offset)
        if required <= 0:
            raise OSError("Requested video block lies outside the original recording")
        with entry["path"].open("rb") as source:
            stamp = os.fstat(source.fileno())
            if (stamp.st_size != entry["size"] or
                    stamp.st_mtime_ns != entry["mtime"]):
                raise OSError("Network recording changed after playback started")
            source.seek(offset)
            # A network read can finish short. Never mistake an incomplete
            # block for complete HEVC bitstream data or put it in the cache.
            parts = []
            remaining = required
            while remaining:
                part = source.read(remaining)
                if not part:
                    raise OSError(
                        "Incomplete network video read at offset %d: missing %d bytes"
                        % (offset + required - remaining, remaining))
                parts.append(part)
                remaining -= len(part)
            data = b"".join(parts)
        with _lock:
            if key not in _cache:
                _cache[key] = data
                _cache_bytes += len(data)
                while _cache_bytes > MAX_CACHE and len(_cache) > 1:
                    _, older = _cache.popitem(last=False)
                    _cache_bytes -= len(older)
            else:
                _cache.move_to_end(key)
            _inflight.pop(key, None)
        return data
    except Exception:
        with _lock:
            _inflight.pop(key, None)
        raise


def _get_block(entry, block_num):
    key = (str(entry["path"]), entry["mtime"], block_num)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        future = _inflight.get(key)
        if future is None:
            future = POOL.submit(_read_and_cache, entry, block_num, key)
            _inflight[key] = future
    return future.result(timeout=60)


def _schedule_readahead(entry, block_num):
    total_blocks = (entry["size"] + BLOCK - 1) // BLOCK
    for n in range(block_num + 1, min(block_num + 4, total_blocks)):
        key = (str(entry["path"]), entry["mtime"], n)
        with _lock:
            if key not in _cache and key not in _inflight:
                _inflight[key] = POOL.submit(_read_and_cache, entry, n, key)


def _overlay_audio(data, absolute_offset, patches):
    for position in patches:
        begin = max(position, absolute_offset)
        end = min(position + 4, absolute_offset + len(data))
        if begin < end:
            if isinstance(data, bytes):
                data = bytearray(data)
            data[begin - absolute_offset:end - absolute_offset] = (
                b"free"[begin - position:end - position]
            )
    return data


def serve(handler, token):
    with _lock:
        entry = _tokens.get(token)
    if entry is None or time.monotonic() - entry["created"] > 7200:
        handler.send_error(404, "Expired video stream")
        return
    size = entry["size"]
    header = handler.headers.get("Range", "")
    match = re.fullmatch(r"bytes=(\d+)-(\d*)", header)
    if header and not match:
        handler.send_error(416, "Unsupported byte range")
        return
    if match:
        start = int(match.group(1))
        requested_end = int(match.group(2)) if match.group(2) else size - 1
        if start >= size or requested_end < start:
            handler.send_response(416)
            handler.send_header("Content-Range", "bytes */" + str(size))
            handler.end_headers()
            return
        end = min(size - 1, requested_end, start + MAX_RESPONSE - 1)
        code = 206
    else:
        start, end, code = 0, size - 1, 200
    # Check the starting block *before* committing a 200/206 response.
    # Missing or changed SMB data must fail explicitly rather than claiming
    # the browser has a complete, valid MP4 range.
    try:
        _get_block(entry, start // BLOCK)
    except (OSError, TimeoutError) as error:
        print("Network video read failed before response:", str(error), flush=True)
        handler.send_error(503, "Network video source temporarily unreadable")
        return
    handler.send_response(code)
    handler.send_header("Content-Type", "video/mp4")
    handler.send_header("Accept-Ranges", "bytes")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Content-Length", str(end - start + 1))
    if code == 206:
        handler.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
    handler.end_headers()
    cursor = start
    try:
        while cursor <= end:
            block_num = cursor // BLOCK
            data = _get_block(entry, block_num)
            _schedule_readahead(entry, block_num)
            offset = cursor % BLOCK
            chunk = data[offset:offset + min(end - cursor + 1, BLOCK - offset)]
            if not chunk:
                raise OSError("Network video ended before expected length")
            chunk = _overlay_audio(chunk, cursor, entry["patches"])
            handler.wfile.write(chunk)
            cursor += len(chunk)
    except (BrokenPipeError, ConnectionResetError):
        # Chrome cancels a range request when seeking: normal behavior.
        return
    except (OSError, TimeoutError) as error:
        print("Network video stream failed:", str(error), flush=True)
