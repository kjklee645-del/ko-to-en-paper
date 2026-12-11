# ko-to-en-paper

한국어 학술 원고를 국제 학술지(SCI/SCIE) 투고용 영어로 옮기고 검증하는 Claude 스킬입니다.

A Claude skill that translates Korean academic manuscripts into journal-ready English, keeping Word, Hangul (HWPX), LaTeX and Markdown formatting intact, checking numbers, citations and terminology with scripts, reviewing the meaning with a back-translation check, and building point-by-point responses to reviewers.

## 하는 일

- **전체 번역**: Word(.docx)·한글(.hwpx)·LaTeX·Markdown 원고를 문단 단위로 번역해 원본과 같은 형식의 영문 원고를 만듭니다. 수식, 그림, 표, 각주, 필드, 메모와 굵게·기울임·위첨자 같은 서식은 그대로 둡니다.
- **역번역 대조**: 영문을 원문 없이 한국어로 되돌려 원문과 비교하고, 의미가 달라졌을 수 있는 문장을 대조표(Word)로 보여 줍니다.
- **심사 의견 답변서**: 결정 서한을 항목으로 나누고 Response to Reviewers를 Word·Markdown으로 만듭니다.
- **KCI 영문부**: 영문 제목, 초록, 키워드, 캡션을 만듭니다.
- **교정**: 이미 번역한 영문 초안을 다듬고 용어가 통일됐는지 점검합니다.

번역은 용어집 정하기 → 원문에 충실한 1차 번역 → 영문만 보고 다듬는 2차 편집 → 스크립트 검사 → 원고에 반영하는 순서로 진행합니다. 결과물은 영문 원고, 국영문 대역본, 용어집, 번역 노트, 검사 보고서입니다.

## 검사 스크립트

| 스크립트 | 보는 것 |
|---|---|
| `check_preservation.py` | 숫자(만·억 환산 포함), 이상·이하·초과·미만, %p, 인용(등 → et al.), 그림·표·식 참조, 수식·기호·URL이 원문과 맞는지 |
| `check_terms.py` | 용어집 준수, 피할 표현, 대소문자·하이픈 흔들림, 약어를 정의한 뒤 다시 풀어 쓴 곳 |
| `term_drift.py` | 용어집에 없는 한국어 용어가 두 가지 영어로 옮겨진 곳, 용어집에 넣을 후보 |
| `check_style.py` | 미국식·영국식 철자, 직역투와 과장된 표현, 약어 정의 순서, 초록 길이 |
| `backtrans.py` | 역번역과 원문을 비교해 숫자·부정·증감 방향·비교·범위·추정·인과 표현이 달라졌을 수 있는 문장 |
| `response_letter.py` | 답하지 않은 심사 의견, 한글이 남은 답, 위치 없이 "고쳤다"고만 한 답 |

스크립트는 사용자가 준 파일만 읽고 새 결과 파일을 쓰며, 네트워크에 접속하지 않습니다.

## 설치

### claude.ai

Anthropic 플러그인 디렉터리에 등록되면 claude.ai에서 바로 추가할 수 있습니다(심사 예정). 그 전에는 `plugins/ko-to-en-paper/skills/ko-to-en-paper` 폴더를 ZIP으로 압축해 스킬로 올립니다. `python tools/check_skill.py --zip dist/ko-to-en-paper.zip`을 실행하면 검사를 거친 ZIP이 만들어집니다.

### Claude Code

Claude Code 세션 안에서 한 번에 설치합니다(Claude Code 2.1.275 이상).

```
/plugin install ko-to-en-paper --marketplace kjklee645-del/ko-to-en-paper
```

터미널에서는 다음과 같이 설치합니다.

```
claude plugin marketplace add kjklee645-del/ko-to-en-paper
claude plugin install ko-to-en-paper@kjklee645-del
pip install lxml
```

새 버전은 `claude plugin update ko-to-en-paper@kjklee645-del`로 받습니다.

## 사용 예

