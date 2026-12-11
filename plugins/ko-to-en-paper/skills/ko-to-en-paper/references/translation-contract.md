# 번역 규칙 (translation contract)

번역을 시작하기 전에 읽는다. 원고를 나눠 여러 번 번역할 때도 이 규칙과 용어집, 스타일 결정을 그대로 유지한다.

## 목차
1. 원칙
2. 그대로 둘 것
3. 숫자·단위·부등호
4. 한국어 → 영어 문법 변환
5. 주장 강도와 완곡 표현
6. 용어
7. 고유명사·저자명·인용
8. 그림·표·식
9. 판단이 서지 않을 때
10. 세그먼트 파일 쓰는 법
11. 문체

---

## 1. 원칙

- **다 옮기고, 보태지 않는다.** 문장·수치·조건·한정어(일부, 주로, 대체로 등)를 빠뜨리지 않는다. 원문에 없는 설명·인용·주장도 넣지 않는다.
- **과학 내용은 고치지 않는다.** 계산이 틀려 보이거나 표와 본문의 숫자가 다르면 원문대로 옮기고, 번역 노트의 "원문 오류로 보이는 곳"에 적는다.
- **주장의 강도를 유지한다.** "시사한다"를 "proves"로 높이거나 "확인하였다"를 "may suggest"로 낮추지 않는다.
- **영어는 목표 저널의 논문처럼 쓴다.** 한국어 문장 구조를 따라가지 않는다. 문장 단위로 다시 쓰되 문단의 정보 순서와 문단 경계는 유지한다. 문단은 1:1로 대응해야 대역 검토와 반영이 가능하다.
- **이미 영어인 부분은 손대지 않는다.** 영문 초록·영문 캡션 같은 저자의 영어는 모드 D(교정)를 요청받은 경우가 아니면 그대로 둔다. 용어집의 근거로만 쓴다.

## 2. 그대로 둘 것

| 대상 | 규칙 |
|---|---|
| `⟦n⟧` (Word·한글의 수식·그림·표 자리·각주 번호·자동 번호·필드·탭·줄바꿈) | 모두 정확히 한 번씩 쓴다. 영어 어순에 맞게 위치는 옮겨도 된다 |
| `⟨b⟩ ⟨i⟩ ⟨u⟩ ⟨sup⟩ ⟨sub⟩ ⟨sN⟩` | 대응하는 영어 단어를 감싸게 옮긴다. 위첨자 단위(m/s⟨sup⟩2⟨/sup⟩)나 기울임 변수는 꼭 유지한다. 한글(.hwpx) 원고에는 `⟨sN⟩`만 있다(어떤 서식인지는 `fmt` 속성에 적혀 있다). 그 문단에 없는 태그를 새로 넣으면 서식 없이 반영된다 |
| 수식 `$…$`, `$$…$$`, `\begin{equation}…` | 글자 하나 바꾸지 않는다. 수식 안 `\text{한글}`만 영어로 옮긴다 |
| 인용 키 `[@key]`, `\cite{…}`, `[12]` | 그대로 둔다 |
| 라벨·참조 `\label{…}`, `\ref{…}` | 그대로 둔다 |
| URL·DOI·이메일·코드·파일명·변수명 | 그대로 둔다 |
| 작성 표시 `[TBD: …]`, `[RESULT PENDING]`, `[TBV]`, `\todo{…}` | 표시는 그대로 두고 안의 한글만 옮긴다. 예: `[TBD: 계수 출처 확인]` → `[TBD: verify the coefficient source]` |
| 시스템·모델·데이터셋 이름 (SUMO, VISSIM, NGSIM) | 원문 표기 그대로 둔다 |

## 3. 숫자·단위·부등호

### 3.1 큰 수
- 만 = 10⁴, 억 = 10⁸, 조 = 10¹². 예: 4만 2천 대 → 42,000 vehicles, 3억 원 → KRW 300 million, 1만 500명 → 10,500 participants.
- 천 단위 쉼표를 쓴다(1,250). 소수점은 원문 자릿수를 그대로 둔다(12.80을 12.8로 줄이지 않는다).

### 3.2 부등호 말 (가장 자주 틀리는 곳)

| 한국어 | 뜻 | 영어 |
|---|---|---|
| A 이상 | ≥ A (A 포함) | A or more, at least A, ≥A |
| A 초과 | > A | more than A, exceeding A, >A |
| A 이하 | ≤ A (A 포함) | A or less, at most A, up to A, ≤A |
| A 미만 | < A | less than A, below A, <A |
| A 이내 | ≤ A | within A |

"이상"을 "more than"으로 옮기면 경계값이 빠진다. 반드시 위 표대로 옮긴다.

