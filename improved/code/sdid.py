"""Synthetic difference-in-differences (Arkhangelsky et al. 2021), block design, with the clustered bootstrap.

Written from the description in Arkhangelsky et al. (2021) and Clarke, Pailanir, Athey and Imbens (2023, arXiv 2301.11859),
the Stata command the authors of the study used. The defaults follow those papers: unit weights and time weights with an
intercept, regularization zeta_omega = (N_tr * T_post)^(1/4) * sigma and zeta_lambda = 1e-6 * sigma, where sigma is the
standard deviation of first differences of control outcomes before treatment; a Frank-Wolfe solver; 100 iterations, one sparsification
of the time weights and of the unit weights, then a second pass (as synthdid_estimate of the R package synthdid 0.0.9). The bootstrap resamples units with replacement and drops a draw with no treated or no control unit.
"""
import numpy as np


def _fw_step(A, x, b, eta):
    Ax = A @ x
    half_grad = (Ax - b) @ A + eta * x
    i = int(np.argmin(half_grad))
    d_x = -x.copy()
    d_x[i] = 1 - x[i]
    if np.all(d_x == 0):
        return x
    d_err = A[:, i] - Ax
    step = -(half_grad @ d_x) / (d_err @ d_err + eta * (d_x @ d_x))
    return x + min(1.0, max(0.0, step)) * d_x


def _sc_weight_fw(Y, zeta, intercept=True, lam=None, min_decrease=1e-3, max_iter=1000):
    """Weights on the first columns of Y that best fit its last column (rows are the fitting observations)."""
    T0 = Y.shape[1] - 1
    N0 = Y.shape[0]
    lam = np.full(T0, 1.0 / T0) if lam is None else lam.copy()
    if intercept:
        Y = Y - Y.mean(axis=0)
    A, b = Y[:, :T0], Y[:, T0]
    eta = N0 * zeta ** 2
    vals = []
    t = 0
    while t < max_iter and (t < 2 or vals[t - 2] - vals[t - 1] > min_decrease ** 2):
        t += 1
        lam = _fw_step(A, lam, b, eta)
        err = Y @ np.append(lam, -1.0)
        vals.append(zeta ** 2 * (lam @ lam) + (err @ err) / N0)
    return lam


def _sparsify(v):
    v = v.copy()
    v[v <= v.max() / 4] = 0
    return v / v.sum()


def sdid(Y, n_control, t_pre, max_iter=10000, max_iter_pre_sparsify=100):
    """Y: units x periods array, control units first, pre-treatment periods first. Returns (tau, omega, lambda)."""
    N, T = Y.shape
    N0, T0 = n_control, t_pre
    N1, T1 = N - N0, T - T0
    noise = np.std(np.diff(Y[:N0, :T0], axis=1), ddof=1)
    zeta_omega = (N1 * T1) ** 0.25 * noise
    zeta_lambda = 1e-6 * noise
    min_dec = 1e-5 * noise
    # collapsed form: control rows with pre periods and their post mean; last row the treated mean
    Yc = np.zeros((N0 + 1, T0 + 1))
    Yc[:N0, :T0] = Y[:N0, :T0]
    Yc[:N0, T0] = Y[:N0, T0:].mean(axis=1)
    Yc[N0, :T0] = Y[N0:, :T0].mean(axis=0)
    Yc[N0, T0] = Y[N0:, T0:].mean()
    lam = _sc_weight_fw(Yc[:N0, :], zeta_lambda, True, None, min_dec, max_iter_pre_sparsify)
    lam = _sc_weight_fw(Yc[:N0, :], zeta_lambda, True, _sparsify(lam), min_dec, max_iter)
    om = _sc_weight_fw(Yc[:, :T0].T, zeta_omega, True, None, min_dec, max_iter_pre_sparsify)
    om = _sc_weight_fw(Yc[:, :T0].T, zeta_omega, True, _sparsify(om), min_dec, max_iter)
    w_unit = np.concatenate([-om, np.full(N1, 1.0 / N1)])
    w_time = np.concatenate([-lam, np.full(T1, 1.0 / T1)])
    return float(w_unit @ Y @ w_time), om, lam


def sdid_panel(Y, treated, t_pre):
    """Y: units x periods; treated: boolean per unit. Reorders units (controls first) and calls sdid."""
    order = np.argsort(treated, kind="stable")
    return sdid(Y[order], int((~treated).sum()), t_pre)[0]


def bootstrap_se(Y, treated, t_pre, reps=1000, seed=1213):
    """Clustered bootstrap over units (Algorithm 2 of Arkhangelsky et al. 2021). Variance with divisor B."""
    rng = np.random.default_rng(seed)
    N = Y.shape[0]
    est = []
    while len(est) < reps:
        idx = rng.integers(0, N, N)
        tr = treated[idx]
        if tr.all() or (~tr).all():
            continue
        est.append(sdid_panel(Y[idx], tr, t_pre))
    est = np.array(est)
    return float(np.sqrt(np.mean((est - est.mean()) ** 2))), est
