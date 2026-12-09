# ko-to-en-paper

한국어 학술 원고를 국제 학술지(SCI/SCIE) 투고용 영어로 옮기는 Claude 스킬입니다.

A Claude skill that translates Korean academic manuscripts into journal-ready English, keeping Word, LaTeX and Markdown formatting intact and checking numbers, citations and terminology with scripts.

## 하는 일

- **전체 번역**: Word(.docx)·LaTeX·Markdown 원고를 문단 단위로 번역해 원본과 같은 형식의 영문 원고를 만듭니다. 수식, 그림, 표, 각주, 필드, 메모와 굵게·기울임·위첨자 같은 서식은 그대로 둡니다.
- **KCI 영문부**: 영문 제목, 초록, 키워드, 캡션을 만듭니다.
- **교정**: 이미 번역한 영문 초안을 다듬고 용어가 통일됐는지 점검합니다.

번역은 용어집 정하기 → 원문에 충실한 1차 번역 → 영문만 보고 다듬는 2차 편집 → 스크립트 검사 → 원고에 반영하는 순서로 진행합니다. 결과물은 영문 원고, 국영문 대역본, 용어집, 번역 노트, 검사 보고서입니다.

## 검사 스크립트

| 스크립트 | 보는 것 |
|---|---|
| `check_preservation.py` | 숫자(만·억 환산 포함), 이상·이하·초과·미만, %p, 인용(등 → et al.), 그림·표·식 참조, 수식·기호·URL이 원문과 맞는지 |
| `check_terms.py` | 같은 한국어 용어가 끝까지 같은 영어로 옮겨졌는지, 용어집 준수, 피할 표현, 대소문자·하이픈 흔들림, 약어를 정의한 뒤 다시 풀어 쓴 곳 |
| `check_style.py` | 미국식·영국식 철자, 직역투와 과장된 표현, 약어 정의 순서, 초록 길이 |

스크립트는 사용자가 준 원고 파일만 읽고 새 결과 파일을 쓰며, 네트워크에 접속하지 않습니다.

## 설치

### claude.ai

Anthropic 플러그인 디렉터리에 등록되면 claude.ai에서 바로 추가할 수 있습니다(심사 예정). 그 전에는 `plugins/ko-to-en-paper/skills/ko-to-en-paper` 폴더를 ZIP으로 압축해 스킬로 올립니다.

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
- "KCI 투고용 영문 제목, 초록, 키워드 만들어 줘."
- "번역해 둔 영문 원고에서 용어가 통일됐는지 봐 줘."

## 요구 사항

- Python 3.8 이상
- lxml (Word 원고를 다룰 때)
- HWP·HWPX 원고는 한글에서 DOCX로 저장한 뒤 씁니다. PDF는 수식과 표가 깨지므로 원본 파일을 쓰는 것이 좋습니다.

## 구성

```
.claude-plugin/marketplace.json        Claude Code 마켓플레이스 목록
plugins/ko-to-en-paper/                플러그인 (디렉터리에 제출하는 폴더)
  .claude-plugin/plugin.json           플러그인 정보
  skills/ko-to-en-paper/SKILL.md       작업 절차
  skills/ko-to-en-paper/references/    번역 규칙, 직역투 예시, 저널별 규칙
  skills/ko-to-en-paper/scripts/       세그먼트 추출·반영, 검사, 대역본 생성
evals/                                 테스트 케이스 (claude plugin eval 형식)
tests/roundtrip_test.py                추출 → 반영이 원고를 손상하지 않는지 확인
```

원고 왕복 테스트: `python tests/roundtrip_test.py plugins/ko-to-en-paper/skills/ko-to-en-paper/scripts <원고 파일> <작업 폴더>`

## 주의

- 번역 결과는 저자가 검토해야 합니다. 특히 초록, 결과, 결론은 원문과 맞대어 확인하세요.
- 이미 국내 학술지에 실린 논문을 번역해 투고하면 이중 게재가 될 수 있습니다.
- 투고할 학술지의 생성형 AI 사용 정책을 확인하고, 필요하면 사용 사실을 밝히세요.

## 라이선스

Apache License 2.0. 자세한 내용은 [LICENSE](LICENSE)를 보세요.
