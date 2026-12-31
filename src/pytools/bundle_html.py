import argparse
import base64
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from pytools._cli import create_parser

COMMAND_NAME = "bundle-html"
COMMAND_HELP = "HTML 내 로컬 리소스(이미지, CSS, 첨부파일)를 인라인 번들링합니다."
COMMAND_DESC = (
    "HTML 파일 내의 로컬 <img>, CSS url(...), 첨부파일 <a href=\"...\"> 리소스를\n"
    "Base64 Data URI로 변환하여 단일 HTML 파일로 번들링합니다."
)
DEFAULT_EXTS = [".pdf", ".zip", ".7z", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt"]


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


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """bundle-html 명령어의 인자와 옵션을 파서에 등록합니다."""
    parser.add_argument("input_html", type=Path, help="입력 HTML 파일 경로")
    parser.add_argument("output_html", type=Path, help="번들링된 출력 HTML 파일 경로")
    parser.add_argument(
        "--exts",
        nargs="*",
        metavar="EXT",
        default=DEFAULT_EXTS,
        help="Base64 인라인 첨부할 링크 확장자 목록 (기본값: 주요 문서/압축 파일 확장자)",
    )


def run(args: argparse.Namespace) -> None:
    """파싱된 인자로 HTML 번들링을 실행합니다."""
    bundle_html(args.input_html, args.output_html, {e.lower() for e in args.exts})


def main(argv: list[str] | None = None) -> None:
    parser = create_parser(prog=f"pytools {COMMAND_NAME}", description=COMMAND_DESC)
    add_arguments(parser)
    args = parser.parse_args(argv)
    run(args)


if __name__ == "__main__":
    main()
