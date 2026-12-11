# Korean to English Paper Translator (ko-to-en-paper)

한국어 학술 원고를 국제 학술지(SCI/SCIE) 투고용 영어로 옮기고 검증하는 스킬입니다. Word(.docx)·한글(.hwpx)·LaTeX·Markdown 원고의 서식, 수식, 표, 각주, 메모를 그대로 둔 채 문단 단위로 번역하고, 숫자·부등호·인용·용어 일관성을 스크립트로 검사합니다. 역번역 대조와 심사 의견 답변서 작성도 돕습니다.

Translates Korean academic manuscripts into journal-ready English. It keeps the formatting of Word, Hangul (HWPX), LaTeX and Markdown files, checks with scripts that numbers, inequality expressions, citations and terminology carry over correctly, reviews the meaning with a back-translation check, and builds point-by-point responses to reviewers.

## 할 수 있는 일

- **전체 번역**: 원고를 원본과 같은 형식의 영문 원고로 만들고, 국영문 대역본·용어집·번역 노트·검사 보고서를 함께 냅니다. 한글(.hwpx) 원고도 DOCX로 바꾸지 않고 그대로 처리합니다.
- **역번역 대조**: 영문을 원문 없이 한국어로 되돌려 원문과 비교하고, 숫자·부정·증감 방향·범위·추정 표현이 달라졌을 수 있는 문장을 순서대로 보여 줍니다.
- **심사 의견 답변서**: 결정 서한을 항목(R1.1, R1.2 …)으로 나누고, 수정 원고의 변경 내용을 정리하고, 빠진 답이 없는지 검사한 뒤 Response to Reviewers를 Word로 만듭니다.
- **KCI 영문부**: 영문 제목, 초록, 키워드, 캡션을 만듭니다.
- **교정과 용어 통일 점검**: 이미 번역한 영문 초안을 다듬고, 같은 한국어 용어가 끝까지 같은 영어로 옮겨졌는지 확인합니다.

## 사용 예

- "첨부한 원고 영문화해 줘. 목표 저널은 Transportation Research Part C야."
- "이 한글 파일(paper.hwpx)을 영어로 옮겨 줘. 서식은 그대로."
- "번역한 영문 초록과 결론이 원문과 같은 뜻인지 역번역으로 확인해 줘."
- "심사평(decision.docx)과 수정 원고(revised.docx)로 Response to Reviewers 만들어 줘."
- "KCI 투고용 영문 제목, 초록, 키워드 만들어 줘."

## 실행하는 것과 데이터 (What it runs)

- 이 플러그인에는 스킬 하나만 들어 있습니다. 훅, MCP 서버, 실행 파일은 없습니다.
- Claude가 사용자가 준 파일에 `skills/ko-to-en-paper/scripts/`의 Python 스크립트를 실행합니다. 스크립트는 파일마다 혼자 돌아갑니다.
  - `docx_extract.py`·`docx_apply.py`, `hwpx_extract.py`·`hwpx_apply.py`, `seg_text.py`: 원고를 문단 단위로 추출하고, 번역문을 원고에 반영합니다.
  - `check_preservation.py`, `check_terms.py`, `term_drift.py`, `check_style.py`: 숫자·인용 보존, 용어 일관성, 문체를 검사합니다.
  - `seed_glossary.py`, `bilingual.py`, `seg_tools.py`: 용어집 초안, 국영문 대역본, 파트 나누기·집계·용어 일괄 바꾸기.
  - `backtrans.py`: 역번역 워크시트와 대조표를 만듭니다.
  - `response_items.py`, `response_letter.py`: 심사 의견을 항목으로 나누고 답변서를 만듭니다.
  - `doctor.py`: 실행 환경(Python, lxml)을 점검합니다.
- 스크립트는 네트워크에 접속하지 않고, 원고 내용을 외부로 보내지 않습니다. 결과는 작업 폴더에 새 파일로 저장하고 원고 원본은 고치지 않습니다.
- The plugin contains one skill and no hooks, MCP servers or executables. Its Python scripts only read the files you provide and write new output files; they make no network requests and send no data anywhere.

## 설치 (Claude Code)

```
/plugin install ko-to-en-paper --marketplace kjklee645-del/ko-to-en-paper
```

claude.ai에서는 플러그인 디렉터리에서 추가합니다.

## 요구 사항

- Python 3.8 이상
- lxml (Word·한글 원고를 다룰 때)
- .hwp 원고는 한글에서 .hwpx로 저장한 뒤 씁니다.

## 주의

- 번역 결과는 저자가 검토해야 합니다. 특히 초록, 결과, 결론은 원문과 맞대어 확인하세요.
- 이미 국내 학술지에 실린 논문을 번역해 투고하면 이중 게재가 될 수 있습니다.
- 투고할 학술지의 생성형 AI 사용 정책을 확인하세요.

소스와 테스트: https://github.com/kjklee645-del/ko-to-en-paper (Apache License 2.0)
