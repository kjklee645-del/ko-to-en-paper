<!-- ko-to-en-paper segments v1 | source=consistency_ko.md | format=md | sha256=f4634ae3786e6e3d910011403d6f1d5d3cdd17bfb3ed90e7f894a10efbfc96f0 -->
<!-- Translate the text under each '@@' line. Keep ⟦n⟧ and ⟨tags⟩. '@@ <id> DELETE' removes a paragraph. Ids you leave out stay unchanged. -->

@@ p:0001 translate ko kind=heading
# 3. 연구 방법

@@ p:0002 translate ko kind=heading
## 3.1 시스템 구성

@@ p:0003 translate ko
본 연구의 제어기는 대규모 언어모델(LLM)을 이용해 운영자의 요청을 해석하고, 신호교차로 시뮬레이션을 실행한 뒤 대기행렬 길이와 지체시간을 보고한다. 검지기 자료가 없으면 제어기는 녹색시간 연장을 적용하지 않는다.

@@ p:0004 translate ko
신호 계획을 바꾸기 전에 이상치 필터가 검지기 자료를 과거 관측값과 대조한다. 이상치필터는 값이 허용 범위를 벗어나면 해당 주기를 제외하고, 자료가 부족하면 녹색시간 연장을 보류한다.

@@ p:0005 translate ko kind=heading
## 3.2 실험 설계

@@ p:0006 translate ko
실험에서는 다중 에이전트 구성과 단일 에이전트 구성을 비교하였다. 각 구성에서 대기행렬 길이는 검지기 위치마다 1초 간격으로 기록하였고, 대규모 언어모델은 같은 버전을 사용하였다.

@@ p:0007 translate ko kind=heading
## 4. 결과

@@ p:0008 translate ko
다중 에이전트 구성에서 평균 대기행렬 길이는 단일 에이전트 구성보다 12.4% 짧았다. 이상치 필터는 전체 주기의 8.1%를 제외하였고, 녹색시간 연장 적용률은 3.2%였다. 검지기 고장이 있었던 두 시나리오에서는 모든 주기에서 녹색시간 연장이 보류되었다.

@@ p:0009 translate ko
이러한 결과는 이상치 필터와 녹색시간 연장 규칙을 함께 적용하면 대기행렬 길이 추정 오류를 줄일 수 있음을 보여 준다.

