"""Meta-analysis engine (inverse-variance, fixed and random effects).

Effect sizes follow the conventions of R's metafor/meta and Stata's meta suite so results can be
cross-checked with the generated R and Stata scripts:

  binary      OR, RR (log scale), RD          0.5 added to all cells of a study with a zero cell
  continuous  MD, SMD (Hedges' g)
  proportion  PLO (logit), PFT (Freeman–Tukey double arcsine), PRAW (untransformed)
  generic     GEN (estimate + SE or 95% CI), GENLOG (ratio estimate + 95% CI, pooled on log scale)

Random-effects τ²: REML (default, as in metafor and meta) or DerSimonian–Laird; optional
Hartung–Knapp–Sidik–Jonkman CI. Heterogeneity: Q, I² (τ²-based, as metafor), H², τ², 95% prediction
interval (t with k−2 df, Higgins 2009).
"""
import math

import numpy as np
from scipy import stats

Z = stats.norm.ppf(0.975)

MEASURES = {
    "binary": {"OR": "Odds ratio", "RR": "Risk ratio", "RD": "Risk difference"},
    "continuous": {"MD": "Mean difference", "SMD": "Standardised mean difference (Hedges' g)"},
    "proportion": {"PLO": "Proportion (logit transformation)", "PFT": "Proportion (Freeman–Tukey double arcsine)",
                   "PRAW": "Proportion (untransformed)"},
    "generic": {"GEN": "Generic estimate (difference scale)", "GENLOG": "Generic ratio (OR/RR/HR, log scale)"},
}
INPUTS = {
    "binary": [("e1", "Events (exp.)"), ("n1", "Total (exp.)"), ("e2", "Events (control)"), ("n2", "Total (control)")],
    "continuous": [("m1", "Mean (exp.)"), ("sd1", "SD (exp.)"), ("n1", "N (exp.)"), ("m2", "Mean (control)"), ("sd2", "SD (control)"), ("n2", "N (control)")],
    "proportion": [("x", "Events / cases"), ("n", "Sample size")],
    "generic": [("est", "Estimate"), ("lower", "95% CI lower"), ("upper", "95% CI upper"), ("se", "SE (optional, instead of CI)")],
}
RATIO = {"OR", "RR", "GENLOG"}


class RowError(ValueError):
    pass


def _num(d, k, required=True):
    v = d.get(k, "")
    if v in ("", None):
        if required:
            raise RowError(f"missing {k}")
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise RowError(f"{k} is not a number")


