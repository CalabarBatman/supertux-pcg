# GA fitness convergence (obstacle generator)

150 GA runs (3 themes x 5 difficulties x seeds 0 to 90), population 80, 60 generations.

Fitness is the negative weighted error between measured and requested features, plus a variety bonus, minus pacing and block penalties. Higher is better; the variety bonus can push it above 0.

| difficulty | gen 0 best (random baseline) | final best (mean ± sd) | improvement | gen reaching 95% of final | final avg of population |
|---|---|---|---|---|---|
| 0.1 | -2.681 | 1.064 ± 0.070 | +3.745 | 40.4 | 0.886 |
| 0.3 | -0.808 | 1.188 ± 0.088 | +1.996 | 25.0 | 1.039 |
| 0.5 | 0.331 | 1.174 ± 0.096 | +0.843 | 36.4 | 1.008 |
| 0.7 | 0.363 | 1.084 ± 0.159 | +0.721 | 38.6 | 0.916 |
| 0.9 | -0.674 | 0.697 ± 0.167 | +1.371 | 35.0 | 0.516 |

| theme | final best (mean ± sd) |
|---|---|
| snow | 1.090 ± 0.205 |
| forest | 0.956 ± 0.210 |
| cave | 1.090 ± 0.205 |
