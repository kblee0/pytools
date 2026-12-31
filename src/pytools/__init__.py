import sys

from pytools import bundle_html, extract_csvcols, find_drmfiles, patch_font
from pytools._cli import UnifiedHelpFormatter, configure_parser_groups, create_parser

TOOLS = (
    bundle_html,
    extract_csvcols,
    find_drmfiles,
    patch_font,
)


def build_parser():
    """pytools 멀티 툴 루트 ArgumentParser를 구성합니다."""
    parser = create_parser(
        prog="pytools",
        usage="pytools [-h] <command> [options]",
        description="다양한 유틸리티 작업을 수행하는 Python 멀티 툴 CLI입니다.",
        epilog="예시:\n  pytools <command> --help   각 명령어의 상세 도움말 확인",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        title="명령어 (Commands)",
        metavar="<command>",
    )

    for tool in TOOLS:
        subparser = subparsers.add_parser(
            tool.COMMAND_NAME,
            prog=f"pytools {tool.COMMAND_NAME}",
            help=tool.COMMAND_HELP,
            description=tool.COMMAND_DESC,
            epilog=getattr(tool, "COMMAND_EPILOG", None),
            formatter_class=UnifiedHelpFormatter,
            add_help=False,
        )
        configure_parser_groups(subparser)
        tool.add_arguments(subparser)
        subparser.set_defaults(func=tool.run)

    return parser


def main(argv: list[str] | None = None) -> None:
    """pytools CLI 엔트리포인트."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        sys.exit(0)
    args.func(args)


if __name__ == "__main__":
    main()
