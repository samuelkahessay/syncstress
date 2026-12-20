// Design arithmetic. Mirrors src/syncstress/design.py; tests/test_workbench.py checks the two agree.
(function (root) {
  function erf(x) {
    // Abramowitz and Stegun 7.1.26 is too coarse for power curves; use a series/continued fraction via erfc.
    const t = 1 / (1 + 0.5 * Math.abs(x));
    const tau = t * Math.exp(-x * x - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 +
      t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))));
    return x >= 0 ? 1 - tau : tau - 1;
  }
  const normCdf = (x) => 0.5 * (1 + erf(x / Math.SQRT2));
  const normPdf = (x) => Math.exp(-0.5 * x * x) / Math.sqrt(2 * Math.PI);
  function normPpf(p) {
    // Acklam's rational approximation, refined with one Halley step.
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
    const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
    const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
    const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    let x;
    if (p < 0.02425) {
      const q = Math.sqrt(-2 * Math.log(p));
      x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    } else if (p > 1 - 0.02425) {
      const q = Math.sqrt(-2 * Math.log(1 - p));
      x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1);
    } else {
      const q = p - 0.5, r = q * q;
      x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
    }
    const e = normCdf(x) - p, u = e * Math.sqrt(2 * Math.PI) * Math.exp(x * x / 2);
    return x - u / (1 + x * u / 2);
  }
  function slopeSamplingVariance(epochs, motherWithinSd, infantResidSd) {
    if (epochs <= 4) return Infinity;
    return (infantResidSd * infantResidSd) / (motherWithinSd * motherWithinSd * (epochs - 4));
  }
  function slopeReliability(epochs, syncSd, motherWithinSd, infantResidSd) {
    const noise = slopeSamplingVariance(epochs, motherWithinSd, infantResidSd);
    return (syncSd * syncSd) / (syncSd * syncSd + noise);
  }
  function lgamma(x) {
    // Lanczos approximation (g = 7, n = 9), accurate to about 1e-14 for x > 0.5.
    const g = 7, coef = [0.99999999999980993, 676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059,
      12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
    if (x < 0.5) return Math.log(Math.PI / Math.sin(Math.PI * x)) - lgamma(1 - x);
    x -= 1;
    let a = coef[0];
    const t = x + g + 0.5;
    for (let i = 1; i < 9; i++) a += coef[i] / (x + i);
    return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a);
  }
  const SIMPSON_STEPS = 2000;
  function scoreReliability(epochs, syncSd, motherWithinSd, infantResidSd) {
    // Reliability of the precision-weighted score. Same Simpson rule as design.score_reliability.
    const k = epochs - 2;
    if (k <= 2) return 0;
    const c = (infantResidSd * infantResidSd) / (motherWithinSd * motherWithinSd), tau2 = syncSd * syncSd;
    const upper = k + 10 * Math.sqrt(2 * k) + 40, step = upper / SIMPSON_STEPS;
    const logNorm = -(k / 2) * Math.log(2) - lgamma(k / 2);
    let total = 0;
    for (let i = 1; i <= SIMPSON_STEPS; i++) {
      const q = i * step, w = i === SIMPSON_STEPS ? 1 : i % 2 ? 4 : 2;
      total += w * Math.exp((k / 2 - 1) * Math.log(q) - q / 2 + logNorm) * tau2 * q / (tau2 * q + c);
    }
    return total * step / 3;
  }
  function epochsForReliability(target, syncSd, motherWithinSd, infantResidSd) {
    const reaches = (T) => scoreReliability(T, syncSd, motherWithinSd, infantResidSd) >= target;
    let hi = 8;
    while (!reaches(hi)) { if (hi >= 2000000) return null; hi = Math.min(hi * 2, 2000000); }
    let lo = Math.floor(hi / 2);
    while (hi - lo > 1) { const mid = Math.floor((lo + hi) / 2); if (reaches(mid)) hi = mid; else lo = mid; }
    return hi;
  }
  function interactionSe(nOutcome, reliability, otherR2) {
    return Math.sqrt((1 - (otherR2 || 0)) / (nOutcome * reliability));
  }
  function power(effect, se, alpha) {
    const z = normPpf(1 - (alpha || 0.05) / 2), ncp = Math.abs(effect) / se;
    return 1 - normCdf(z - ncp) + normCdf(-z - ncp);
  }
  function nForPower(effect, reliability, target, alpha, otherR2) {
    const z = normPpf(1 - (alpha || 0.05) / 2) + normPpf(target || 0.8);
    return Math.ceil(Math.pow(z / Math.abs(effect), 2) * (1 - (otherR2 || 0)) / reliability - 1e-9);
  }
  function retrodesign(trueEffect, se, alpha) {
    const z = normPpf(1 - (alpha || 0.05) / 2), lam = Math.abs(trueEffect) / se;
    const pHi = 1 - normCdf(z - lam), pLo = normCdf(-z - lam), pw = pHi + pLo;
    const upper = lam * pHi + normPdf(z - lam), lower = -lam * pLo + normPdf(-z - lam);
    return { power: pw, wrongSign: pLo / pw, exaggeration: (upper + lower) / pw / lam };
  }
  const api = { normCdf, normPpf, slopeSamplingVariance, slopeReliability, scoreReliability, epochsForReliability, interactionSe, power, nForPower, retrodesign };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SyncCalc = api;
})(typeof window !== "undefined" ? window : globalThis);