def effect(data_type: str, measure: str, d: dict) -> dict:
    """Return {yi, vi, ...} for one study (on the analysis scale)."""
    if data_type == "binary":
        a, n1, c, n2 = (_num(d, k) for k in ("e1", "n1", "e2", "n2"))
        if n1 <= 0 or n2 <= 0 or not (0 <= a <= n1) or not (0 <= c <= n2):
            raise RowError("events must be between 0 and total")
        b, dd = n1 - a, n2 - c
        if measure in ("OR", "RR") and ((a == 0 and c == 0) or (b == 0 and dd == 0)):
            raise RowError("no events (or all events) in both groups — study does not contribute to a ratio measure")
        if measure == "RD":
            p1, p2 = a / n1, c / n2
            return {"yi": p1 - p2, "vi": p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2}
        if 0 in (a, b, c, dd):
            a, b, c, dd = a + .5, b + .5, c + .5, dd + .5
        if measure == "OR":
            return {"yi": math.log(a * dd / (b * c)), "vi": 1 / a + 1 / b + 1 / c + 1 / dd}
        if measure == "RR":
            m1, m2 = a + b, c + dd
            return {"yi": math.log((a / m1) / (c / m2)), "vi": 1 / a - 1 / m1 + 1 / c - 1 / m2}
    if data_type == "continuous":
        m1, s1, n1, m2, s2, n2 = (_num(d, k) for k in ("m1", "sd1", "n1", "m2", "sd2", "n2"))
        if n1 < 2 or n2 < 2 or s1 <= 0 or s2 <= 0:
            raise RowError("need N ≥ 2 and SD > 0 in both groups")
        if measure == "MD":
            return {"yi": m1 - m2, "vi": s1 ** 2 / n1 + s2 ** 2 / n2}
        if measure == "SMD":
            df = n1 + n2 - 2
            sp = math.sqrt(((n1 - 1) * s1 ** 2 + (n2 - 1) * s2 ** 2) / df)
            j = math.exp(math.lgamma(df / 2) - math.log(math.sqrt(df / 2)) - math.lgamma((df - 1) / 2))
            g = j * (m1 - m2) / sp
            return {"yi": g, "vi": 1 / n1 + 1 / n2 + g ** 2 / (2 * (n1 + n2))}
    if data_type == "proportion":
        x, n = _num(d, "x"), _num(d, "n")
        if n <= 0 or not (0 <= x <= n):
            raise RowError("cases must be between 0 and N")
        if measure == "PLO":
            xx, nn = (x + .5, n + 1) if x in (0, n) else (x, n)
            return {"yi": math.log(xx / (nn - xx)), "vi": 1 / xx + 1 / (nn - xx), "n": n}
        if measure == "PFT":
            return {"yi": math.asin(math.sqrt(x / (n + 1))) + math.asin(math.sqrt((x + 1) / (n + 1))), "vi": 1 / (n + .5), "n": n}
        if measure == "PRAW":
            p = x / n
            if p in (0, 1):
                raise RowError("untransformed proportion of 0 or 1 has zero variance — use logit or Freeman–Tukey")
            return {"yi": p, "vi": p * (1 - p) / n, "n": n}
    if data_type == "generic":
        est = _num(d, "est")
        se = _num(d, "se", required=False)
        lo, hi = _num(d, "lower", required=False), _num(d, "upper", required=False)
        if measure == "GENLOG":
            if est <= 0 or (lo is not None and lo <= 0):
                raise RowError("ratio estimates and limits must be > 0")
            y = math.log(est)
            if se is None:
                if lo is None or hi is None:
                    raise RowError("give the 95% CI or the SE (of the log ratio)")
                se = (math.log(hi) - math.log(lo)) / (2 * Z)
            return {"yi": y, "vi": se ** 2}
        if se is None:
            if lo is None or hi is None:
                raise RowError("give the 95% CI or the SE")
            se = (hi - lo) / (2 * Z)
        return {"yi": est, "vi": se ** 2}
    raise RowError(f"unknown data type/measure {data_type}/{measure}")


# ------------------------------------------------------------------ back-transformation
def back(measure: str, y: float, n_harm: float = None) -> float:
    if y is None or (isinstance(y, float) and math.isnan(y)):
        return None
    if measure in RATIO:
        return math.exp(y)
    if measure == "PLO":
        return 1 / (1 + math.exp(-y))
    if measure == "PFT":
        # Miller (1978) inverse of the Freeman–Tukey double arcsine, using the harmonic mean N
        n = n_harm or 1
        s = math.sin(y)
        if s == 0:
            return 0.0
        inner = 1 - (s + (s - 1 / s) / n) ** 2
        p = 0.5 * (1 - math.copysign(1, math.cos(y)) * math.sqrt(max(0.0, inner)))
        return min(1.0, max(0.0, p))
    return y


def null_value(measure):
    return 1.0 if measure in RATIO else (None if measure in ("PLO", "PFT", "PRAW") else 0.0)


# ------------------------------------------------------------------ pooling
def tau2_dl(y, v):
    w = 1 / v
    mu = np.sum(w * y) / np.sum(w)
    q = np.sum(w * (y - mu) ** 2)
    c = np.sum(w) - np.sum(w ** 2) / np.sum(w)
    return max(0.0, (q - (len(y) - 1)) / c) if c > 0 else 0.0