### 3.3 퍼센트와 배
- `%p` → percentage points (예: 2.5%p 낮았다 → 2.5 percentage points lower). "%"로 바꾸지 않는다.
- 상대 변화와 절대 변화를 섞지 않는다. 40.0%에서 30.0%로 = "from 40.0% to 30.0%" (10.0 percentage points, a 25% relative reduction).
- 배: "2배" → twice, two times, twofold. "2배 증가"는 '두 배가 됨'과 '두 배만큼 늘어 세 배가 됨'으로 모호하다. 문맥으로 정하고, 정할 수 없으면 TN으로 남긴다.
- "대비" → compared with, relative to. "A 대비 B% 감소" → "B% lower than A".

### 3.4 범위·통계·단위
- 범위 `12.4~18.9` → `12.4–18.9`(en dash). 문장 안에서는 "from 12.4 to 18.9". 단위가 있으면 한 번만 쓴다(52–64%). 신뢰구간은 "95% CI [1.2, 3.4]"처럼 저널 관례를 따른다.
- 통계 기호는 원문대로 두고 띄어 쓴다: `p=0.003` → `p = 0.003`, `κ=0.71` → `κ = 0.71`. 기울임은 원문 서식을 따른다.
- 숫자와 단위 사이는 띄운다(70 km/h, 3 dB(A), 1.5 m). %와 °는 붙인다(45.2%, 30°). °C는 붙이거나 띄우는 저널 관례를 따른다.
- 한국어 단위를 영어 기호로 바꾼다: 대/시 → veh/h, 초 → s, 분 → min, 시간 → h, 회 → times(또는 repetitions), 개 → 대개 생략("15개 시나리오" → 15 scenarios).
- 문장을 숫자로 시작하지 않는다. "1,250개 궤적을 분석하였다" → "In total, 1,250 trajectories were analyzed." 또는 "We analyzed 1,250 trajectories."
- 날짜: 2023년 3월 → March 2023. 시간: 오후 3시 → 3:00 p.m. 또는 15:00(원고 안에서 통일).

## 4. 한국어 → 영어 문법 변환

### 4.1 주어 살리기
한국어는 주어를 자주 생략한다. 영어는 주어가 필요하다.
- 연구자의 행위: "we"(기본) 또는 "this study". 한 문장에 둘을 겹치지 않는다("In this study, we"는 같은 문단에서 반복하지 않는다).
- 시스템의 행위: 시스템 이름을 주어로 쓴다. "The controller updates the green split every cycle."
- "~할 수 있다"(가능성·능력)는 주어를 분명히 한다: "에이전트는 … 단정할 수 있다" → "the agent may assert …"(가능성) / "the agent can …"(능력).

### 4.2 관사와 단복수
- 처음 나오는 가산 단수는 a/an, 이미 나온 것·하나뿐인 것·특정된 것은 the.
- 일반적인 대상은 무관사 복수: "에이전트는 도구를 호출한다" → "Agents call tools."
- 한국어는 복수를 표시하지 않는다. 문맥으로 정한다: "시나리오별 결과" → "results for each scenario".
- 불가산 명사: research, information, equipment, software, feedback, evidence, knowledge, traffic. ("researches", "informations", "evidences"는 쓰지 않는다.) data는 목표 저널 관례(복수 취급이 무난)를 따르고 원고 안에서 통일한다.

### 4.3 시제
| 위치 | 시제 |
|---|---|
| 초록: 목적·방법·결과 | 과거 (We developed …, Delays decreased …) |
| 초록: 결론·의의 | 현재 (The method reduces …) |
| 서론: 일반 사실, 연구 공백 | 현재 (Microscopic models capture …) |
| 서론: 최근 연구 흐름 | 현재완료 (Recent studies have proposed …) |
| 관련 연구: 특정 선행 연구의 행위 | 과거 (Park et al. (2019) proposed …) |
| 방법: 이번 연구에서 한 일 | 과거 (We evaluated …) / 시스템 구조·정의는 현재 (The controller checks …) |
| 결과: 관찰한 것 | 과거 (The mean delay was 34.2 s …) |
| 결과: 그림·표를 가리킬 때 | 현재 (Table 3 shows …) |
| 고찰·결론: 해석 | 현재, 필요하면 조동사 (This suggests …, may …) |

### 4.4 문장 다시 짜기
- "~하고, ~하며, ~하여, ~함으로써"로 길게 이어진 문장은 논리 관계에 따라 2–3문장으로 나눈다. 평균 20–25단어를 목표로 한다.
- 명사를 셋 넘게 잇지 않는다. "교통량 예측 모델 성능 평가 결과" → "results of the performance evaluation of the traffic volume prediction model" 또는 문장으로 푼다.
- 명사화 대신 동사를 쓴다. "분석을 수행하였다" → "we analyzed"; "비교를 실시하였다" → "we compared".
- 나열은 병렬 구조로 맞춘다. 기여 목록·연구 질문은 같은 문형으로 시작한다.
- "첫째, 둘째" → "First, … Second, …" (Firstly는 쓰지 않는다).

