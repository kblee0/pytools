#!/usr/bin/env python3
import argparse
import os
import sys

from concurrent.futures import ThreadPoolExecutor

from pytools._cli import create_parser

COMMAND_NAME = "find-drm"
COMMAND_HELP = '지정 디렉토리에서 "SCDSA00" 헤더를 가진 DRM 문서를 고속 탐색합니다.'
COMMAND_DESC = (
    '지정된 디렉토리 내의 파일 중 내용이 "SCDSA00"로 시작하는 파일 목록을 FullPath로 출력합니다.\n'
    "Windows 환경에서 대용량 파일을 고속으로 탐색할 수 있도록 병렬 처리됩니다."
)
COMMAND_EPILOG = (
    "참고 (Notes):\n"
    "  - 디렉토리를 생략할 경우 현재 디렉토리('.')를 대상으로 탐색을 진행합니다.\n"
    "  - Windows의 파일 경로 길이 제한(260자)을 우회하려면 경로 앞에 '\\\\?\\'를 붙여 실행하세요.\n"
    "    예: pytools find-drm -r -d \\\\?\\C:\\TargetDir"
)

# 글로벌 상수 설정
TARGET_STR = b"SCDSA00"
TARGET_LEN = len(TARGET_STR)

# 문서 파일 확장자 세트
DOC_EXTENSIONS = {
    '.doc', '.docx', '.docm',
    '.xls', '.xlsx', '.xlsm',
    '.ppt', '.pptx', '.pptm',
    '.pdf'
}

def check_file_and_print(file_path):
    """파일의 시작 부분을 고속 체크하고 매칭 시 즉시 출력합니다."""
    try:
        with open(file_path, 'rb') as f:
            if f.read(TARGET_LEN) == TARGET_STR:
                sys.stdout.write(file_path + '\n')
    except (PermissionError, FileNotFoundError):
        pass

def scan_and_submit(base_dir, recursive, doc_only, executor):
    """os.scandir을 이용하여 디렉토리를 고속 스캔하고 스레드 풀에 작업을 할당합니다."""
    stack = [base_dir]

    while stack:
        current_dir = stack.pop()
        try:
            with os.scandir(current_dir) as it:
                for entry in it:
                    try:
                        if entry.is_file(follow_symlinks=False):
                            if doc_only:
                                _, ext = os.path.splitext(entry.name)
                                if ext.lower() not in DOC_EXTENSIONS:
                                    continue

                            executor.submit(check_file_and_print, entry.path)

                        elif recursive and entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                    except OSError:
                        continue
        except OSError:
            continue

def add_arguments(parser: argparse.ArgumentParser) -> None:
    """find-drm 명령어의 인자와 옵션을 파서에 등록합니다."""
    parser.add_argument(
        "directories",
        nargs="*",
        default=["."],
        help="탐색할 대상 디렉토리 목록 (생략 시 현재 디렉토리 '.')",
    )
    parser.add_argument(
        "-r", "--recursive", action="store_true", help="하위 디렉토리까지 재귀적으로 탐색"
    )
    parser.add_argument(
        "-d",
        "--doc-only",
        action="store_true",
        help="오피스 및 PDF 문서 파일(*.doc?, *.xls?, *.ppt?, *.pdf)만 필터링하여 탐색",
    )


def run(args: argparse.Namespace) -> None:
    """파싱된 인자로 DRM 파일 고속 탐색을 실행합니다."""
    # Windows 표준 출력 최적화
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding='utf-8', errors='ignore', line_buffering=False)

    # 대상 디렉토리 결정 및 절대경로 변환
    directories = [os.path.abspath(d) for d in args.directories] if args.directories else [os.path.abspath('.')]

    # I/O 병렬 처리를 위한 최적의 스레드 수 세팅
    max_workers = (os.cpu_count() or 4) * 5

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for target_dir in directories:
            if os.path.isdir(target_dir):
                scan_and_submit(target_dir, args.recursive, args.doc_only, executor)
            else:
                sys.stderr.write(f"경고: '{target_dir}'는 유효한 디렉토리가 아닙니다.\n")


def main(argv: list[str] | None = None) -> None:
    parser = create_parser(
        prog=f"pytools {COMMAND_NAME}",
        description=COMMAND_DESC,
        epilog=COMMAND_EPILOG,
    )
    add_arguments(parser)
    args = parser.parse_args(argv)
    run(args)


if __name__ == "__main__":
    main()
