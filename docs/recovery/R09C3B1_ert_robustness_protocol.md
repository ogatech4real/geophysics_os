# R09C.3B1 — ERT synthetic robustness and assumption sensitivity

## Starting point and decision boundary

R09C.3A was independently accepted at
`b00851b812ba8f6e2e716b35e4939b1f59fc270c`, GitHub Actions run
`53042569548`, with all four jobs successful. The bounded, regularized
inverse solver remains an offline, declared-synthetic candidate.

This stage examines transfer across more than one subsurface model and
controlled perturbations of a fixed problem. It does not add production
dependencies, change the inversion algorithm, run field data, enable a
workflow, change the hosted database, or qualify uncertainty intervals.

## Frozen numerical design

Three truth models are generated on a 0.25 m fine mesh, with wider padding
than the 0.5 m inverse forward mesh. The common core extent is 24 m x 6 m
(x=-4 to 20 m). The electrode line spans x=0 to 16 m; the inversion grid
has 24 x 6 equal 1 m blocks (144 parameters). Both grids use the same
SimPEG physics backend, so this is a discretization comparison rather
than verification by a different physical solver.

- Conductive body: 30 ohm-m inclusion in 80 ohm-m background, x in [5,11) m,
  depth in [0.75,3) m.
- Resistive body: same geometry, 180 ohm-m in 80 ohm-m background.
- Conductive layer: 90 ohm-m above 2 m depth, 40 ohm-m below.

The fixed training survey uses multiple Wenner and dipole-dipole spacings
with alternating signed polarities. The independent held-out survey uses
half-metre-offset configurations; signed and reciprocal groups cannot
overlap. Its noise seed differs from the training seed. The optimizer
receives only the training package, initial and reference models,
regularization and mesh; no heldout data or truth model is passed to it.
This is held-out prediction for the same synthetic geology, not validation
on a different site. There are more model parameters than training rows.

Nominal noise is independent Gaussian, with declared standard deviation
0.03*abs(noiseless signed transfer resistance) + 0.005 ohm.
A fixed seed per truth is declared in the benchmark. The high-noise case
changes the fraction to 0.08 while retaining the standardized noise draw,
so the experiment isolates amplitude, not a second random realization.
No outlier or correlated-error robustness is claimed.

The nominal start is 110 ohm-m, reference 100 ohm-m, bounds 10–300 ohm-m,
smallness 0.3 and horizontal/vertical first-difference weights 6.
The optimizer uses a strict budget of 100 accepted iterations and 150
objective evaluations; projected-gradient tolerance 0.08, relative
objective tolerance 5e-5. All alternatives alter one factor only.

| Case | Change from nominal |
|---|---|
| Conductive nominal | None |
| Resistive nominal | Distinct resistive truth |
| Layered nominal | Distinct conductive-layer truth |
| Conductive high noise | 8% fraction, same standardized noise |
| Conductive alternative initial | 45 ohm-m start only |
| Conductive alternative reference | 45 ohm-m reference only |
| Conductive stronger regularization | All three penalty weights multiplied by 4 |

The initial/reference/regularization comparisons use identical training
and holdout bytes. The benchmark additionally checks this identity and
records the RMS difference between the two final block-log models.
Such differences are assumption sensitivity, not a posterior or a
confidence interval.

## Acceptance criteria and separate mesh screen

Test all cases for finite, bounded, monotonically accepted objectives,
successful optimizer convergence, preserved training row identity,
and recomputed weighted training RMS agreement. Predicted heldout
resistances are compared to individually declared standard deviations.

The prospective acceptance limits are train RMS <=1.8, heldout RMS <=2.5,
train and heldout RMS ratios relative to the respective initial model <=0.65,
accepted objective increase <=1e-8 and log-bound violation <=1e-12.
Nominal cases additionally require block log-RMSE <=0.95 of initial and
the correct broad target/flank or upper/lower layer mean log-contrast
>=0.10. These are limited synthetic criteria, not uncertainty calibration.
For the alternative assumptions, the recovered-model change is reported
rather than demanding identical geological models.

