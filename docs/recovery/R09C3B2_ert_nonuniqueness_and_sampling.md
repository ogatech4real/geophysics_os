# R09C.3B2 — ERT non-uniqueness and conditional linearized sampling

## Accepted upstream baseline

R09C.3B1 was accepted at
`b27a2210ab3397e40e802f0bef259aeba86e1aad`, GitHub Actions run
`53076053778`, with all five jobs successful. This stage is offline only:
no worker dispatch, production interface, database, deployment or
dependency changes. The B1 tests and workflow are retained unchanged;
a separate numerical CI job adds this assessment.

## Question and experimental boundary

A good fit to ERT measurements does not establish a unique geological
model. We explicitly quantify the local nullspace of the data Jacobian,
construct two distinct admissible models, and run the full nonlinear
forward model to test whether the differences are resolvable relative
to the declared noise. We then characterize sampling variability and
regularization bias in a fixed linearized problem. Neither experiment
produces field-calibrated uncertainty or establishes unique geological
recovery.

The accepted B1 nominal conductive scenario is recreated from its
declared fine truth mesh, signed acquisition, fixed training and
independently offset heldout layouts and noise seeds. We refit it using
the exact B1 configuration (59 training and 13 heldout measurements,
144 one-metre block log-resistivity parameters). The fitted model, not the known
truth, is the point of differentiation. Only the training data are
used for fitting, differentiation and constructing the null direction.

## Local identifiability and nonlinear witness

Let m denote block natural-log resistivity, B the block-to-core repeat
mapping, and W the diagonal inverse standard deviations. The bounded
59 x 144 matrix A = W J B is constructed row-by-row through the
qualified weighted adjoint and B-transpose block reduction. A separate
weighted directional derivative through the actual backend checks the
assembled matrix. This small dense matrix is strictly budgeted
(maximum 96 data rows, 256 parameters); the inversion itself remains
matrix-free and unchanged.

A full SVD computes singular values and a full right basis. Numerical
rank is defined at relative threshold 1e-10 of the largest singular
value. The algebraic nullity lower bound is 144-59=85, independent of
the singular-value threshold. This is local to the fitted model and
declared measurement coordinates; it is not a global exact inverse
nullspace, a formal spatial-resolution map, or an information-theoretic
resolution guarantee.

Project a predeclared smooth deep central Gaussian target (x=8 m,
depth=5 m, x and depth standard widths 2.5 and 1 m) onto the numerical
nullspace of A; normalize to unit RMS natural-log parameter change.
Define m-minus and m-plus as the fitted model plus/minus 0.12 times
this vector. Both must satisfy the physical log bounds without clipping.
An independent backend Jv checks the null direction. The two models are
then evaluated separately by the full nonlinear solver: no linearized
predictions, re-fitting, heldout-informed direction or changed weights.

Their pairwise log-model RMS must be >=0.23; pairwise signed nonlinear
prediction differences, whitened using the original data standard
deviations, must be <=1 RMS for both training and heldout surveys.
Each alternative must separately satisfy train weighted RMS <=1.8 and
heldout <=2.5. We retain predictions, both models and differences to
the nominal prediction. These are finite noisy-data indistinguishability
screens, not a claim that the two forward responses are exactly equal
or that a particular statistical hypothesis test has accepted equality.

## Conditional sampling and bias

For an explicitly linearized increment experiment,

    y = A t + e, e ~ N(0, I)
    estimator u = argmin [ 0.5 ||A u - y||² + 0.5 u^T R u ]
    G = (A^T A + R)^(-1) A^T
    E[u] = M t, M = G A
    Cov[u] = C = G G^T
    bias = (M-I) t

R is the exact deterministic block-regularization Hessian with the
same B1 weights (smallness 0.3, both index-difference weights 6).
We solve with a Cholesky factorization and check the normal equation.
t is a frozen smooth deep positive and shallow negative log increment.
This standalone increment estimator is centered at zero increment,
not the nonlinear fit's full objective or a nonlinear posterior.
It omits nonlinear remainder, changing sensitivities and active
optimizer bounds. Model resolution M is the conditional linear
averaging operator; trace(M) is the effective data degrees of freedom.
It is not the numerical rank of A. R is not a calibrated Gaussian prior.

C is noise sampling covariance, not inverse Hessian posterior covariance.
Zero sampling variance can indicate an entirely data-insensitive
coordinate; it emphatically does not imply zero geological uncertainty.
Individual 95% marginal sampling intervals are checked across 4,096
seeded independent white Gaussian error realizations. Coordinates with
standard deviation <=1e-12 are reported separately, not silently treated
as exactly known. The resulting estimates share correlated model
coordinates; coverage is not a simultaneous confidence band and the
coordinates are not independent statistical replicates.

We compute coverage relative to the estimator's known expectation
and to the fixed known true increment separately. The expected mean
coverage around its own expectation is 95%, conditional on the assumed
linear model; coverage of truth may be low due to deterministic
regularization bias. The analytic bias-aware truth coverage is computed
from the Gaussian CDF and compared to empirical truth coverage.
Low truth coverage is evidence of the limits of these intervals, not a
reason to recalibrate the interval post hoc.