- "첨부한 원고 영문화해 줘. 목표 저널은 Transportation Research Part C야."
- "이 한글 파일(paper.hwpx)을 영어로 옮겨 줘. 서식은 그대로."
- "번역한 영문 초록과 결론이 원문과 같은 뜻인지 역번역으로 확인해 줘."
- "심사평(decision.docx)과 수정 원고(revised.docx)로 Response to Reviewers 만들어 줘."
- "KCI 투고용 영문 제목, 초록, 키워드 만들어 줘."
- "번역해 둔 영문 원고에서 용어가 통일됐는지 봐 줘."

## 요구 사항

- Python 3.8 이상
- lxml (Word·한글 원고를 다룰 때). 역번역·답변서 스크립트는 표준 라이브러리만 씁니다.
- .hwp 원고는 한글에서 .hwpx로 저장한 뒤 씁니다. PDF는 수식과 표가 깨지므로 원본 파일을 쓰는 것이 좋습니다.

## 구성

```
.claude-plugin/marketplace.json        Claude Code 마켓플레이스 목록
plugins/ko-to-en-paper/                플러그인 (디렉터리에 제출하는 폴더)
  .claude-plugin/plugin.json           플러그인 정보
  skills/ko-to-en-paper/SKILL.md       작업 절차
  skills/ko-to-en-paper/references/    번역 규칙, 직역투 예시, 저널별 규칙, 답변서 쓰는 법, 한글 원고 메모
  skills/ko-to-en-paper/scripts/       스크립트 16개 (src/에서 빌드한 결과, 직접 고치지 않음)
src/                                   스크립트 소스 (공통 모듈과 각 스크립트)
tools/build.py                         src/를 스크립트로 빌드
tools/check_skill.py                   스킬 폴더 검사, 배포용 ZIP 만들기
tools/make_hwpx_fixture.py             테스트용 한글 파일 생성
evals/                                 테스트 케이스 (claude plugin eval 형식)
tests/                                 스크립트 테스트
```

## 개발

스크립트는 `src/`에서 고칩니다. 각 스크립트는 공통 모듈(`segfile.py`, `docxcore.py`, `hwpxcore.py` 등)을 가져다 쓰고, 빌드하면 필요한 코드만 담은 독립 파일이 됩니다. 스킬을 텍스트로만 받은 에이전트도 스크립트 하나를 임시 파일로 저장해 바로 실행할 수 있게 하려는 것입니다.

```
python tools/build.py               # src/ → plugins/ko-to-en-paper/skills/ko-to-en-paper/scripts/
python tests/run_all.py             # 왕복·한글·역번역·답변서 테스트
python tools/check_skill.py         # 스킬 폴더 검사 (--zip PATH로 ZIP 생성)
```

## 변경 내역

- **0.3.0** (2026-12-11): 한글(.hwpx) 직접 처리, 역번역 대조, 심사 의견 답변서 추가. 스크립트를 파일마다 독립 실행되도록 나눔(`segments.py` → `docx_extract.py`·`docx_apply.py`·`seg_text.py`·`seg_tools.py`), 용어 흔들림 검사를 `term_drift.py`로 분리. 용어 검사 결과가 실행할 때마다 달라지던 문제, "Table ⟦1⟧." 같은 캡션을 띄어쓰기 오류로 잡던 문제를 고침. Windows에서 `*.seg.md` 같은 파일 이름 패턴을 스크립트가 직접 펼침. 한글 처리는 직접 만든 시험 파일로 검증했으니, 실제 한글 문서에서 문제가 생기면 [이슈](https://github.com/kjklee645-del/ko-to-en-paper/issues)로 알려 주세요.
- **0.2.1** (2026-12-09): 플러그인 디렉터리용 패키지.
- **0.2** : 용어 일관성 검사(`check_terms.py`), 용어 일괄 바꾸기, 영문 초안 용어 점검.

## 주의

- 번역 결과는 저자가 검토해야 합니다. 특히 초록, 결과, 결론은 원문과 맞대어 확인하세요.
- 이미 국내 학술지에 실린 논문을 번역해 투고하면 이중 게재가 될 수 있습니다.
- 투고할 학술지의 생성형 AI 사용 정책을 확인하고, 필요하면 사용 사실을 밝히세요.

## 라이선스

Apache License 2.0. 자세한 내용은 [LICENSE](LICENSE)를 보세요.
