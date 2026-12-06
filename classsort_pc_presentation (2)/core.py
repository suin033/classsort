"""분류 및 학습팩 생성: 화면과 분리한 핵심 코드."""
import re
import unicodedata
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from pypdf import PdfReader, PdfWriter

# 과목별 키워드: 실제 수업에 맞게 수정할 수 있다.
SUBJECTS = {
    '일반물리학2': ['일반물리학2', '물리학2', '물리2', '직류회로', '자기장', '패러데이', '자기유도', 'physics', 'direct current circuits', 'magnetic fields', 'faraday', 'inductance'],
    '전산선형대수학': ['전산선형대수', '선형대수', '고유값', '고윳값', '직교성', '행렬식', 'linear algebra', 'eigenvalues', 'orthogonality'],
    '프로그래밍언어및실습2': ['프로그래밍', '파이썬', 'python', 'programming'],
    '일반물리학실험2': ['물리학실험', '물리실험', '일물실', '렌즈실험', '등전위선', 'physics lab'],
    '산업공학개론': ['산업공학', '공급사슬', '제조시스템', 'industrial engineering'],
}
UNKNOWN = '분류 보류'


def normalize(text):
    return unicodedata.normalize('NFC', text).lower()


def classify_subject(text):
    """수업 문법: 딕셔너리, 중첩 for, in, if, append, return."""
    text = normalize(text)
    matched = []
    for subject in SUBJECTS:
        for keyword in SUBJECTS[subject]:
            if normalize(keyword) in text:
                matched.append(subject)
                break
    return matched


def find_units(text):
    """장/주차는 명시된 표기, 절은 제목 앞의 5.1 같은 번호만 추출."""
    text = normalize(text)
    units = []
    patterns = [
        ('장', r'(?:\bch(?:apter)?\.?\s*(\d{1,2})\b)|(\d{1,2})\s*장'),
        ('주차', r'(?:\bweek\s*(\d{1,2})\b)|(\d{1,2})\s*주차'),
        ('절', r'(?:^|\n)\s*(?:section\s*)?(\d{1,2}\.\d{1,2})(?=\s|[가-힣_.)]|$)'),
    ]
    for kind, pattern in patterns:
        for match in re.finditer(pattern, text):
            for value in match.groups():
                if value is not None:
                    # 06.02 -> 6.2, 027 -> 27 (패턴 범위 안에서)
                    number = '.'.join(str(int(x)) for x in value.split('.'))
                    unit = (kind, number)
                    if unit not in units:
                        units.append(unit)
    return units


def analyze_file(name, data):
    # PDF 전체를 열 수 있는지 확인하고 앞 2페이지에서 텍스트를 읽는다.
    text = ''
    note = ''
    valid = True
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted or len(reader.pages) == 0:
            raise ValueError('암호화 또는 빈 PDF')
        for page in reader.pages[:2]:
            text += (page.extract_text() or '') + '\n'
        if not text.strip():
            note = '텍스트 없음: 파일명만 분석'
    except Exception:
        note = 'PDF 읽기 오류: 병합 제외'
        valid = False
        text = ''

    name_matches = classify_subject(name)
    body_matches = classify_subject(text)
    candidates = []
    for subject in name_matches + body_matches:
        if subject not in candidates:
            candidates.append(subject)
    if len(candidates) == 1:
        subject = candidates[0]
        if subject in name_matches:
            reason = '파일명 키워드'
        else:
            reason = 'PDF 내부 키워드'
    else:
        subject = UNKNOWN
        reason = '키워드 충돌' if candidates else '과목 단서 없음'

    filename_units = find_units(name)
    body_units = find_units(text)
    # 제목(파일명)의 명시적 번호 우선. 같은 유형의 번호가 내용과 충돌하면 보류.
    units = filename_units if filename_units else body_units
    if len(units) == 1:
        kind, number = units[0]
        if filename_units and any(u[0] == kind and u[1] != number for u in body_units) and units[0] not in body_units:
            kind, number = '', ''
            note += ' / 단원 번호 충돌'
    else:
        kind, number = '', ''
        if len(units) > 1:
            note += ' / 단원 후보 여러 개'
    return {'name': name, 'data': data, 'subject': subject, 'kind': kind,
            'number': number, 'reason': reason, 'note': note, 'valid': valid}


def parse_range(text, kind):
    """예: 27~31, 27,29,31, 5.1~5.3, 5.1,6.2. 절은 장을 넘는 범위 대신 직접 나열."""
    result = []
    for item in text.replace(' ', '').replace('–', '~').replace('-', '~').split(','):
        parts = item.split('~')
        if len(parts) not in (1, 2) or not all(parts):
            raise ValueError('시험범위 형식을 확인하세요.')
        pattern = r'[1-9]\d?\.[1-9]\d?' if kind == '절' else r'[1-9]\d?'
        for value in parts:
            if not re.fullmatch(pattern, value):
                raise ValueError('장/주차는 정수, 절은 5.1 형태로 입력하세요.')
        if kind == '절':
            first = parts[0].split('.')
            last = parts[-1].split('.')
            if first[0] != last[0]:
                raise ValueError('서로 다른 장의 절 범위는 쉼표로 나누어 입력하세요.')
            start, end = int(first[1]), int(last[1])
            prefix = first[0] + '.'
        else:
            start, end = int(parts[0]), int(parts[-1])
            prefix = ''
        if start > end:
            raise ValueError('시작 번호가 끝 번호보다 큽니다.')
        for number in range(start, end + 1):
            value = f'{prefix}{number}'
            if value not in result:
                result.append(value)
    return result


def select_files(rows, subject, kind, expected):
    """발표 핵심: 조건문, 반복문, 리스트, append, in, return."""
    selected = []
    found = []
    for file in rows:
        if file['subject'] == subject and file['kind'] == kind and file['number'] in expected and file['valid']:
            selected.append(file)
            if file['number'] not in found:
                found.append(file['number'])
    missing = []
    for number in expected:
        if number not in found:
            missing.append(number)
    selected.sort(key=unit_key)
    return selected, missing


def unit_key(file):
    # 5.10이 5.2보다 앞에 오는 문자열 정렬 오류를 막는다.
    return tuple(int(x) for x in file['number'].split('.'))


def make_zip(rows):
    output = BytesIO()
    used = []
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for file in rows:
            name = file['name'].replace('\\', '/').split('/')[-1]
            folder = file['subject']
            if file['kind'] and file['number']:
                folder += f"/{file['number']}{file['kind']}"
            path = f'{folder}/{name}'
            count = 2
            while path in used:
                path = f'{folder}/{count}_{name}'
                count += 1
            used.append(path)
            archive.writestr(path, file['data'])
    return output.getvalue()


def merge_pdf(rows):
    # 전체 PDF 페이지를 단원 순서대로 복사한다. 첫 2쪽만 복사하는 것이 아니다.
    writer = PdfWriter()
    for file in rows:
        reader = PdfReader(BytesIO(file['data']))
        for page in reader.pages:
            writer.add_page(page)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()
