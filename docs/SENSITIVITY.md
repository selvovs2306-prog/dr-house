# Dr. House — weight sensitivity

Each scoring weight was scaled by 0.5, 0.75, 1.25, 1.5, 2.0 (one at a time) on 11 cases in `cases/`. Blind cases were not used.

**5 of 8 weights** keep every metric at 100% across the whole range — the results come from the reasoning structure, not from fine-tuned numbers.

Where a metric dips below 100%, it is the hardest case, `diabetic_ckd_01` (diabetes as the hidden root cause of kidney disease), with one of its two confirming lab tests removed: the root cause then rests on a single test.

| Weight | Meaning | x | All data | Corrupted | Wrong anchor rejected | Control kept | Waits for evidence |
|---|---|---|---|---|---|---|---|
| default | default weights | 1.0 | 100% | 100% | 100% | 100% | 100% |
| alpha | penalty per unexplained finding | 0.5 | 100% | 98% | 100% | 100% | 100% |
| alpha | penalty per unexplained finding | 0.75 | 100% | 98% | 100% | 100% | 100% |
| alpha | penalty per unexplained finding | 1.25 | 100% | 100% | 100% | 100% | 100% |
| alpha | penalty per unexplained finding | 1.5 | 100% | 100% | 100% | 100% | 100% |
| alpha | penalty per unexplained finding | 2.0 | 100% | 100% | 100% | 100% | 100% |
| beta | penalty per contradicting finding | 0.5 | 100% | 100% | 100% | 100% | 100% |
| beta | penalty per contradicting finding | 0.75 | 100% | 100% | 100% | 100% | 100% |
| beta | penalty per contradicting finding | 1.25 | 100% | 100% | 100% | 100% | 100% |
| beta | penalty per contradicting finding | 1.5 | 100% | 100% | 100% | 100% | 100% |
| beta | penalty per contradicting finding | 2.0 | 100% | 100% | 100% | 100% | 100% |
| gamma | bonus for a matching exposure | 0.5 | 100% | 100% | 100% | 100% | 100% |
| gamma | bonus for a matching exposure | 0.75 | 100% | 100% | 100% | 100% | 100% |
| gamma | bonus for a matching exposure | 1.25 | 100% | 100% | 100% | 100% | 100% |
| gamma | bonus for a matching exposure | 1.5 | 100% | 100% | 100% | 100% | 100% |
| gamma | bonus for a matching exposure | 2.0 | 100% | 100% | 100% | 100% | 100% |
| delta | penalty for failed treatment | 0.5 | 100% | 100% | 100% | 100% | 100% |
| delta | penalty for failed treatment | 0.75 | 100% | 100% | 100% | 100% | 100% |
| delta | penalty for failed treatment | 1.25 | 100% | 98% | 100% | 100% | 100% |
| delta | penalty for failed treatment | 1.5 | 100% | 98% | 100% | 100% | 100% |
| delta | penalty for failed treatment | 2.0 | 100% | 98% | 100% | 100% | 100% |
| epsilon | penalty for a missing required exposure | 0.5 | 100% | 100% | 100% | 100% | 100% |
| epsilon | penalty for a missing required exposure | 0.75 | 100% | 100% | 100% | 100% | 100% |
| epsilon | penalty for a missing required exposure | 1.25 | 100% | 100% | 100% | 100% | 100% |
| epsilon | penalty for a missing required exposure | 1.5 | 100% | 100% | 100% | 100% | 100% |
| epsilon | penalty for a missing required exposure | 2.0 | 100% | 100% | 100% | 100% | 100% |
| zeta | weight of an absent sign | 0.5 | 100% | 100% | 100% | 100% | 100% |
| zeta | weight of an absent sign | 0.75 | 100% | 100% | 100% | 100% | 100% |
| zeta | weight of an absent sign | 1.25 | 100% | 98% | 100% | 100% | 100% |
| zeta | weight of an absent sign | 1.5 | 100% | 98% | 100% | 100% | 100% |
| zeta | weight of an absent sign | 2.0 | 100% | 98% | 100% | 100% | 100% |
| rule_out | weight of a normal rule-out test | 0.5 | 100% | 100% | 100% | 100% | 100% |
| rule_out | weight of a normal rule-out test | 0.75 | 100% | 100% | 100% | 100% | 100% |
| rule_out | weight of a normal rule-out test | 1.25 | 100% | 100% | 100% | 100% | 100% |
| rule_out | weight of a normal rule-out test | 1.5 | 100% | 100% | 100% | 100% | 100% |
| rule_out | weight of a normal rule-out test | 2.0 | 100% | 100% | 100% | 100% | 100% |
| gate_margin | how far a cause-less hypothesis stays below the best one | 0.5 | 100% | 100% | 100% | 100% | 100% |
| gate_margin | how far a cause-less hypothesis stays below the best one | 0.75 | 100% | 100% | 100% | 100% | 100% |
| gate_margin | how far a cause-less hypothesis stays below the best one | 1.25 | 100% | 100% | 100% | 100% | 100% |
| gate_margin | how far a cause-less hypothesis stays below the best one | 1.5 | 100% | 100% | 100% | 100% | 100% |
| gate_margin | how far a cause-less hypothesis stays below the best one | 2.0 | 100% | 100% | 100% | 100% | 100% |
