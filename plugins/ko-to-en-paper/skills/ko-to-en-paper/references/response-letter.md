# 심사 의견 답변서 (Response to Reviewers)

모드 C에서 `원고.responses.md`를 쓰기 전에 읽는다. 답변서는 편집자가 수정 원고를 받아들일지 정하는 문서다. 편집자는 바쁘고, 심사위원은 자기 의견이 어떻게 반영됐는지만 찾는다. 그래서 항목마다 무엇을 했고 어디서 확인할 수 있는지가 바로 보여야 한다.

## 목차
1. 전체 구성
2. 항목별 답의 순서
3. 원칙
4. 경우별 쓰는 법과 표현 예
5. 한국어 메모를 영어 답으로 옮길 때
6. 넘기기 전 점검

## 1. 전체 구성

| 부분 | responses.md에서 | 내용 |
|---|---|---|
| 첫 편지 | `@@ intro` | 편집자 이름으로 시작, 원고 번호와 제목, 심사에 대한 짧은 감사, 주요 수정 3–5개 요약, 수정 표시 방법(색·변경 추적), 쪽·줄 번호가 수정 원고 기준이라는 안내 |
| 편집자 의견 | `@@ E.1` … | 편집자가 직접 단 의견. 형식 요구(분량, 그림 해상도, 데이터 공개 등)가 많다 |
| 심사위원별 답 | `@@ R1.G`, `@@ R1.1` … | 총평(G)에는 짧은 감사와 전체 방향만, 번호 항목에는 구체적인 답 |
| 맺음 | `@@ closing` | 다시 감사, 추가 질문에 답하겠다는 말, 교신저자 이름 |

의견 원문은 `response_letter.py`가 items 파일에서 가져와 넣으므로 responses 파일에 다시 쓰지 않는다.

## 2. 항목별 답의 순서

1. **한 문장으로 입장**: 동의하는지, 무엇을 했는지. 첫 문장만 읽어도 결과가 보이게 쓴다.
2. **무엇을 어떻게 바꿨는지**: 추가한 분석·문장·그림, 고친 수치. 결과가 바뀌었으면 바뀐 값을 쓴다.
3. **위치**: `Location: Section 4.3, p. 12, lines 245–262` 한 줄. 여러 곳이면 쉼표로 잇는다.
4. **바뀐 문장 인용**(필요할 때): `> `로 시작하는 줄에 수정 원고 문장을 그대로 옮긴다. 길면 핵심 문장 1–3개만 인용한다.

## 3. 원칙

- **모든 의견에 답한다.** 오타 지적, 총평, 칭찬에도 한 줄은 답한다. 빠진 항목은 `response_letter.py`가 오류로 잡는다.
- **하지 않은 일을 했다고 쓰지 않는다.** 저자가 확인하지 않은 수정·분석·인용은 `[저자 확인: …]`으로 남긴다.
- **감사는 짧고 드물게.** 항목마다 "Thank you for this insightful comment"를 붙이면 형식적으로 읽힌다. 심사위원 블록 첫머리(G 항목)나 실제로 원고를 크게 바꾼 제안에만 쓴다.
- **동사를 구체적으로.** "modified"만 반복하지 말고 added, clarified, rewrote, moved, removed, replaced, expanded, corrected를 상황에 맞게 쓴다.
- **시제**: 이미 한 수정은 과거·현재완료(We added / We have added), 사실과 결과는 현재(The model now accounts for …). 이미 끝낸 일에 "We will"을 쓰지 않는다.
- **원고와 같은 말.** 용어·약어·수치는 수정 원고와 똑같이 쓴다. 원고 용어집을 그대로 따른다.
- **심사위원을 가르치지 않는다.** 반론할 때도 "As is well known"처럼 상대를 낮추는 표현을 피한다.
- **편집자 기준으로 판단할 수 있게.** 두 심사위원 의견이 서로 다르면 각각에 답하고, 어떤 쪽을 택했는지와 이유를 양쪽 답에 같이 적는다.

## 4. 경우별 쓰는 법과 표현 예

