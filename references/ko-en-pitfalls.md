# 한→영 직역투와 고친 예

2차 편집 때 이 목록으로 훑는다. 각 항목은 원문 → ✗ 직역 → ✓ 고친 영어 순서다. 예문은 교통 시뮬레이션·환경음향·AI 에이전트 분야에서 만들었다.

## 목차
1. 주어와 "본 연구에서는"
2. 관사·단복수
3. 시제
4. 주장 강도
5. 긴 문장 나누기
6. 명사 나열과 명사화
7. 자주 틀리는 단어 대응
8. 숫자·범위·부등호
9. 인용·참조
10. 표·캡션
11. 목록과 기여 문장
12. 과장과 AI 티
13. 용어 흔들림

---

## 1. 주어와 "본 연구에서는"

**1-1** 본 연구에서는 강화학습 기반 신호 제어를 적용하였다.
- ✗ In this study, reinforcement learning based signal control was applied.
- ✓ We applied reinforcement learning-based signal control.

**1-2** 이를 통해 사용자는 시뮬레이션 결과를 직접 확인할 수 있다.
- ✗ Through this, users can check the simulation results directly.
- ✓ This allows users to verify the simulation results themselves.

**1-3** 실험 결과, 제안 방법의 오차가 가장 작았다.
- ✗ As a result of the experiment, the error of the proposed method was the smallest.
- ✓ The proposed method yielded the smallest error.

**1-4** (주어 생략) 12개 시나리오를 10회씩 반복 수행하였다.
- ✗ 12 scenarios were repeated 10 times each.  ← 숫자로 문장을 시작함
- ✓ Each of the 12 scenarios was run ten times. / We ran each of the 12 scenarios ten times.

## 2. 관사·단복수

**2-1** 시뮬레이션 출력과 현장 측정값을 대조하였다.
- ✗ We compared simulation output and field measurement.
- ✓ We compared the simulation outputs with the field measurements.

**2-2** 에이전트는 도구를 호출하여 작업을 수행한다.
- ✗ The agent calls the tool and performs the task.  ← 특정한 도구 하나로 읽힘
- ✓ The agent performs tasks by calling tools.

**2-3** 관련 연구들은 다양한 정보를 제공한다.
- ✗ Related researches provide various informations.
- ✓ Previous studies provide a wide range of information.

**2-4** 교통량 데이터는 검지기에서 수집되었다.
- ✓ The traffic volume data were collected from loop detectors.  ← data는 원고 안에서 단수·복수 하나로 통일

## 3. 시제

**3-1** (결과) 평균 지체시간은 시나리오 B에서 34.2초로 나타난다.
- ✗ The average delay time appears as 34.2 seconds in scenario B.
- ✓ The mean delay was 34.2 s in Scenario B.

**3-2** (그림 지시) 그림 4는 시나리오별 평균 속도를 보여 준다.
- ✓ Fig. 4 shows the mean speed by scenario.  ← 그림·표 지시는 현재형

**3-3** (서론, 연구 흐름) 최근 LLM 에이전트를 교통 시뮬레이션에 적용하는 연구가 늘고 있다.
- ✗ Recently, studies applying LLM agents to traffic simulation are increasing.
- ✓ Recent studies have increasingly applied LLM agents to traffic simulation.

## 4. 주장 강도

**4-1** 이러한 결과는 가감속 거동을 반영하는 것이 예측 정확도 향상에 기여할 수 있음을 시사한다.
- ✗ These results imply that reflecting acceleration behavior can contribute to the prediction accuracy improvement.
- ✓ These results suggest that accounting for acceleration and deceleration can improve prediction accuracy.

**4-2** 향후 소음지도 작성에 활용될 수 있을 것으로 판단된다.
- ✗ It is judged that it can be utilized for noise mapping in the future.
- ✓ The method could be used for future noise mapping.

**4-3** 두 조건 간 차이는 통계적으로 유의하지 않았다(p = 0.21).
- ✓ The difference between the two conditions was not statistically significant (p = 0.21).
- ✗ The two conditions showed no meaningful difference.  ← "meaningful"은 통계 판단을 흐린다

