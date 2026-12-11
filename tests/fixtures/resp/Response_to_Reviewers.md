# Response to Reviewers

*Manuscript TRC-D-26-00123: An outlier filter for adaptive signal control*

Dear Editor,

We thank you and the reviewers for the careful reading of our manuscript. We have revised the paper accordingly; our point-by-point responses follow, and all changes are tracked in the revised manuscript.

## Editor

**General comments**

> *Please shorten the abstract to 250 words and make sure every abbreviation is defined at first use.*

**Response:** We shortened the abstract from 312 to 238 words and checked that every abbreviation is defined at first use in the abstract and again in the main text.

**Location:** *Abstract; Sections 1–5*

## Reviewer 1

**General comments**

> *The paper proposes an outlier filter for signal control. The idea is useful, but several points need clarification.*

**Response:** We thank the reviewer for the positive assessment.

**Comment 1**

> *The threshold used by the outlier filter is not justified. How was it chosen?*

**Response:** We agree that the threshold needed justification. It is now set to three standard deviations of the past 30 days, and the value was selected by five-fold cross-validation on the calibration data.

> The outlier filter excludes a cycle when a value falls outside three standard deviations of the past 30 days, a threshold chosen by cross-validation.

**Location:** *Section 3, second paragraph*

**Comment 2**

> *Section 4 reports a 12.4% reduction in queue length. Please add confidence intervals.*

**Response:** We added 95% confidence intervals to all queue length results and revised the discussion of the reduction accordingly.

**Comment 3**

> *The related work section misses recent studies on adaptive signal control.*

**Response:** (no response yet)

## Reviewer 2

**Comment 1**

> *The simulation network is small; discuss whether the results generalize.*

**Response:** 네트워크 규모에 대한 지적에 감사드립니다. We now discuss generalization to larger networks.

**Comment 2**

> *Figure 3 is hard to read in grayscale.*

**Response:** Figure 3 has been redrawn with distinct line styles and markers so that it can be read in grayscale, and the legend now names each line style.

**Location:** *Figure 3*

