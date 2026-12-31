# M83: frozen earlier-only four-minute conditional calibration

Economic objective: address M82's conditional forecast optimism using only earlier settled evidence. Fit the original four-minute acquisition and conditional model on matched July 1–7 rows with the existing 30-minute receipt embargo. July 8–11 supplies correction-only evidence whose receipts precede July 12 minus 30 minutes. In each calibration market select the maximum positive modeled joint-net side using only model probabilities and cost, then consider its outcome only if public-print support was observed. This is a calibration diagnostic, not a trade rule. Require 100 supported observations, four UTC days and ten of each settlement label. Fit one constant logit intercept with L2 penalty 30 over [-3,0], never increase conditional probability. Freeze the original model and intercept before both July 12–15 and July 16–20.

Compare the original and corrected same-model four-minute policy on identical targets with unchanged fee, acquisition/conditional margins, quantity cap, holding and matched support. Report calibration population, correction, later net and risk, paired payoff error and no trade. Previously observed targets are not an independent holdout; support is not an actual fill. No automatic promotion or orders.

```sh
python king_paired_calibration.py --archive-root /private/archive-root --output /private/new-report.json
```
