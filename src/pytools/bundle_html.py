import argparse
import base64
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


def to_data_uri(file_path: Path, force_octet_stream: bool = False) -> str:
    mime, _ = mimetypes.guess_type(file_path.name)
    if force_octet_stream or not mime:
        mime = "application/octet-stream"
    encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def resolve_local_path(base_dir: Path, raw_url: str) -> Path | None:
    raw_url = raw_url.strip()
    if not raw_url or raw_url.startswith(("http://", "https://", "data:", "mailto:", "#", "javascript:")):
        return None
    clean_path = unquote(urlsplit(raw_url).path)
    candidate = (base_dir / clean_path.lstrip("/")).resolve()
    try:
        candidate.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def bundle_html(input_html: Path, output_html: Path, attach_exts: set[str]) -> None:
    base_dir = input_html.parent
    html = input_html.read_text(encoding="utf-8", errors="replace")

    # 1. <img src="..."> 치환
    def replace_img(match: re.Match) -> str:
        prefix, src, suffix = match.group(1), match.group(2), match.group(3)
        target = resolve_local_path(base_dir, src)
        if not target:
            return match.group(0)
        return f"{prefix}{to_data_uri(target)}{suffix}"

    html = re.sub(
        r'(<img\b[^>]*?\bsrc=["\'])([^"\']+)(["\'][^>]*>)',
        replace_img,
        html,
        flags=re.IGNORECASE,
    )

    # 2. CSS url(...) 치환
    def replace_css_url(match: re.Match) -> str:
        quote, url = match.group(1), match.group(2)
        target = resolve_local_path(base_dir, url)
        if not target:
            return match.group(0)
        return f"url({quote}{to_data_uri(target)}{quote})"

    html = re.sub(
        r'url\((["\']?)([^"\')]+)\1\)',
        replace_css_url,
        html,
        flags=re.IGNORECASE,
    )

    # 3. 첨부파일 <a href="..."> 치환 + download 속성 부여
    def replace_link(match: re.Match) -> str:
        attrs_before, href, attrs_after, inner = (
            match.group(1),
            match.group(2),
            match.group(3),
            match.group(4),
        )
        target = resolve_local_path(base_dir, href)
        if not target:
            return match.group(0)
        if attach_exts and target.suffix.lower() not in attach_exts:
            return match.group(0)
        data_uri = to_data_uri(target, force_octet_stream=True)
        tag_attrs = f"{attrs_before}{attrs_after}"
        download_attr = "" if re.search(r"\bdownload\b", tag_attrs, re.IGNORECASE) else f' download="{target.name}"'
        return f'<a{attrs_before}href="{data_uri}"{attrs_after}{download_attr}>{inner}</a>'

    html = re.sub(
        r'<a\b([^>]*?)\bhref=["\']([^"\']+)["\']([^>]*)>(.*?)</a>',
        replace_link,
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )

    output_html.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input_html", type=Path)
    parser.add_argument("output_html", type=Path)
    parser.add_argument(
        "--exts",
        nargs="*",
        default=[".pdf", ".zip", ".7z", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt"],
    )
    args = parser.parse_args()
    bundle_html(args.input_html, args.output_html, {e.lower() for e in args.exts})