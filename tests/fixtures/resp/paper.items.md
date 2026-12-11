<!-- ko-to-en-paper segments v1 | source=decision.txt | format=items | sha256=- -->
<!-- Write the response file as "@@ <id>" + English response for each item. Lines starting with "> " quote revised text; a line starting with "Location:" says where the change is. Optional ids: intro, closing. -->

@@ E.G reviewer=E
Please shorten the abstract to 250 words and make sure every abbreviation is defined at first use.

@@ R1.G reviewer=R1
The paper proposes an outlier filter for signal control. The idea is useful, but several points need clarification.

@@ R1.1 reviewer=R1
The threshold used by the outlier filter is not justified. How was it chosen?

@@ R1.2 reviewer=R1
Section 4 reports a 12.4% reduction in queue length. Please add confidence intervals.

@@ R1.3 reviewer=R1
The related work section misses recent studies on adaptive signal control.

@@ R2.1 reviewer=R2
The simulation network is small; discuss whether the results generalize.

@@ R2.2 reviewer=R2
Figure 3 is hard to read in grayscale.