**4-4** 제안 제어가 대기행렬 넘침을 완전히 해소함을 확인하였다.  (원문이 강하게 주장하는 경우)
- ✓ We confirmed that the proposed control fully eliminated queue spillback.  ← 원문의 강도를 그대로 옮긴다. 과장 같아도 낮추지 말고, 필요하면 노트에 적는다

## 5. 긴 문장 나누기

**5-1** 미시 교통 시뮬레이션을 활용한 소음 평가에는 도로망 구축, 차종별 배출 모형 선택, 수음점 배치, 전파 계산 및 결과 검증에 이르는 전문 지식이 요구되며, 이러한 복잡성은 지자체 실무자가 이를 직접 활용하는 데 제약이 된다.
- ✗ Noise evaluation using microscopic traffic simulation requires expert knowledge ranging from road network construction, emission model selection by vehicle type, receiver placement, propagation calculation and result verification, and this complexity becomes a restriction for local government practitioners to directly utilize it.
- ✓ Noise assessment based on microscopic traffic simulation requires expertise at every stage, from network building and the choice of emission models for each vehicle class to receiver placement, propagation calculation, and validation. This complexity keeps many local-government practitioners from applying the method themselves.

## 6. 명사 나열과 명사화

**6-1** 교통량 예측 모델 성능 평가 결과를 제시하였다.
- ✗ Traffic volume prediction model performance evaluation results are presented.
- ✓ We report how well the traffic volume prediction model performed.

**6-2** 분석을 수행하였다 / 비교를 실시하였다 / 검토를 진행하였다
- ✗ performed an analysis / carried out a comparison / progressed a review
- ✓ analyzed / compared / reviewed

## 7. 자주 틀리는 단어 대응

| 한국어 | ✗ 피할 것 | ✓ 쓸 것 |
|---|---|---|
| 진행하다(연구·실험) | progress | conduct, carry out, 또는 그냥 동사 |
| 활용하다 | utilize (남발) | use, apply |
| 도출하다 | draw out | derive, obtain, identify |
| 구축하다(DB·시스템·모델) | construct (모든 경우) | build (database), develop (system), set up (environment) |
| 제고하다 | raise | improve, enhance |
| 고찰 | consideration | discussion |
| 시사점 | suggestion | implications |
| 한계점 | limit point | limitations |
| 향후 연구 | future study (단수) | future work, future research |
| 선행연구 | preceding research | previous studies, prior work |
| 기존 방법 | existing method (늘) | conventional method, baseline, previous approach (문맥에 따라) |
| 검증(구현이 맞는지) | — | verification |
| 검증(현실·관측과 맞는지) | — | validation |
| 정산(교통 모형) | settlement | calibration |
| 실증 | demonstration (늘) | field test, real-world deployment, pilot study |
| 고도화 | sophistication | improvement, enhancement, extension |
| ~측면에서 | in the aspect of | in terms of, for |
| ~에 있어서 | in ~ing | 대개 지운다 ("분석에 있어서" → "in the analysis") |
| 등 | etc., and so on | 항목을 다 쓰거나 such as A and B |
| 의미 있는 | meaningful | notable, substantial (통계라면 significant) |
| 상충관계 | conflict relation | trade-off |
| 현시(신호) | display, indication | phase |
| 혼입률(대형차) | mixing rate | heavy-vehicle percentage, proportion of heavy vehicles |
| 혼입률(자율주행차) | mixing rate | market penetration rate |
| 차두시간 | car head time | headway |
| 서비스 수준 | service level | level of service (LOS) |
| 등가소음도 | equivalent noise degree | equivalent continuous sound level (L_Aeq) |
| 음향파워레벨 | sound power degree | sound power level |

## 8. 숫자·범위·부등호

**8-1** 시간당 교통량이 1,200대 이상인 구간
- ✗ sections with more than 1,200 vehicles per hour  ← 1,200이 빠짐
- ✓ sections carrying 1,200 veh/h or more

**8-2** 대형차 혼입률이 10% 미만인 경우
- ✗ when the heavy-vehicle percentage is 10% or less
- ✓ when heavy vehicles made up less than 10% of the traffic