def tau2_reml(y, v, tol=1e-10, maxit=1000):
    t2 = tau2_dl(y, v)
    for _ in range(maxit):
        w = 1 / (v + t2)
        mu = np.sum(w * y) / np.sum(w)
        new = max(0.0, np.sum(w ** 2 * ((y - mu) ** 2 - v)) / np.sum(w ** 2) + 1 / np.sum(w))
        if abs(new - t2) < tol:
            return new
        t2 = new
    return t2


def pool(y, v, method="REML", hksj=False):
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    if k == 0:
        return None
    w = 1 / v
    mu_fe = float(np.sum(w * y) / np.sum(w))
    se_fe = float(math.sqrt(1 / np.sum(w)))
    q = float(np.sum(w * (y - mu_fe) ** 2))
    df = k - 1
    out = {"k": k, "Q": q, "df": df, "pQ": float(stats.chi2.sf(q, df)) if df > 0 else None,
           "fixed": {"est": mu_fe, "se": se_fe, "lo": mu_fe - Z * se_fe, "hi": mu_fe + Z * se_fe,
                     "z": mu_fe / se_fe, "p": float(2 * stats.norm.sf(abs(mu_fe / se_fe))), "weights": list(100 * w / np.sum(w))}}
    if method == "FE" or k == 1:
        t2 = 0.0
    elif method == "DL":
        t2 = tau2_dl(y, v)
    else:
        t2 = tau2_reml(y, v)
    s2 = df * np.sum(w) / (np.sum(w) ** 2 - np.sum(w ** 2)) if k > 1 else 0.0  # typical within-study variance
    out["tau2"], out["tau"] = float(t2), float(math.sqrt(t2))
    out["I2"] = float(100 * t2 / (t2 + s2)) if k > 1 and (t2 + s2) > 0 else 0.0
    if method == "FE":
        out["I2"] = float(max(0.0, 100 * (q - df) / q)) if q > 0 else 0.0
    out["H2"] = float(100 / (100 - out["I2"])) if out["I2"] < 100 else float("inf")
    wr = 1 / (v + t2)
    mu = float(np.sum(wr * y) / np.sum(wr))
    se = float(math.sqrt(1 / np.sum(wr)))
    crit, dist = Z, "z"
    if hksj and k > 1:
        qh = float(np.sum(wr * (y - mu) ** 2) / df)
        se = math.sqrt(qh / np.sum(wr))
        crit, dist = float(stats.t.ppf(0.975, df)), "t"
    stat = mu / se if se > 0 else float("inf")
    p = float(2 * (stats.t.sf(abs(stat), df) if dist == "t" else stats.norm.sf(abs(stat))))
    rand = {"est": mu, "se": se, "lo": mu - crit * se, "hi": mu + crit * se, "stat": stat, "dist": dist, "p": p,
            "weights": list(100 * wr / np.sum(wr))}
    if k >= 3:
        tc = float(stats.t.ppf(0.975, k - 2))
        rand["pi_lo"], rand["pi_hi"] = mu - tc * math.sqrt(t2 + se ** 2), mu + tc * math.sqrt(t2 + se ** 2)
    out["random"] = rand
    out["method"], out["hksj"] = method, bool(hksj)
    return out


def egger(y, v):
    """Egger's regression test: standardised effect on precision; tests the intercept (t, k−2 df)."""
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    if k < 3:
        return None
    se = np.sqrt(v)
    Y, X = y / se, 1 / se
    A = np.column_stack([np.ones(k), X])
    beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
    resid = Y - A @ beta
    s2 = float(resid @ resid) / (k - 2)
    cov = s2 * np.linalg.inv(A.T @ A)
    t = beta[0] / math.sqrt(cov[0, 0])
    return {"intercept": float(beta[0]), "se": float(math.sqrt(cov[0, 0])), "t": float(t), "df": k - 2,
            "p": float(2 * stats.t.sf(abs(t), k - 2)), "k": k}


