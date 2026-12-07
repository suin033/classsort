import streamlit as st
from pathlib import Path
from core import (UNKNOWN, analyze_all, safe_subject, parse_range,
                  select_files, make_zip, merge_pdf)

st.set_page_config(page_title='공부는 내가 할게', page_icon='📚', layout='wide')
st.title('공부는 내가 할게. 정리는 네가 해.')
st.caption('강의자료 자동 폴더링 · 시험 대비 학습팩 · 통합 PDF')
st.info('PDF를 업로드하고 과목과 시험범위를 선택하세요. 원본은 변경하지 않습니다.')

uploads = st.file_uploader('강의자료 PDF 선택', type=['pdf'], accept_multiple_files=True)
demo = st.checkbox('발표용 예시 자료 사용', value=False)

# 파일 이름과 파일 데이터를 리스트에 저장한다.
files = []
if uploads:
    for file in uploads:
        files.append((file.name, file.getvalue()))
elif demo:
    for path in sorted((Path(__file__).parent / 'demo_files').glob('*.pdf')):
        files.append((path.name, path.read_bytes()))

if not files:
    st.stop()

with st.expander('선택 사항: 과목별 별칭/키워드 등록'):
    rules_text = st.text_area('한 줄에 과목명: 별칭, 키워드', placeholder='예: 공업수학: 라플라스, 푸리에')
    custom_rules = {}
    for line in rules_text.splitlines():
        if ':' in line:
            name, words = line.split(':', 1)
            name = safe_subject(name)
            if name and name != UNKNOWN:
                custom_rules[name] = [word.strip() for word in words.split(',') if word.strip()]

with st.spinner('과목명 자동 발견 및 PDF 분석 중...'):
    rows, rules = analyze_all(files, custom_rules)

st.caption('자동 발견/등록 과목: ' + (', '.join(rules) if rules else '없음'))

# 자동 분류가 어려운 경우에만 확인한다. 새 과목명도 입력할 수 있다.
with st.expander('분류 결과 직접 수정 (필요한 경우)'):
    import hashlib
    for i, file in enumerate(rows):
        st.write(file['name'])
        key = f"{i}_{hashlib.sha256(file['data']).hexdigest()[:16]}_{file['name']}"
        subject_input = st.text_input('과목명 (새 과목도 입력 가능)', value=file['subject'], key='s'+key+file['subject'])
        file['subject'] = safe_subject(subject_input) or UNKNOWN
        kinds = ['', '장', '절', '주차']
        kind = st.selectbox('단원 유형', kinds, index=kinds.index(file['kind']), key='k'+key)
        number = st.text_input('단원 번호 (예: 27 또는 5.1)', value=file['number'], key='n'+key)
        if kind and number:
            try:
                values = parse_range(number, kind)
                if len(values) != 1:
                    raise ValueError('하나의 번호만 입력하세요.')
                file['kind'], file['number'] = kind, values[0]
            except ValueError as error:
                st.warning(f"{file['name']}: {error}")
                file['kind'], file['number'] = '', ''
        else:
            file['kind'], file['number'] = '', ''

st.subheader('1. 자동 분류 결과')
summary = []
for file in rows:
    summary.append({'파일명': file['name'], '과목': file['subject'],
                    '단원': f"{file['number']}{file['kind']}" if file['kind'] else '미확인',
                    '최초 분석 근거': file['reason'], '비고': file['note']})
st.dataframe(summary, hide_index=True, use_container_width=True)
st.caption('ZIP을 다운로드한 후 압축을 풀면 과목별·단원별 실제 폴더가 생성됩니다. 원본 파일은 바뀌지 않습니다.')
st.download_button('과목별 폴더 ZIP 다운로드', make_zip(rows), '과목별_강의자료.zip', 'application/zip')

st.subheader('2. 시험 대비 학습팩')
subjects = []
for file in rows:
    if file['subject'] != UNKNOWN and file['subject'] not in subjects:
        subjects.append(file['subject'])
if not subjects:
    st.info('확인된 과목이 없습니다. 위에서 과목명을 확인해 주세요.')
    st.stop()
subject = st.selectbox('시험 과목', sorted(subjects))
kind = st.radio('범위 유형', ['장', '절', '주차'], horizontal=True)
text = st.text_input('시험범위', value='27~31' if kind == '장' else ('5.1~5.3,6.1' if kind == '절' else '1~5'), key='exam_'+kind)
try:
    expected = parse_range(text, kind)
except ValueError as error:
    st.warning(str(error))
    st.stop()

selected, missing = select_files(rows, subject, kind, expected)
found_count = len(expected) - len(missing)
st.metric('단원별 자료 확인율', f'{found_count/len(expected):.0%}')
st.progress(found_count / len(expected))
st.write(f'확인된 단원: {found_count}/{len(expected)} · 선택된 파일: {len(selected)}개')
if missing:
    st.warning('자료 미확인: ' + ', '.join(f'{n}{kind}' for n in missing))
st.caption('확인율은 입력 범위 중 적어도 한 개의 파일을 찾은 단원의 비율입니다. 실제 LMS 자료의 완전성을 보장하지 않습니다.')
for file in selected:
    st.write(f"- {file['number']}{kind} | {file['name']}")
if selected:
    st.download_button('시험 대비 학습팩 ZIP 다운로드', make_zip(selected), f'{subject}_시험대비.zip', 'application/zip')
    try:
        pdf = merge_pdf(selected)
        st.download_button('시험 대비 통합 PDF 다운로드', pdf, f'{subject}_시험대비.pdf', 'application/pdf', type='primary')
    except Exception:
        st.error('PDF 병합에 실패했습니다. ZIP 또는 원본 자료를 이용하세요.')
else:
    st.info('시험범위에 맞는 PDF가 아직 없습니다.')
st.caption('ZIP은 압축을 풀어 폴더 구조를 확인하고, PDF는 브라우저나 PDF 뷰어에서 열 수 있습니다. 굿노트는 선택 사항입니다. 공개 서버에 민감한 자료를 올리지 마세요.')