## Prospective criteria and evidence

All numeric limits appear in the executable benchmark. Alongside the
nonlinear witness checks, require independent adjoint product relative
error <=1e-8, null action relative error <=1e-8, normal-equation relative
error <=1e-9, variance ratios between 0.90 and 1.10 across active
coordinates, maximum absolute standardized mean <=0.08, average
centered marginal coverage between 0.935 and 0.965, and maximum
per-coordinate empirical vs analytic bias-aware truth coverage error
<=0.04. Require successful nominal fit, valid bounds, structural
nullity, bounded effective degrees of freedom and retained offline
scope. Truth coverage itself must not be forced to 95%.

Reproduce within the pinned Python 3.12 SimPEG candidate environment
from `engine/kernel/python`:

```bash
python -m benchmarks.r09c3b2_nonuniqueness > simpeg-nonuniqueness.json
```

The report retains input package JSON and SHA-256, fitted model, mesh,
configuration, Jacobian, singular spectrum and basis, regularization
Hessian, resolution and sampling covariance matrices, both nonlinear
alternatives and actual predictions, per-coordinate coverage and
variance ratios, checks and limits. CI uploads the complete JSON plus
resolved dependencies. Nonzero exit signals an actual gate failure
or an execution error. The first local development attempt encountered
a metric-key mismatch in the reporting harness; it did not produce
an evaluable report. A regression test now covers all gate names and
failure propagation. No numeric limits were changed.

## Remaining boundary

This is a conditional linearized sampling test on one previously
accepted synthetic model, using the same physics backend and idealized
independent noise assumptions. It is not repeated nonlinear inversion,
posterior inference, absolute resistivity accuracy, simultaneous
confidence coverage, calibrated field uncertainty or field validation.
The operational inversion remains disabled. If uncertainty intervals
are eventually to be published, repeated nonlinear noise tests,
resolution against alternative geology, correlated/heavy-tailed errors
and model-discrepancy evaluation will be additional explicit gates.
The next productive external validation step is a verified independent
forward/cross-solver benchmark and then measured ERT benchmark data with
documented acquisition and known or independently constrained geology.

## Local numerical results (1 January 2027)

All 19 checks passed in the pinned numerical environment (64.36 seconds).
The accepted nominal fit was reproduced with training weighted RMS
0.884545 and heldout weighted RMS 1.121832.

| Diagnostic | Local result | Acceptance |
|---|---:|---|
| Training observations / parameters | 59 / 144 | Declared design |
| Numerical Jacobian rank | 56 | Relative threshold 1e-10 |
| Numerical local nullity | 88 | >=85 structural lower bound |
| Effective linearized data degrees of freedom | 21.3351 | Between 0 and rank |
| Independent Jv relative error | 6.02e-16 | <=1e-8 |
| Null-direction relative action | 6.55e-17 | <=1e-8 |
| Pair natural-log model RMS difference | 0.2400 | >=0.23 |
| Pair nonlinear training prediction RMS (sigma units) | 0.008587 | <=1 |
| Pair nonlinear heldout prediction RMS (sigma units) | 0.011982 | <=1 |
| Worst alternative training weighted residual RMS | 0.884008 | <=1.8 |
| Worst alternative heldout weighted residual RMS | 1.122220 | <=2.5 |
| Normal equation relative error | 6.71e-16 | <=1e-9 |
| Empirical sampling variance ratio range | 0.938605–1.065351 | 0.90–1.10 |
| Max absolute standardized sampling mean | 0.036253 | <=0.08 |
| Mean centered 95% marginal coverage | 94.8493% | 93.5%–96.5% |
| Mean true-increment coverage | 89.1013% | Diagnostic only |
| Theory mean true-increment coverage | 89.1196% | Diagnostic only |
| Max empirical vs theory truth coverage error | 1.7787 percentage points | <=4 points |

Both alternatives remained within the 10–300 ohm-m bounds. Their
maximum local resistivity ratio (larger over smaller at the same block)
was 3.03749, not a global uniform change; their full-grid log-RMS
difference was 0.24. Relative to the nominal fitted model, their
training prediction RMS differences were 0.03795 and 0.03478 sigma,
and their heldout differences 0.03265 and 0.03112 sigma. The
pairwise differences are small even on the unseen acquisition
configurations. This is an actual nonlinear witness for these
measurements, not an assertion of exact equality or global nullity.

All 144 coordinates had nonzero conditional sampling variance.
The worst active coordinate's true-increment coverage was 11.2793%,
despite mean centered coverage near 95%. Sampling covariance does not
account for regularization bias; publishing its marginal intervals
as geological confidence intervals would be misleading.

Complete local regression: 282 engine tests and 30 subtests passed;
206 worker tests passed. The initial harness-key correction and
comprehensive limit-mapping regression were included in these results.
Remote validation on the new commit is pending.