예문은 형태를 보여 주려는 것이다. 그대로 이어 붙이지 말고 내용에 맞게 고친다.

**받아들여 고쳤을 때**
- We agree and have rewritten the second paragraph of Section 2.2 to define the warm-up period explicitly.
- As suggested, we now report the standard deviation across the 30 simulation runs (Table 4).

**설명이 부족했던 곳**
- The original text did not make clear that the delay was measured per vehicle. We have added this definition at its first use.
- 사과는 한 번이면 충분하다. "We apologize for the confusion"을 항목마다 쓰지 않는다.

**추가 분석·실험을 요청받아 했을 때**
- Following this suggestion, we repeated the experiment with two additional demand levels (0.8 and 1.2 times the base demand). The ranking of the alternatives did not change; the new results are in Table 7 and discussed in Section 5.2.
- 결과가 기대와 달랐어도 그대로 쓴다. 숨기면 다음 심사에서 더 큰 문제가 된다.

**일부만 받아들일 때**
- We agree that pedestrian delay matters for this intersection. Because the field data did not include pedestrian counts, we could not add it to the model; we now state this limitation in Section 6 and suggest it for future work.

**동의하지 않을 때**
- We understand the concern, but we have kept the 15-minute aggregation interval because it matches the interval at which the operating agency updates its signal timing plans [reference]. To avoid misunderstanding, we added this justification to Section 3.1.
- 근거(문헌, 데이터, 추가 분석)를 대고, 원고에서 할 수 있는 보완(설명 추가, 한계 서술)을 함께 제시한다.

**연구 범위를 벗어난 요청**
- This is a valuable extension. Calibrating the model for a full corridor would require data we do not have for this site, so it is beyond the scope of the present study. We now mention it as future work (p. 18, lines 402–406).

**오타·형식**
- Corrected.
- Done. All figures now use the same font size and the units are given in the axis titles.

**인용을 추가하라는 요청**
- We have added the suggested study [reference] to the literature review and compared its findings with ours in Section 5.3.
- 제안받은 문헌이 맞지 않으면 정중하게 이유를 쓴다. 심사위원 본인 논문을 무리하게 넣으라는 요청이면 편집자에게 알리는 선택지도 저자에게 알려 준다.

**영문 교정 요청**
- 실제로 교정을 받았거나 저자가 다시 다듬은 경우에만 쓴다: The manuscript has been revised throughout for language; the changes are marked in the revised version.

## 5. 한국어 메모를 영어 답으로 옮길 때

저자 메모는 보통 "3장에 민감도 분석 추가함", "반영 안 함 — 데이터 없음"처럼 짧다. 이것을 답으로 키울 때:

- 메모에 없는 내용(수치, 표 번호, 쪽수)은 `response_items.py changes` 결과나 수정 원고에서 찾는다. 찾지 못하면 `[저자 확인: 표 번호]`로 남긴다.
- "반영 안 함"은 그대로 옮기면 무례하게 읽힌다. 4장의 "동의하지 않을 때"나 "연구 범위를 벗어난 요청" 형태로 쓰고, 이유를 저자에게 확인한다.
- "말씀하신 대로", "지적하신 바와 같이"를 매번 "As the reviewer pointed out"으로 옮기지 않는다. 대부분 빼도 뜻이 통한다.
- "수정하였습니다"는 무엇을 어떻게 바꿨는지로 바꾼다(We added …, We replaced … with …).
- "검토하겠습니다"(미래)는 실제로 한 일이 없다는 뜻이다. 수정본을 내는 답변서에서는 했는지 안 했는지를 저자에게 확인한다.

## 6. 넘기기 전 점검

- `response_letter.py`의 E가 0이다. W는 하나씩 보고 고치거나 이유를 저자에게 알린다.
- 답에 쓴 쪽·줄 번호가 최종 수정 원고와 맞는다(원고를 더 고쳤다면 다시 맞춘다).
- 인용한 문장이 수정 원고 문장과 글자 그대로 같다.
- 답변서의 수치·용어가 원고와 같다.
- `[저자 확인]` 항목을 목록으로 모아 저자에게 넘긴다.
