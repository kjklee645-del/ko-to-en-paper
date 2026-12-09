# 저널 프로필

번역을 시작할 때 프로필을 하나 고르고, 검사 옵션(`check_style.py`의 `--abstract-max`, `--keywords-max`, `--highlight-max`, `--spelling`)을 맞춘다. 저널 규정은 바뀐다. **[확인됨]** 표시는 아래 날짜에 출처에서 확인한 내용이고, **[확인 필요]**는 투고 직전에 공식 Guide for Authors에서 확인해야 하는 내용이다. 새로 확인한 내용은 날짜와 함께 이 파일에 덧붙인다.

## 목차
1. 공통 기본값
2. Elsevier 공통
3. Expert Systems with Applications (ESWA)
4. Advanced Engineering Informatics (AEI)
5. Applied Acoustics
6. IEEE Transactions on Intelligent Transportation Systems (T-ITS)
7. 국내 학술지(KCI) 영문부
8. 저널이 정해지지 않았을 때

---

## 1. 공통 기본값 (사용자 설정)

- 철자: 미국식
- 인칭: we 능동
- 숫자·단위: SI 단위, 숫자와 단위 사이 띄움, %는 붙임
- 그림·표·식 참조: Fig. 1 / Table 1 / Eq. (1). 문장 첫머리에서는 Figure 1 / Equation (1)

## 2. Elsevier 공통

- 철자: 미국식·영국식 모두 받지만 원고 안에서 섞으면 안 된다. 사용자 기본값은 미국식이다. [확인 필요: 저널별 문구]
- 하이라이트: 핵심 결과를 3–5개 항목으로 쓰고, 항목당 공백 포함 85자 이내로 쓰는 것이 Elsevier 관례다. 저널마다 필수인지 선택인지가 다르다. [확인 필요]
- 생성형 AI 사용 선언: 원고 작성에 AI를 썼다면 별도 절로 밝힌다. 이 스킬로 번역했다면 해당한다. [확인 필요: 저널별 문구와 위치]
- 끝부분 순서: CRediT authorship contribution statement → Declaration of competing interest → (Generative AI 선언) → Acknowledgements → Data availability → References. [확인 필요]
- 검사 옵션 예: `--spelling us --highlight-max 85`

## 3. Expert Systems with Applications (ESWA)

- 인용: APA 저자-연도 방식이다. 본문 인용은 (Smith, 2020) 형식이고 [Smith, 2020]처럼 쓰지 않는다. 같은 저자·같은 해 문헌은 2020a, 2020b로 구분한다. [확인됨 2026-12-04, Overleaf의 ESWA 공식 LaTeX 템플릿]
- 두 저자 괄호 인용: APA 규칙은 (Kim & Lee, 2024)다. 참고문헌 관리기로 만들면 자동으로 맞춰지고, 손으로 쓰면 원고 안에서 하나로 통일한다. [확인 필요: 최근 게재 논문의 실제 표기]
- 초록: 목적·주요 결과·결론을 간결하게 쓴다. 참고문헌 인용은 피하고, 꼭 필요하면 저자와 연도를 쓴다. 흔하지 않은 약어는 피하고, 꼭 써야 하면 초록 안에서 처음 나올 때 정의한다. [확인됨 2026-12-04, 같은 템플릿]
- 초록 길이: 약 250단어. [확인 필요: 2차 출처에서 본 수치]
- 검사 옵션 예: `--abstract-max 250 --spelling us`

## 4. Advanced Engineering Informatics (AEI)

- 하이라이트: 항목당 85자 이내. [이전 프로젝트 작업(2026-11)에서 확인, 투고 전 재확인]
- 최근 게재 논문의 구성: Introduction → Related work(마지막에 Positioning) → Methodology → Experiments/Results → Discussion(마지막에 Limitations) → Conclusions. 키워드는 5–6개. [2027년 게재 논문 2편 기준, 관례일 뿐 규정은 아님]
- 나머지(초록 길이, 인용 방식)는 [확인 필요]

## 5. Applied Acoustics

- Elsevier 공통 규칙을 따른다. 인용 방식, 초록 길이, 하이라이트 필수 여부는 [확인 필요]
- 음향 표기: dB(A)와 dBA 중 하나로 통일한다. L_Aeq,T, L_max처럼 첨자를 쓰는 지표는 원고 안에서 표기를 통일한다(아래첨자 서식 유지).

## 6. IEEE Transactions on Intelligent Transportation Systems (T-ITS)

- 초록: 150–250단어, 한 문단. 수식을 따로 띄우거나 표를 넣지 않는다. 약어·각주·참고문헌을 쓰지 않는다. [확인됨 2026-12-04, IEEE ITS Society T-ITS 저자 안내]
- 키워드(Index Terms): 최대 6개다. 자유 키워드는 최대 2개까지 넣을 수 있다. 방법론 목록과 응용 목록에서 각각 1–2개를 고른다. [확인됨 2026-12-04, 같은 출처]
- 분량: 일반 논문은 IEEE 2단 양식으로 10쪽이다. 최대 6쪽까지 넘을 수 있지만 쪽당 초과 비용이 든다. [확인됨 2026-12-04, 같은 출처]
- 인용: 번호 방식 [1]. 그림은 Fig. 1이다. 철자는 IEEE 관례대로 미국식으로 쓴다. [확인 필요: IEEE Editorial Style Manual]
- 검사 옵션 예: `--abstract-max 250 --keywords-max 6 --spelling us`. 초록에 약어가 남았는지는 `check_style.py`의 약어 항목에서 초록 부분을 본다.

## 7. 국내 학술지(KCI) 영문부 (모드 B)

학회마다 규정이 다르다. 학회 투고 규정이나 최근 호 논문을 받아서 맞춘다. 받지 못했으면 아래 기본값으로 쓰고, 그렇게 했다고 알린다.

- 영문 제목: 국문 제목의 뜻을 그대로 옮기되 영어 제목 관례(명사구, 불필요한 "A Study on" 빼기)를 따른다. 대소문자는 학회 관례를 따른다(기본: 제목형).
- 영문 초록: 150–250단어, 한 문단. 목적 → 방법 → 결과(핵심 수치) → 결론 순서로 쓴다. 국문 초록에 없는 내용은 넣지 않는다.
- 키워드: 국문 키워드와 같은 수로, 각 키워드를 대응해서 옮긴다.
- 저자명·소속: 저자가 쓰는 영문 이름(ORCID·이전 논문)과 소속 기관의 공식 영문명을 쓴다. 모르면 비워 두고 요청한다.
- 그림·표 캡션: 학회가 영문 캡션을 요구하면 본문 표기와 같은 용어로 옮긴다.
- 참고문헌: 한국어 문헌을 영문으로 병기하라는 학회가 많다. 로마자 저자명, 영어 제목, (in Korean)으로 쓴다.

## 8. 저널이 정해지지 않았을 때

Elsevier 공통 프로필로 진행하고, 번역 노트에 "목표 저널 미정: Elsevier 공통 규칙 적용"이라고 적는다. 저널이 정해지면 초록 길이, 인용 방식, 하이라이트만 다시 맞추면 된다.
