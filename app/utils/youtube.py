from urllib.parse import parse_qs, urlparse


def _parse_youtube_seconds(value: str | None) -> int | None:
    if value is None:
        return None

    text = str(value).strip().lower()
    try:
        if text.endswith("s"):
            text = text[:-1]
        return max(0, int(float(text)))
    except (TypeError, ValueError):
        return None


def extract_youtube_video_id(url: str | None) -> str | None:
    if not url:
        return None

    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path_parts = [part for part in parsed.path.split("/") if part]

    if "youtu.be" in host and path_parts:
        return path_parts[0] or None

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        query_video_id = parse_qs(parsed.query).get("v")
        if query_video_id and query_video_id[0]:
            return query_video_id[0]

        if len(path_parts) >= 2 and path_parts[0] in {"embed", "shorts", "live"}:
            return path_parts[1] or None

    return None


def extract_youtube_start_sec(url: str | None) -> int | None:
    if not url:
        return None

    query = parse_qs(urlparse(url.strip()).query)
    value = (query.get("t") or query.get("start") or [None])[0]
    return _parse_youtube_seconds(value)


def extract_youtube_end_sec(url: str | None) -> int | None:
    if not url:
        return None

    query = parse_qs(urlparse(url.strip()).query)
    value = (query.get("end") or query.get("end_sec") or [None])[0]
    return _parse_youtube_seconds(value)