The same recovered physical block model is evaluated on a distinct 0.25 m
mesh with enlarged padding without re-fitting. The independent mesh screen
compares the coarse vs fine signed heldout predictions, in units of the
declared observational standard deviations, with RMS <=1 as its screen.
A failure is a scientific warning: it blocks any mesh-independent claim
but is not conflated with the separate inversion/predictive robustness gate.
Both statuses remain in the report. No post-hoc threshold changes.

## Reproduction

In the pinned Python 3.12 numerical environment, from
`engine/kernel/python`:

```bash
python -m benchmarks.r09c3b1_robustness > simpeg-robustness.json
```

The report includes actual signed observation packages and hashes,
truth grids, exact mesh/configuration, fit provenance, model arrays,
residuals, holdout predictions, per-case gate checks, optimizer histories,
and comparisons. A dedicated CI job retains complete evidence and the
resolved candidate dependency versions. The numerical gate returns nonzero
if any predictive/optimization check fails; the independent mesh screen
is retained even when predictive checks succeed.

## Remaining scientific work

An underdetermined finite survey cannot uniquely identify the 144 block
parameters. A set of good fits does not prove geological accuracy.
R09C.3B2 must quantify local data-null directions and practical model
non-uniqueness, extend repeated noise/uncertainty evaluation, and explicitly
separate prior sensitivity from calibrated uncertainty coverage. Subsequent
gates should test mesh convergence and model inadequacy, realistic
uncertainty and heavy-tailed/correlated errors, and independently
referenced field datasets before any operational inversion is enabled.

No result in R09C.3B1 qualifies field inversion or calibrated uncertainty.

## Local numerical evidence (1 January 2027)

Pinned Python 3.12 SimPEG candidate; 59 training and 13 heldout
observations, 144 parameters, 1,386 coarse and 3,944 fine full mesh
cells. The run passed all 69 per-case checks and the input-identity
gate; all seven independent mesh screens also passed. Runtime was
325.71 seconds on the local QA environment.

| Case | Train weighted RMS | Heldout weighted RMS | Coarse/fine weighted RMS | Log-model RMSE ratio | Iterations / evaluations |
|---|---:|---:|---:|---:|---:|
| Conductive nominal | 0.885 | 1.122 | 0.450 | 0.341 | 62 / 70 |
| Resistive nominal | 0.904 | 0.758 | 0.329 | 0.646 | 76 / 83 |
| Layered nominal | 0.776 | 1.223 | 0.466 | 0.351 | 73 / 80 |
| Conductive high noise | 0.878 | 0.935 | 0.169 | 0.467 | 36 / 43 |
| Conductive alternative initial | 0.886 | 1.120 | 0.450 | 0.301 | 64 / 69 |
| Conductive alternative reference | 0.896 | 1.090 | 0.444 | 0.338 | 68 / 76 |
| Conductive stronger regularization | 1.083 | 1.116 | 0.416 | 0.447 | 46 / 52 |

The nominal conductive, resistive and layered cases all recovered the
correct broad contrast sign (mean log contrasts 0.874, 0.699 and 0.404)
and improved model log-RMSE relative to their respective starting models.
For identical input bytes, alteration of the initial model, reference
and regularization yielded block-log model RMS differences of 0.0172,
0.0578 and 0.0864 from the nominal conductive result, respectively,
while heldout weighted RMS remained approximately 1.09–1.12.
The 8% noise case yielded a difference of 0.1015, relative to the
nominal model, but its observations and declared weights differ.
A smaller weighted RMS under larger uncertainty does not establish
better absolute accuracy or improved geological recovery.

The mesh screen compared each selected solution on two cell sizes and
padding extents. Its pass establishes consistency at this declared
noise scale for these seven examples, not numerical convergence under
arbitrary geometry. The smallest model error ratios are relative to
the case-specific starts, not an absolute accuracy ranking.

Local complete regression: 263 engine tests and 30 subtests passed;
206 worker tests passed. Full numerical evidence is retained as an
independent CI artifact on each run. The local result is not a substitute
for the pending remote execution on the new commit.

R09C.3B2 continues the offline assessment with a full-SVD data-nullspace
witness, nonlinear verification of contrasting models, and conditional
linearized Gaussian sampling diagnostics. See
[R09C3B2_ert_nonuniqueness_and_sampling.md](R09C3B2_ert_nonuniqueness_and_sampling.md).
The resulting conditional intervals must not be published as field
uncertainty.