## 5. 주장 강도와 완곡 표현

| 한국어 | 강도 | 영어 |
|---|---|---|
| 입증하였다, 증명하였다 | 강 | demonstrated, showed (proved는 수학적 증명에만) |
| 확인하였다 | 강 | confirmed, found, showed |
| 나타났다, 보였다 | 중 | was, were, showed, was observed |
| 시사한다 | 중 | suggests, indicates |
| ~로 판단된다, ~로 사료된다 | 중-약 | suggests, indicates, appears to; 결론부라면 "we consider that"도 가능. "It is judged that"은 쓰지 않는다 |
| ~일 수 있다, ~할 가능성이 있다 | 약 | may, might, could, is likely to |
| 유의하였다/유의하지 않았다 | 통계 | was (not) statistically significant (p = …) |
| 필요하다 | 권고 | is needed, should be, requires |

"significant"는 통계적 유의성에만 쓴다. 그 밖에는 substantial, notable, considerable 등으로 쓴다.

## 6. 용어

- **근거 순서**: (1) 원고 안의 저자 영문(초록·캡션·그림 글자) → (2) 원문의 괄호 병기 → (3) 문체 기준 논문·목표 저널 최근 논문 → (4) 분야 표준 용어. 어디에도 없으면 가장 일반적인 표현을 고르고 용어집에 "제안"으로 표시한다.
- **용어집은 구속력이 있다.** 한 번 정한 영어는 원고 끝까지 같은 말로 쓴다. 같은 개념을 문장마다 다른 말로 바꾸지 않는다. 영어 글쓰기의 "elegant variation"은 학술 원고에서 다른 개념처럼 읽힌다. 예: the proposed method / our approach / the framework / the scheme을 한 대상에 섞어 쓰지 않는다.
- **용어집은 번역하면서 자란다.** 반복될 용어의 영어를 새로 정하면 그 자리에서 용어집에 추가한 뒤 계속한다. 파트를 나눴다면 각 파트를 시작할 때 용어집을 다시 읽는다.
- **줄여 부르기.** 문단 안에서 정식 용어를 한 번 쓴 뒤 "the filter"처럼 줄여 부르는 것은 괜찮다. 이렇게 허용할 줄임말은 용어집 English 칸에 `;`로 적어 둔다.
- **본문 밖도 같다.** 표 셀, 캡션, 그림 라벨, 초록, 하이라이트에도 용어집의 영어를 쓴다.
- **조어를 만들지 않는다.** 한국어 용어를 글자 그대로 옮긴 새 표현보다, 그 분야 논문에서 같은 개념을 부르는 말을 쓴다.
- **대소문자**: 일반 명사로 쓰는 구성 요소 이름은 소문자로 쓴다(signal controller, emission module). 저자가 고유 이름으로 다루는 모듈(그림·초록에서 대문자로 쓴 경우)만 대문자로 쓴다. 원고 안에서 통일한다.
- **약어**:
  - 처음 나올 때 "full term (ABBR)"로 정의하고, 이후에는 약어만 쓴다.
  - 초록과 본문은 따로 센다. 초록에서 정의했어도 본문에서 다시 정의한다.
  - 저널이 초록에서 약어를 금지하면(예: IEEE T-ITS) 초록에서는 풀어 쓴다.
  - 한두 번만 쓰는 약어는 풀어 쓴다.
  - 원문이 "대규모 언어모델(LLM)"이면 영어는 "large language model (LLM)"이다. 괄호를 하나 더 만들지 않는다.
- 한자 병기는 뜻을 확인하는 데만 쓰고 영문에서는 지운다.

## 7. 고유명사·저자명·인용

