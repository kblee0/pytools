#!/usr/bin/env python3
import sys
import os
from concurrent.futures import ThreadPoolExecutor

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

def print_help():
    """도움말 메시지를 출력합니다."""
    help_text = """
사용법 (Usage):
  python drmst.py [-r] [-d] [-h] [디렉토리1] [디렉토리2] ... [디렉토리n]

설명 (Description):
  지정된 디렉토리 내의 파일 중 내용이 "SCDSA00"로 시작하는 파일 목록을 FullPath로 출력합니다.
  Windows 환경에서 수백만 개 이상의 대용량 파일을 고속으로 탐색할 수 있도록 튜닝되었습니다.

옵션 (Options):
  -r  : 하위 디렉토리까지 재귀적으로(Recursive) 탐색합니다.
  -d  : 오피스 및 PDF 문서 파일(*.doc?, *.xls?, *.ppt?, *.pdf)만 필터링하여 탐색합니다.
        (매칭되지 않는 파일은 디스크 읽기를 생략하므로 탐색 속도가 극대화됩니다.)
  -h  : 도움말 메시지를 출력하고 즉시 종료합니다.

참고 (Notes):
  - 디렉토리를 생략할 경우 현재 디렉토리('.')를 대상으로 탐색을 진행합니다.
  - Windows의 파일 경로 길이 제한(260자)을 우회하려면 디렉토리 경로 앞에 '\\\\?\\'를 붙여 실행하세요.
    예: python drmst.py -r -d \\\\?\\C:\\TargetDir
"""
    sys.stdout.write(help_text.lstrip())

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

def main():
    # Windows 표준 출력 최적화
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding='utf-8', errors='ignore', line_buffering=False)

    args = sys.argv[1:]
    
    # -h (Help) 옵션 확인 시 즉시 종료 (최우선 처리)
    if '-h' in args:
        print_help()
        sys.exit(0)
    
    # -r (하위 디렉토리 탐색) 옵션 확인
    recursive = False
    if '-r' in args:
        recursive = True
        args.remove('-r')
        
    # -d (문서 파일 전용 필터) 옵션 확인
    doc_only = False
    if '-d' in args:
        doc_only = True
        args.remove('-d')
        
    # 대상 디렉토리 결정 및 절대경로 변환
    directories = [os.path.abspath(d) for d in args] if args else [os.path.abspath('.')]
    
    # I/O 병렬 처리를 위한 최적의 스레드 수 세팅
    max_workers = (os.cpu_count() or 4) * 5
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for target_dir in directories:
            if os.path.isdir(target_dir):
                scan_and_submit(target_dir, recursive, doc_only, executor)
            else:
                sys.stderr.write(f"경고: '{target_dir}'는 유효한 디렉토리가 아닙니다.\n")

if __name__ == "__main__":
    main()