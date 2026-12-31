# Causal source-only forecasts, volatility, and distribution shape (M147–M155)

This is research, not live trading. The price forecasts concern retained BTC derivative source prices, not BRTI or official market settlement. Settlement-value tests use previously studied historical print-support proxies and modeled fees, not actual fills or independent profitability evidence. No new source access, protected outcomes, order submission, or promotion.

## M147/M148: mean and dispersion forecast

Fixed 42-day archived source grid, 241,920 causal 15-second bars (241,291 usable). Inputs: 8 returns, 8 flow imbalances and 8 log volumes, ending close−270s or close−510s. Fixed Ridge(50), earlier completed minute training anchors strictly before UTC decision-day midnight−30min, no fold-specific tuning. July240 1,430 matched movements: Ridge MAE 6.2966 bps vs zero drift 6.2840; sign accuracy 51.36% (1,398 nonzero targets). August480 2,103: Ridge MAE 7.5184 vs 7.5025; sign accuracy 49.22% (2,056 nonzero). Neither passes both preregistered gates; zero drift is neutral 50%.

For absolute displacement, M148 compared same fixed causal fit with earlier historical mean magnitude and a simple trailing 128-price random-walk scale, on the complete matched subset:

| Source/horizon | Ridge MAE/NLL | Mean MAE/NLL | Recent MAE/NLL |
|---|---:|---:|---:|
| July240 (1420) | 4.9654/3.5825 | 5.3939/3.6809 | 4.5031/3.5431 |
| Aug480 (2095) | 6.2908/6.7300 | 7.0585/4.1978 | 5.5456/3.9252 |

Learned magnitude did not beat the fixed recent comparator. It was not used as an economic feature. The source-only simple recent magnitude is a distinct candidate context, not a trained predictive edge.

Specs SHA256 M147 `4f086081fb873ccd2e8b27799a93ba4b5c34bc5d14817ef306fb8e7ad6559732`, M148 `30e32ac0a76ff28999f7a6684230a43aec07aa53800984c64e21b06dd096c132`.
Reports `b8bddcc46f0787b40d2f61dcd6c5b077933fd953e2bd04315e04e5c1a990c13e`, `1d02b38adbf04e0e300fa8d26aa42795b671ddaae620c1e1d6d87806abdaf020`.

## M149/M151: fixed recent dispersion and cross-horizon stress

On each identical earlier daily matched source subset, append unsigned
log1p(recent magnitude bps) and signed existing gap interaction. Models
fixed C=.05, same modeled fees, cap, settlement hold, original risk and
no-trade. July (924 evaluated) new explicit+dispersion lost −.54167
cent / −1.9102 centicent compared with explicit-only −.59555 / −.7468.
August (1,188 evaluated) positive direct-case explicit+dispersion +.6283
(50/36 supported/wins), vs explicit +.0706 (44/28); without biggest
winner +.4571, worst leave-day +.2876. Conservative fee route still
lost −.21178. Broad July and August outcomes are reused.

The predeclared M151 fixed July→August horizon transfer (1,560 training,
1,838 targets) failed again: explicit+dispersion direct −1.4766 vs
−.0588 original; base+dispersion −1.0125 vs +.4511. The apparent
August earlier-only gain therefore provides no reliable evidence for promotion.

M149 report SHA `fa472150b3a9c864056ad773fa142aec16d8f855105b32f4f04766ed37af6c3d`;
M151 report SHA `b1d991b073d1777bc1622a4a286d69b2ad36fa82c9f3c9ac4450aabf00d6a092`.

## M150/M153: prior-only standardized displacement distribution

Compare inclusive Laplace-smoothed empirical CDF at seven fixed
thresholds with fixed Gaussian and Student-t(5) (unit variance).
The M153 binary volatility acceleration regime is shrunk with
n/(n+1000) to original pooled CDF. Earlier-source-only data, no
discretionary regime selection.

| Horizon | Gaussian Brier/NLL | Student5 | Pooled | Regime |
|---|---:|---:|---:|---:|
| July240 | .132107/.413018 | .131312/.410783 | .131534/.411695 | .131476/.411494 |
| Aug480 | .142761/.445610 | .142712/.445288 | .142456/.442699 | .142387/.442395 |

Only August passes the predeclared pooled and regime source gates,
by small margins. These are source-price distribution scores, not
settlement accuracy or returns.

M150 report SHA `738a954d72c35011647f57d9fd4c22446be0021c61d6df11b42fa774a769f8d3`;
M153 report SHA `79a5d753cfeaa03b6004a4fac4ca9de8ce45c5072bbf08ee6db8b657479eda20`.

## M152/M155: source shape proxy in August settlement research

Fixed Gaussian, pooled empirical or shrunk regime CDF evaluated at
negative existing standardized proxy gap. Complementary clipped logits
added as features, not treated as official settlement odds. Match
1,188 evaluated markets; earlier-only source distribution at each
decision day, no future-price availability selection. Explicit empirical
direct +.1125 (45/30) vs explicit +.0706, Gaussian −.0318; conservative
empirical −.35358 vs −.35198 original. Regime gives exactly the same
replay counts/net as pooled empirical under both routes. No source
shape produces reliable modeled profit.

M152 report SHA `f85eb968f9d1dd669a70293068e2de319a7003cff4fcb31e8d8c10bfe669ce32`;
M155 report SHA `00616874d633ffeafd520caef634819ee18c3eb0440c052f8acb048963cbcb43`.

## M154: source direction probabilities

Fixed standardized logistic all 24 vs returns-only, excluding zero source returns. July all24 accuracy 50.858%, Brier .249951, logloss .692950 vs returns-only Brier .249598/logloss .692254; August accuracy 49.514%, Brier .250040/logloss .693193 underperform neutral. Neither passes, no economic feature or promotion.

M154 report SHA `65047e62e4c3cee1d0d0b1d13b466133d41150338b9e7433faf23089adc73083`.
