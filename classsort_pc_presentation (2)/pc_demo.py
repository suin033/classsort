"""인터넷 없이 사용할 수 있는 PC용 보조 실행 프로그램 (pypdf 설치 필요)."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from core import SUBJECTS, analyze_file, parse_range, select_files, make_zip, merge_pdf


def new_output(base):
    folder = base / 'ClassSort_정리결과'
    number = 2
    while folder.exists():
        folder = base / f'ClassSort_정리결과_{number}'
        number += 1
    folder.mkdir()
    return folder


def main():
    base = Path(__file__).resolve().parent
    print('공부는 내가 할게. 정리는 네가 해.')
    source = input('PDF 폴더 경로 (Enter: 발표용 예시): ').strip().strip('"')
    folder = Path(source).expanduser() if source else base / 'demo_files'
    if not folder.is_dir():
        print('폴더가 존재하지 않습니다.')
        return
    rows = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() == '.pdf':
            rows.append(analyze_file(path.name, path.read_bytes()))
    if not rows:
        print('PDF 파일이 없습니다.')
        return
    print('\n[자동 분류 결과]')
    for row in rows:
        print(f"{row['name']} -> {row['subject']} / {row['number']}{row['kind']} ({row['reason']})")
    print('\n[시험 과목 선택]')
    subjects = list(SUBJECTS)
    for i in range(len(subjects)):
        print(f'{i + 1}. {subjects[i]}')
    try:
        choice = int(input('과목 번호 (Enter: 1): ') or '1')
        if not 1 <= choice <= len(subjects):
            raise ValueError('과목 번호를 확인하세요.')
        subject = subjects[choice - 1]
        kind = input('단원 유형: 장/절/주차 (Enter: 장): ').strip() or '장'
        if kind not in ['장', '절', '주차']:
            raise ValueError('단원 유형을 확인하세요.')
        default = {'장': '27~31', '절': '5.1~5.2', '주차': '1~5'}[kind]
        expected = parse_range(input(f'시험범위 (Enter: {default}): ') or default, kind)
    except ValueError as error:
        print(error)
        return
    selected, missing = select_files(rows, subject, kind, expected)
    output = new_output(base)
    # 직접 만든 ZIP 내부 경로만 사용하여 실제 폴더 생성 (원본은 유지).
    with ZipFile(BytesIO(make_zip(rows))) as archive:
        archive.extractall(output / '과목별_자료')
    if selected:
        with ZipFile(BytesIO(make_zip(selected))) as archive:
            archive.extractall(output / '시험대비_학습팩')
        try:
            (output / '시험대비_통합.pdf').write_bytes(merge_pdf(selected))
        except Exception:
            print('PDF 병합 실패: 개별 자료를 이용하세요.')
    print(f'선택 파일: {len(selected)}개')
    print(f'단원 확인율: {(len(expected)-len(missing))/len(expected):.0%}')
    if missing:
        print('자료 미확인: ' + ', '.join(f'{n}{kind}' for n in missing))
    print(f'정리 결과 저장 위치: {output}')


if __name__ == '__main__':
    main()