**8-3** 개선안의 정지 비율은 기존안보다 2.5%p 낮았다.
- ✗ The stop ratio of the improved plan was 2.5% lower than the existing plan.
- ✓ The stop rate under the improved plan was 2.5 percentage points lower than under the existing plan.

**8-4** 일평균 교통량은 약 4만 2천 대였다.
- ✗ The average daily traffic was about 4.2 thousand vehicles.
- ✓ The average daily traffic was approximately 42,000 vehicles.

**8-5** 95% 신뢰구간은 1.2~3.4 dB(A)였다.
- ✓ The 95% confidence interval was 1.2–3.4 dB(A).

## 9. 인용·참조

**9-1** 검지기 자료(Park 등, 2019)를 활용한 연구
- ✗ research using detector data(Park 등, 2019)
- ✓ studies using detector data (Park et al., 2019)

**9-2** Kim·Lee(2024a)는 …을 결합하였다.
- ✓ Kim and Lee (2024a) combined …  ← APA 괄호 인용이면 (Kim & Lee, 2024a)

**9-3** 그림 3에서 보는 바와 같이
- ✗ As can be seen in Figure 3,
- ✓ As shown in Fig. 3,

**9-4** (식 뒤) 여기서 v는 순간속도(km/h)이다.
- ✓ …, where v is the instantaneous speed (km/h).

## 10. 표·캡션

**10-1** 표 3. 시나리오별 평균 지체시간 및 대기행렬 길이
- ✗ Table 3. Average Delay Time and Queue Length by Scenario  ← 저널이 제목형 대문자를 요구하지 않는 한 문장형으로
- ✓ Table 3. Mean delay and queue length by scenario

**10-2** 표 머리: 구분 / 교통량(대/시) / 평균 지체(초) / 비고
- ✓ Scenario / Traffic volume (veh/h) / Mean delay (s) / Notes

## 11. 목록과 기여 문장

**11-1** 본 연구의 기여는 다음과 같다. 첫째, …를 구현하였다. 둘째, …를 제안하였다. 셋째, …를 정의하였다.
- ✓ The main contributions of this study are as follows. First, we implemented … Second, we proposed … Third, we defined …  ← 같은 문형으로 시작한다

## 12. 과장과 AI 티

- 원문에 없는 강조를 넣지 않는다: "novel", "first", "significantly", "remarkably".
- 피할 말: delve into, crucial, pivotal, underscore, it is worth noting that, in the realm of, plays a vital role, seamless, leverage, a testament to.
- 대시(—)를 문장마다 쓰지 않는다. 한 문단에 하나 이하로 쓰고, 대부분 쉼표·괄호·콜론으로 바꾼다.

## 13. 용어 흔들림

같은 한국어 용어가 문단마다 다른 영어로 옮겨지는 것이 가장 흔한 일관성 문제다. `check_terms.py`가 잡지만, 처음부터 용어집대로 쓰는 것이 낫다.

**13-1** 이상치 필터 (여러 문단)
- ✗ outlier filter … abnormal value filter … anomaly filter
- ✓ outlier filter (모든 문단)

**13-2** 대기행렬 길이 (여러 문단)
- ✗ queue length … queue size … queue
- ✓ queue length (모든 문단)

**13-3** 검지기 / 감지기 (같은 개념의 한국어 표기 변형)
- ✗ detector … sensor … detection device
- ✓ detector (용어집 한 줄에 두 한국어 표기를 함께 적는다)

**13-4** 대소문자·하이픈
- ✗ the Outlier Filter (문장 중간) … the outlier filter / multiagent … multi-agent
- ✓ the outlier filter / multi-agent

**13-5** 약어
- ✗ large language model (LLM) … the large language model was … LLMs
- ✓ large language model (LLM) … the LLM was … LLMs

**13-6** 같은 대상을 여러 이름으로 부르기
- ✗ the proposed framework … our approach … the system … the scheme (모두 같은 대상)
- ✓ the proposed framework (처음부터 끝까지)
