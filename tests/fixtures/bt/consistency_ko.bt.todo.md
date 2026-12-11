<!-- ko-to-en-paper back-translation worksheet | source=consistency_ko.md -->
<!-- Translate each segment into Korean from the English alone, without the Korean original. Save the result as "@@ <id>" + Korean in a .bt.seg.md file. -->

@@ p:0003
The controller in this study uses a large language model (LLM) to interpret operator requests, runs a signalized intersection simulation, and then reports the queue length and delay. When detector data are unavailable, the controller does not apply green extension.

@@ p:0004
Before the signal plan is changed, the outlier filter compares the detector data with past observations. The outlier filter excludes a cycle when a value falls outside the allowed range and withholds green extension when data are insufficient.

@@ p:0006
The experiment compared a multi-agent configuration with a single-agent configuration. In each configuration, the queue length was recorded at 1 s intervals at each detector location, and the same version of the LLM was used.

@@ p:0008
In the multi-agent configuration, the mean queue length was 12.4% shorter than in the single-agent configuration. The outlier filter excluded 8.1% of all cycles, and the green extension rate was 3.2%. In the two scenarios with detector failures, green extension was withheld in every cycle.

@@ p:0009
These results show that applying the outlier filter together with the green extension rule can reduce errors in queue length estimation.