def run(data_type, measure, rows, method="REML", hksj=False):
    """rows: [{id, label, subgroup, included, data}]. Returns a full analysis result."""
    studies, errors = [], []
    for r in rows:
        if not r.get("included", 1):
            continue
        try:
            e = effect(data_type, measure, r["data"])
        except RowError as ex:
            errors.append({"id": r.get("id"), "label": r["label"], "error": str(ex)})
            continue
        studies.append({"id": r.get("id"), "label": r["label"], "subgroup": (r.get("subgroup") or "").strip(), **e})
    res = {"data_type": data_type, "measure": measure, "measure_name": MEASURES[data_type][measure],
           "ratio": measure in RATIO, "null": null_value(measure), "errors": errors, "studies": studies}
    if not studies:
        res["overall"] = None
        return res
    y = [s["yi"] for s in studies]
    v = [s["vi"] for s in studies]
    ns = [s.get("n") for s in studies if s.get("n")]
    n_harm = len(ns) / sum(1 / n for n in ns) if ns else None
    bt = lambda val, n=n_harm: back(measure, val, n)  # noqa: E731
    ov = pool(y, v, method, hksj)
    for i, s in enumerate(studies):
        se = math.sqrt(s["vi"])
        s["se"] = se
        n_i = s.get("n")
        s["est"], s["lo"], s["hi"] = bt(s["yi"], n_i), bt(s["yi"] - Z * se, n_i), bt(s["yi"] + Z * se, n_i)
        s["w_fixed"], s["w_random"] = ov["fixed"]["weights"][i], ov["random"]["weights"][i]
    for key in ("fixed", "random"):
        m = ov[key]
        m["est_bt"], m["lo_bt"], m["hi_bt"] = bt(m["est"]), bt(m["lo"]), bt(m["hi"])
        if "pi_lo" in m:
            m["pi_lo_bt"], m["pi_hi_bt"] = bt(m["pi_lo"]), bt(m["pi_hi"])
        m.pop("weights", None)
    res["overall"] = ov
    res["n_harmonic"] = n_harm
    res["egger"] = egger(y, v)

    # leave-one-out sensitivity
    loo = []
    if len(studies) >= 3:
        for i, s in enumerate(studies):
            yy, vv = y[:i] + y[i + 1:], v[:i] + v[i + 1:]
            o = pool(yy, vv, method, hksj)["random"]
            loo.append({"omitted": s["label"], "est": bt(o["est"]), "lo": bt(o["lo"]), "hi": bt(o["hi"]), "p": o["p"],
                        "I2": pool(yy, vv, method, hksj)["I2"]})
    res["leave_one_out"] = loo

    # subgroups (separate τ² per subgroup; between-subgroup Q test, as RevMan / meta)
    groups = {}
    for s in studies:
        if s["subgroup"]:
            groups.setdefault(s["subgroup"], []).append(s)
    sub = []
    if len(groups) >= 2:
        for g, ss in groups.items():
            o = pool([s["yi"] for s in ss], [s["vi"] for s in ss], method, hksj)
            sub.append({"subgroup": g, "k": o["k"], "est": o["random"]["est"], "se": o["random"]["se"],
                        "est_bt": bt(o["random"]["est"]), "lo_bt": bt(o["random"]["lo"]), "hi_bt": bt(o["random"]["hi"]),
                        "I2": o["I2"], "tau2": o["tau2"]})
        ests = np.array([g["est"] for g in sub])
        wts = np.array([1 / g["se"] ** 2 for g in sub])
        mu = np.sum(wts * ests) / np.sum(wts)
        qb = float(np.sum(wts * (ests - mu) ** 2))
        res["subgroups"] = {"groups": sub, "Q_between": qb, "df": len(sub) - 1, "p": float(stats.chi2.sf(qb, len(sub) - 1))}
    return res