- **기관·부처·법령·표준**: 공식 영문명을 쓴다. 확인하지 못했으면 노트의 "저자 확인 필요"에 적는다. 예: 국토교통부 Ministry of Land, Infrastructure and Transport (MOLIT), 한국건설기술연구원 Korea Institute of Civil Engineering and Building Technology (KICT), 국토교통과학기술진흥원 Korea Agency for Infrastructure Technology Advancement (KAIA), 한국연구재단 National Research Foundation of Korea (NRF), 「소음·진동관리법」 Noise and Vibration Control Act. 「 」와 『 』는 지운다.
- **지명**: 공식 영문 표기, 없으면 국어의 로마자 표기법을 따른다.
- **저자명**: 저자가 실제로 쓰는 영문 표기(이전 논문·ORCID)를 쓴다. 모르면 추측하지 말고 노트에 적는다.
- **저자-연도 인용 변환**:
  - "Behrisch 등, 2011" → "Behrisch et al., 2011"
  - "Kim·Lee, 2024a" → "Kim and Lee, 2024a". APA 괄호 인용은 "Kim & Lee, 2024a"로 쓰므로 저널 프로필을 따른다.
  - "Kim, 2020" → 그대로
  - 문장 속 "김 외(2021)는" → "Kim et al. (2021)"로 옮기되, 로마자 표기는 참고문헌 목록을 따른다.
  - 괄호 앞 띄어쓰기를 지킨다: "SUMO(Behrisch 등, 2011)" → "SUMO (Behrisch et al., 2011)".
- **한국어 문헌**은 참고문헌에서 로마자 저자명 + 영어로 옮긴 제목 + "(in Korean)"으로 쓴다(저널 규칙 확인). 본문 인용도 같은 로마자를 쓴다.
- **사사**: "본 연구는 …의 지원을 받아 수행되었음(과제번호 …)" → "This research was supported by … (Grant No. …)." 과제번호는 그대로 둔다.

## 8. 그림·표·식

- 본문 참조: 그림 3 → Fig. 3, 표 2 → Table 2, 식 (1) → Eq. (1), 부록 A → Appendix A, 3장/3.2절 → Section 3 / Section 3.2. 문장 첫머리에서는 Figure 3, Equation (1)로 풀어 쓴다(IEEE·Elsevier 공통 관례). 저널 프로필이 다르면 따른다.
- "그림 3에서 보는 바와 같이" → "As shown in Fig. 3,". "표 3은 …을 비교한 것이다" → "Table 3 compares …".
- 캡션은 문장형 대소문자(첫 글자만 대문자)로 쓰고, 원고 안에서 형식을 통일한다. 캡션 앞 번호 형식("Table 1.", "Fig. 1.")은 원고의 기존 형식을 따른다.
- 표 머리·셀을 번역하고 숫자는 그대로 둔다. 단위는 머리에 괄호로 쓴다("Travel time (s)"). "비고" → Note(s), "구분" → Category(또는 머리를 비워 둠), "계" → Total.
- 식 다음의 "여기서 x는 …이다" → 식 뒤 문장을 이어 "where x is …"로 쓴다(소문자 where, 앞 식 끝에는 쉼표).
- 그림 이미지 안의 한글 글자는 번역할 수 없다. 해당 그림 번호를 노트의 "저자 확인 필요"에 적는다.

## 9. 판단이 서지 않을 때

- 결과 해석이 달라지는 모호함은 TN으로 남긴다. 주어가 누구인지, 단수인지 복수인지, 경계값이 포함되는지, "2배 증가" 같은 표현, 범위가 어디까지인지가 여기에 해당한다. 본문에는 가장 그럴듯한 해석으로 쓴다.
- 사소한 모호함은 가장 자연스러운 해석으로 정하고 넘어간다.
- 원문이 틀린 것 같아도 고치지 않는다. 노트에 적는다.

## 10. 세그먼트 파일 쓰는 법

- 헤더는 `@@ <id>` 한 줄이고, 그 아래에 영문을 쓴다. Word 세그먼트는 줄바꿈 없이 한 문단이다.
- 지울 세그먼트는 `@@ <id> DELETE`로 쓴다. 영문판이 이미 있는 국문 중복본이 대상이다.
- 쓰지 않은 id는 원문 그대로 남는다. 영어·숫자만 있는 `keep` 세그먼트는 고칠 때만 쓴다.
- 줄이 `@@ `로 시작해야 하는 본문은 앞에 `\`를 붙인다(거의 없다).

## 11. 문체

- 미국식 철자(기본): -ize, -or, -er, behavior, modeling, labeled, analyze, center, gray.
- 간결하게 쓴다. "in order to" → "to", "a large number of" → "many", "it is possible to" → "can".
- 동사 중심으로 쓴다. utilize, perform, conduct는 꼭 필요할 때만 쓴다.
- AI가 쓴 티가 나는 말을 피한다: delve, crucial, pivotal, underscore, it is worth noting, in the realm of, plays a vital role, seamless, leverage. 대시(—)를 문장마다 쓰지 않는다. 쉼표·괄호·콜론으로 바꾼다.
- novel, first, significantly는 근거가 있을 때만 쓴다.
- 미국식 구두점: e.g.,와 i.e. 뒤에 쉼표, 따옴표 안에 마침표와 쉼표, 연속 쉼표(A, B, and C)는 저널 관례를 따르되 통일한다.
