| Algorithm | baseline | after-language | after-global |
|---|---|---|---|
| nlp · Top-1 | 0.389 | 0.694 | 0.667 |
| nlp · Top-5 | 0.583 | 0.944 | 0.944 |
| nlp · Answer | 0.583 | 0.944 | 0.944 |
| nlp · Escalation | 0.9 | 0.925 | 0.925 |
| nlp · Citations | 0.8 | 0.975 | 0.9 |
| nlp · Latency ms | 29 | 27 | 28 |
| rule_based · Top-1 | 0.472 | 0.833 | 0.833 |
| rule_based · Top-5 | 0.611 | 0.972 | 0.972 |
| rule_based · Answer | 0.528 | 0.889 | 0.889 |
| rule_based · Escalation | 0.9 | 0.925 | 0.925 |
| rule_based · Citations | 1.0 | 1.0 | 0.9 |
| rule_based · Latency ms | 2100 | 1800 | 1631 |
| semantic · Top-1 | 0.528 | 0.861 | 0.861 |
| semantic · Top-5 | 0.639 | 1.0 | 1.0 |
| semantic · Answer | 0.639 | 1.0 | 1.0 |
| semantic · Escalation | 0.9 | 0.925 | 0.925 |
| semantic · Citations | 1.0 | 1.0 | 0.9 |
| semantic · Latency ms | 120 | 124 | 122 |

## By language

| Algorithm | Language | baseline top-1 | after-language top-1 | after-global top-1 |
|---|---|---|---|---|
| nlp | en | 0.609 | 0.609 | 0.565 |
| nlp | ms | 0.0 | 0.846 | 0.846 |
| rule_based | en | 0.739 | 0.739 | 0.739 |
| rule_based | ms | 0.0 | 1.0 | 1.0 |
| semantic | en | 0.826 | 0.826 | 0.826 |
| semantic | ms | 0.0 | 0.923 | 0.923 |