# ------------------------------------------------------------------ R and Stata scripts
def _r_str(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def r_script(name, data_type, measure, rows, method="REML", hksj=False):
    rows = [r for r in rows if r.get("included", 1)]
    cols = [k for k, _ in INPUTS[data_type]]
    if data_type == "generic":
        cols = ["est", "lower", "upper", "se"]
    lines = [f"# {name} — generated by DQuestReview", "# install.packages(c(\"meta\", \"metafor\"))",
             "library(meta)", "library(metafor)", "", "dat <- data.frame("]
    lines.append(f"  study = c({', '.join(_r_str(r['label']) for r in rows)}),")
    lines.append(f"  subgroup = c({', '.join(_r_str(r.get('subgroup') or '') for r in rows)}),")
    for c in cols:
        vals = [r["data"].get(c, "") for r in rows]
        lines.append(f"  {c} = c({', '.join(str(v) if str(v).strip() != '' else 'NA' for v in vals)}),")
    lines[-1] = lines[-1].rstrip(",")
    lines.append(")")
    ci = '"HK"' if hksj else '"classic"'
    common = f'method.tau = "{method if method != "FE" else "REML"}", method.random.ci = {ci}, prediction = TRUE,\n             common = TRUE, random = {"FALSE" if method == "FE" else "TRUE"}'
    sg = 'subgroup = subgroup, ' if any(r.get("subgroup") for r in rows) else ""
    if data_type == "binary":
        lines += ["", f'm <- metabin(event.e = e1, n.e = n1, event.c = e2, n.c = n2, studlab = study, data = dat, {sg}',
                  f'             sm = "{measure}", method = "Inverse", {common})']
        esc = f'dat <- escalc(measure = "{measure}", ai = e1, n1i = n1, ci = e2, n2i = n2, data = dat)'
    elif data_type == "continuous":
        lines += ["", f'm <- metacont(n.e = n1, mean.e = m1, sd.e = sd1, n.c = n2, mean.c = m2, sd.c = sd2, studlab = study, data = dat, {sg}',
                  f'              sm = "{measure}", method.smd = "Hedges", {common})']
        esc = f'dat <- escalc(measure = "{measure}", m1i = m1, sd1i = sd1, n1i = n1, m2i = m2, sd2i = sd2, n2i = n2, data = dat)'
    elif data_type == "proportion":
        sm = {"PLO": "PLOGIT", "PFT": "PFT", "PRAW": "PRAW"}[measure]
        lines += ["", f'm <- metaprop(event = x, n = n, studlab = study, data = dat, {sg}',
                  f'              sm = "{sm}", method = "Inverse", {common})']
        esc = f'dat <- escalc(measure = "{measure}", xi = x, ni = n, data = dat)'
    else:
        if measure == "GENLOG":
            lines += ["", "dat$yi <- log(dat$est)", "dat$sei <- ifelse(is.na(dat$se), (log(dat$upper) - log(dat$lower)) / (2 * qnorm(0.975)), dat$se)",
                      f'm <- metagen(TE = yi, seTE = sei, studlab = study, data = dat, {sg}sm = "RR", {common})',
                      "# sm only sets the label of the back-transformed scale: change to \"OR\" or \"HR\" as appropriate"]
        else:
            lines += ["", "dat$yi <- dat$est", "dat$sei <- ifelse(is.na(dat$se), (dat$upper - dat$lower) / (2 * qnorm(0.975)), dat$se)",
                      f'm <- metagen(TE = yi, seTE = sei, studlab = study, data = dat, {sg}sm = "MD", {common})']
        esc = "dat$vi <- dat$sei^2"
    lines += ["summary(m)", "forest(m)", "funnel(m)",
              "metabias(m, method.bias = \"linreg\", k.min = 3)   # Egger's test (interpret only with >= 10 studies)",
              "metainf(m, pooled = \"random\")                    # leave-one-out sensitivity analysis", "",
              "# --- the same model with metafor", esc,
              f'res <- rma(yi, vi, data = dat, method = "{method}"{", test = \"knha\"" if hksj else ""}, slab = study)',
              "summary(res)", "predict(res" + (", transf = exp" if measure in RATIO else ", transf = transf.ilogit" if measure == "PLO" else "") + ")",
              "forest(res" + (", atransf = exp" if measure in RATIO else "") + ")", "funnel(res)", "regtest(res, model = \"lm\")", "leave1out(res)"]
    return "\n".join(lines) + "\n"


def stata_script(name, data_type, measure, rows, method="REML", hksj=False):
    rows = [r for r in rows if r.get("included", 1)]
    cols = [k for k, _ in INPUTS[data_type]] if data_type != "generic" else ["est", "lower", "upper", "se"]
    q = lambda s: str(s).replace('"', "'")  # noqa: E731
    lines = [f"* {name} — generated by DQuestReview (Stata 16+ meta suite)", "clear",
             f"input str80 study str40 subgroup {' '.join('double ' + c for c in cols)}"]
    for r in rows:
        vals = [str(r["data"].get(c, "")).strip() or "." for c in cols]
        lines.append(f'"{q(r["label"])}" "{q(r.get("subgroup") or "")}" ' + " ".join(vals))
    lines.append("end")
    re_opt = "common" if method == "FE" else f"random({method.lower()})" + (" se(khartung)" if hksj else "")
    if data_type == "binary":
        es = {"OR": "lnoratio", "RR": "lnrratio", "RD": "rdiff"}[measure]
        lines += ["gen f1 = n1 - e1", "gen f2 = n2 - e2",
                  f"meta esize e1 f1 e2 f2, esize({es}) {re_opt} studylabel(study)"]
    elif data_type == "continuous":
        es = {"MD": "mdiff", "SMD": "hedgesg"}[measure]
        lines += [f"meta esize n1 m1 sd1 n2 m2 sd2, esize({es}) {re_opt} studylabel(study)"]
    elif data_type == "proportion":
        if measure == "PLO":
            lines += ["* logit transformation with 0.5 continuity correction for 0 or N events (as in DQuestReview)",
                      "gen double xx = cond(x == 0 | x == n, x + 0.5, x)", "gen double nn = cond(x == 0 | x == n, n + 1, n)",
                      "gen double yi = ln(xx / (nn - xx))", "gen double sei = sqrt(1/xx + 1/(nn - xx))"]
        elif measure == "PFT":
            lines += ["* Freeman-Tukey double arcsine", "gen double yi = asin(sqrt(x/(n+1))) + asin(sqrt((x+1)/(n+1)))", "gen double sei = sqrt(1/(n + 0.5))"]
        else:
            lines += ["gen double yi = x/n", "gen double sei = sqrt(yi*(1-yi)/n)"]
        lines += [f"meta set yi sei, {re_opt} studylabel(study)"]
    else:
        if measure == "GENLOG":
            lines += ["gen double yi = ln(est)", "gen double sei = cond(missing(se), (ln(upper) - ln(lower)) / (2*invnormal(0.975)), se)"]
        else:
            lines += ["gen double yi = est", "gen double sei = cond(missing(se), (upper - lower) / (2*invnormal(0.975)), se)"]
        lines += [f"meta set yi sei, {re_opt} studylabel(study)"]
    eform = ", eform" if measure in RATIO else (", transform(invlogit)" if measure == "PLO" else "")
    has_sg = any(r.get("subgroup") for r in rows)
    lines += [f"meta summarize{eform}", f"meta forestplot{eform}", "meta funnelplot",
              "meta bias, egger   // interpret only with >= 10 studies",
              f"meta summarize, leaveoneout{eform.replace(', ', ' ')}"]
    if has_sg:
        lines += [f"meta summarize, subgroup(subgroup){eform.replace(', ', ' ')}"]
    if measure == "PFT":
        lines += ["* Back-transform the pooled double-arcsine estimate with Miller's (1978) formula using the harmonic mean N,",
                  "* or use the community command: ssc install metaprop  ->  metaprop x n, random ftt label(namevar=study)"]
    return "\n".join(lines) + "\n"
