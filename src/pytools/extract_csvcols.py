import argparse
import csv
import glob

import pandas as pd

from pytools._cli import create_parser

COMMAND_NAME = "extract-csv"
COMMAND_HELP = "CSV 파일에서 지정한 컬럼을 추출하여 새 CSV로 저장합니다."
COMMAND_DESC = (
    "컬럼 목록 CSV 파일에 정의된 컬럼들을 입력 CSV 파일(들)에서 추출하고,\n"
    "중복 컬럼(.1, .2 등)을 병합하여 새로운 CSV 파일로 저장합니다."
)


def extract_columns_to_new_csv(param: object):
    # 컬럼 목록 CSV 파일 읽기
    columns = pd.read_csv(param.columns, encoding=param.ienc, header=None).values.tolist()[0]
    write_mode = 'w'
    print_head = not param.noheader
    oencoding = param.oenc

    for filename in param.files:
        # 입력 CSV 파일 읽기
        df = pd.read_csv(filename, encoding=param.ienc, dtype=str)
        df.fillna('', inplace=True)

        # 지정된 컬럼 추출 및 병합
        new_df = pd.DataFrame()
        for column in columns:
            if column in df.columns:
                new_df[column] = df[column]

                for i in range(1,100):
                    rcol = column if i == 0 else column + "." + str(i)
                    if rcol in df.columns:
                        new_df[column] = new_df[column].astype(str) + ',' + df[rcol].astype(str)
                    else:
                        break
                if i > 1: new_df[column] = new_df[column].str.rstrip(',')
            else:
                new_df[column] = ""

        # 새로운 CSV 파일로 저장
        new_df.to_csv(param.output, mode=write_mode, encoding=param.oenc, index=False, header=print_head, quoting=csv.QUOTE_ALL)
        write_mode = 'a'
        print_head = False
        if oencoding == 'utf-8-sig': oencoding = 'utf-8'

def add_arguments(parser: argparse.ArgumentParser) -> None:
    """extract-csv 명령어의 인자와 옵션을 파서에 등록합니다."""
    parser.add_argument("files", nargs="+", help="입력 CSV 파일 경로 또는 와일드카드 패턴")
    parser.add_argument(
        "-c", "--columns", metavar="FILE", required=True, help="추출할 컬럼 목록이 담긴 CSV 파일 경로"
    )
    parser.add_argument("-o", "--output", metavar="FILE", required=True, help="출력 CSV 파일 경로")
    parser.add_argument(
        "--ienc", metavar="ENCODING", default="utf-8", help="입력 파일 인코딩 (기본값: utf-8)"
    )
    parser.add_argument(
        "--oenc", metavar="ENCODING", default="utf-8-sig", help="출력 파일 인코딩 (기본값: utf-8-sig)"
    )
    parser.add_argument(
        "-n", "--noheader", action="store_true", default=False, help="출력 CSV에 헤더를 포함하지 않음"
    )


def run(args: argparse.Namespace) -> None:
    """파싱된 인자로 CSV 컬럼 추출을 실행합니다."""
    rfiles = []
    for file in args.files:
        rfiles.extend(sorted(glob.glob(file)))

    args.files = rfiles
    extract_columns_to_new_csv(args)


def main(argv: list[str] | None = None) -> None:
    parser = create_parser(prog=f"pytools {COMMAND_NAME}", description=COMMAND_DESC)
    add_arguments(parser)
    args = parser.parse_args(argv)
    run(args)


if __name__ == "__main__":
    main()
