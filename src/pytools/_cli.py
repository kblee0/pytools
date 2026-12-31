import argparse
from typing import Any


class UnifiedHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """모든 pytools 커맨드에서 동일한 도움말 레이아웃을 제공하는 포매터."""

    def __init__(self, prog: str) -> None:
        super().__init__(prog, max_help_position=30, width=100)


def create_parser(
    prog: str,
    description: str,
    epilog: str | None = None,
    usage: str | None = None,
) -> argparse.ArgumentParser:
    """통일된 포맷의 ArgumentParser를 생성합니다."""
    kwargs: dict[str, Any] = {
        "prog": prog,
        "description": description,
        "epilog": epilog,
        "formatter_class": UnifiedHelpFormatter,
        "add_help": False,
    }
    if usage is not None:
        kwargs["usage"] = usage

    parser = argparse.ArgumentParser(**kwargs)
    configure_parser_groups(parser)
    return parser


def configure_parser_groups(parser: argparse.ArgumentParser) -> None:
    """파서의 섹션 제목과 기본 -h/--help 옵션을 통일된 형식으로 설정합니다."""
    parser._positionals.title = "인자 (Arguments)"
    parser._optionals.title = "옵션 (Options)"
    parser.add_argument(
        "-h",
        "--help",
        action="help",
        default=argparse.SUPPRESS,
        help="도움말 메시지를 출력하고 종료합니다.",
    )
