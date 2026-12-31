#!/usr/bin/env python3
"""
TTF Font Batch Patcher Tool (Fixed)
- FixedPitch 설정 (post.isFixedPitch = 1, OS/2 Panose bProportionalAdvance = 9)
- Ligature(합자) 제거 (GSUB Feature & Lookup 완벽 제거)
- 다중 파일/와일드카드 일괄 처리 지원
- 원본 덮어쓰기 또는 지정한 .ttc 파일 패키징 기능
"""

import argparse
import glob
import os
import sys
from fontTools.ttLib import TTFont, TTCollection

from pytools._cli import create_parser

COMMAND_NAME = "patch-font"
COMMAND_HELP = "TTF 폰트의 FixedPitch 설정, 합자(Ligature) 제거 및 TTC 패키징을 수행합니다."
COMMAND_DESC = (
    "TTF 폰트 파일 일괄 패치 도구입니다.\n"
    "FixedPitch 메타데이터 설정, GSUB 합자(Ligature) 제거 및 .ttc 패키징을 지원합니다."
)


def apply_fixed_pitch(font: TTFont) -> None:
    """폰트의 FixedPitch 관련 메타데이터 플래그를 설정합니다."""
    if 'post' in font:
        font['post'].isFixedPitch = 1

    if 'OS/2' in font and hasattr(font['OS/2'], 'panose'):
        font['OS/2'].panose.bProportionalAdvance = 9


def remove_ligatures(font: TTFont) -> None:
    """GSUB 테이블에서 Ligature 관련 Feature 및 Lookup을 완전히 제거합니다."""
    if 'GSUB' not in font or not font['GSUB'].table:
        return

    gsub = font['GSUB'].table
    if not gsub.FeatureList or not gsub.LookupList:
        return

    # 합자 관련 OpenType Feature 태그
    liga_tags = {'liga', 'dlig', 'calt', 'rclt'}

    target_lookup_indices = set()
    new_feature_records = []

    # 1. FeatureList에서 합자 관련 Feature 수집 및 선별
    for feature_record in gsub.FeatureList.FeatureRecord:
        if feature_record.FeatureTag in liga_tags:
            if feature_record.Feature.LookupListIndex:
                target_lookup_indices.update(feature_record.Feature.LookupListIndex)
        else:
            new_feature_records.append(feature_record)

    # 2. LookupList 자체의 Type 4/7(Ligature) 수집
    for idx, lookup in enumerate(gsub.LookupList.Lookup):
        if lookup.LookupType == 4:
            target_lookup_indices.add(idx)
        elif lookup.LookupType == 7:
            for subtable in lookup.SubTable:
                if getattr(subtable, "ExtensionLookupType", None) == 4:
                    target_lookup_indices.add(idx)
                    break

    if not target_lookup_indices:
        return

    # 3. FeatureList 갱신
    gsub.FeatureList.FeatureRecord = new_feature_records
    gsub.FeatureList.FeatureCount = len(new_feature_records)

    # 4. LookupList 재구성 및 인덱스 매핑 테이블 생성
    old_lookups = gsub.LookupList.Lookup
    new_lookups = []
    index_map = {}

    for old_idx, lookup in enumerate(old_lookups):
        if old_idx not in target_lookup_indices:
            index_map[old_idx] = len(new_lookups)
            new_lookups.append(lookup)

    gsub.LookupList.Lookup = new_lookups
    gsub.LookupList.LookupCount = len(new_lookups)

    # 5. 남은 Feature들의 LookupIndex 참조 갱신
    for feature_record in gsub.FeatureList.FeatureRecord:
        feature = feature_record.Feature
        if feature.LookupListIndex:
            feature.LookupListIndex = [
                index_map[i] for i in feature.LookupListIndex if i in index_map
            ]
            feature.LookupCount = len(feature.LookupListIndex)


def patch_font(font_path: str, set_fixed: bool, remove_liga: bool) -> TTFont:
    """단일 TTF 파일 처리 후 TTFont 객체 반환"""
    font = TTFont(font_path)

    if set_fixed:
        apply_fixed_pitch(font)

    if remove_liga:
        remove_ligatures(font)

    return font


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """patch-font 명령어의 인자와 옵션을 파서에 등록합니다."""
    parser.add_argument(
        "inputs", nargs="+", help="패치할 TTF 파일 목록 또는 패턴 (예: *.ttf font.ttf)"
    )
    parser.add_argument(
        "-f", "--fixed-pitch", action="store_true", help="FixedPitch 속성 설정"
    )
    parser.add_argument(
        "-l", "--remove-ligatures", action="store_true", help="Ligature(합자) 제거"
    )
    parser.add_argument(
        "-o", "--output", metavar="FILE", type=str, help="패치 결과를 묶어서 생성할 output.ttc 파일 경로"
    )


def run(args: argparse.Namespace) -> None:
    """파싱된 인자로 TTF 폰트 일괄 패치를 실행합니다."""
    input_files = []
    for pattern in args.inputs:
        matched = glob.glob(pattern)
        if matched:
            input_files.extend(matched)
        elif os.path.exists(pattern):
            input_files.append(pattern)

    input_files = list(dict.fromkeys(input_files))
    input_files = [f for f in input_files if f.lower().endswith(".ttf")]

    if not input_files:
        print("[!] 패치할 대상 TTF 파일을 찾지 못했습니다.", file=sys.stderr)
        sys.exit(1)

    print(f"[*] 총 {len(input_files)}개 파일 패치 시작")
    print(f"    - FixedPitch 설정: {'예' if args.fixed_pitch else '아니오'}")
    print(f"    - Ligature 제거:   {'예' if args.remove_ligatures else '아니오'}")

    patched_fonts = []

    for file_path in input_files:
        try:
            print(f" -> 처리 중: {file_path}")
            font = patch_font(file_path, args.fixed_pitch, args.remove_ligatures)
            patched_fonts.append((file_path, font))
        except Exception as e:
            print(f" [!] {file_path} 처리 중 오류 발생: {e}", file=sys.stderr)

    if not patched_fonts:
        print("[!] 성공적으로 처리된 폰트가 없습니다.", file=sys.stderr)
        sys.exit(1)

    if args.output:
        out_ttc_path = args.output
        if not out_ttc_path.lower().endswith(".ttc"):
            out_ttc_path += ".ttc"

        print(f"[*] 결과를 단일 TTC 파일로 생성 중: {out_ttc_path}")
        ttc = TTCollection()
        for _, font in patched_fonts:
            ttc.fonts.append(font)
        ttc.save(out_ttc_path)
        print("[+] TTC 생성 완료!")
    else:
        print("[*] 기존 원본 TTF 파일에 패치 결과를 덮어씁니다.")
        for original_path, font in patched_fonts:
            font.save(original_path)
            print(f" [+] 저장 완료: {original_path}")


def main(argv: list[str] | None = None) -> None:
    parser = create_parser(prog=f"pytools {COMMAND_NAME}", description=COMMAND_DESC)
    add_arguments(parser)
    args = parser.parse_args(argv)
    run(args)


if __name__ == "__main__":
    main()