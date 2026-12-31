# R09C.1A — Explicit ERT observation admission and weighting

**Parent:** R09C.0B2A, commit 2f2981dfcf287fa8b5056563c8a79f37681760c1.

## Purpose and boundaries

Verified raw bytes, a successful QC publication and a successful analytical
solver spike are necessary but not sufficient for scientifically defensible
inversion. This gate defines an explicit observation interface that avoids
implicit electrode coordinates, inferred units, silently repaired polarity,
invented uncertainty, and loss of precision. The service remains QC-only.
The existing CSV/Excel ingestion, immutable revisions and leased publication
are preserved; legacy QC summaries and artifact metadata explicitly indicate
that scientific observation admission and field inversion are not qualified.

The new engine module is an offline solver-facing validator and numerical
mapping contract, **not** a new upload format registered with the web
application. It does not certify existing data, enable inversion, infer
acquisition metadata or change hosted database state. A later gate must
register/admit the explicit observed-data format and pin qualified bytes
and their provenance; the solver must consume that exact revision.

## Input contract

UTF-8 JSON, schema `ert-observations/v1`, with no unknown or duplicate keys.
The first supported model is 2.5D DC ERT (point-electrode response with a
2D resistivity cross-section), flat surface z=0, x horizontal in metres and
z elevation positive up. No IP, buried/topographic, remote/pole or 3D arrays.
Positive apparent resistivity only in this initial qualification domain;
negative field data may still be retained and examined by legacy QC but
cannot be admitted into this bounded scientific contract.

Example for the homogeneous 100 ohm-m Wenner array at 5 m spacing:

```json
{
  "schema_version": "ert-observations/v1",
  "method": "ert",
  "geometry": {
    "dimension": "2.5d",
    "axis_convention": "x_horizontal_z_elevation_positive_up",
    "coordinate_unit": "m",
    "electrodes": [
      {"id": 70, "x_m": 0, "z_m": 0},
      {"id": 10, "x_m": 5, "z_m": 0},
      {"id": 90, "x_m": 10, "z_m": 0},
      {"id": 30, "x_m": 15, "z_m": 0}
    ]
  },
  "measurement_kind": "apparent_resistivity",
  "measurement_unit": "ohm_m",
  "observations": [
    {"id": 20, "a": 70, "b": 30, "m": 10, "n": 90,
     "value": 100, "standard_deviation": 2}
  ]
}
```

A document has a single explicitly declared measurement representation:
signed transfer resistance in ohms or apparent resistivity in ohm metres.
The standard deviation is a finite positive absolute one-sigma uncertainty
in the same units as the measured value. The contract does not estimate
uncertainties from the data; supplied uncertainty provenance and adequacy
remain separate field-science requirements. No correlations are modeled
here (diagonal data weighting). All four electrode identifiers must be
distinct and known; observation IDs are unique, repeated ABMN measurements
with distinct observation IDs are retained. Exact non-negative integer IDs
(up to the JSON safe-integer limit) may be nonsequential. Input row order and
ABMN polarity are preserved. No implicit electrode spacing or indexing.

## Physics and objective convention

For a flat homogeneous half-space with four finite surface electrodes:

- g = 1/r_AM - 1/r_AN - 1/r_BM + 1/r_BN
- K = 2 pi / g (metres), signed according to ABMN order.
- R = (V_M - V_N)/I_AB (ohms); rho_a = K R (ohm metres).
- sigma_rho = abs(K) sigma_R; sigma_R = sigma_rho / abs(K).
- Solver-facing observation d is signed R; whitening weight W_ii = 1/sigma_R
  (not 1/sigma_R squared). Residual is W(d_pred - d_obs) in measurement order.

These relations transform apparent resistivity and resistance representations;
they do not assert that a heterogeneous subsurface has the value rho_a.
A sign mismatch yielding nonpositive apparent resistivity is rejected, not
repaired by abs(), shifting or clipping. A relative cancellation guard
(abs(g) <= 1e-12 sum(abs(terms))) rejects geometrically unresolved factors
in binary64, not a physical resolution/sensitivity threshold. The
implementation rejects nonfinite, underflowed or overflowed derived quantities.
Geometry and observation counts and byte admission are bounded for offline
validation. Explicit errors rather than default values are mandatory.

Deterministic JSON serialization retains the declared representation,
ordered electrode/observation arrays and full binary64 precision. It is
not the legacy six-decimal QC canonicalization. A successful structural
validation is a necessary contract check, not confirmation of survey
accuracy, independent noise, mesh resolution or inversion validity.

## Validation

New engine analytical tests check:

- Wenner and dipole-dipole factors, signed polarity and reciprocity.
- Both input representations, per-row sigma transformation and whitening.
- Exact ABMN/observation order, repeat measurements, nonsequential IDs.
- Reproducible JSON round trip and very small positive standard deviations.
- Rejection of missing sigma, ambiguous units/method/geometry, invalid IDs,
  coincident electrodes, degenerate geometry, invalid signed data, malformed
  JSON, duplicate keys/nonfinite numerics and mismatched predictions.
- Existing worker and live integration tests require QC publications to
  expose `qc_only` with both qualification flags false.

## Gates remaining

1. **R09C.1B:** explicit input admission and immutable qualified observation
   revision integration; uncertainty provenance and acquisition data mapping.
2. **R09C.2:** production candidate forward adapter, independent analytical
   and mesh-convergence validation, mapping and unit/sign equivalence.
3. **R09C.3:** positive/log model parameters, verified derivative/adjoint,
   weighted objective, regularization, stopping and residual recomputation,
   independent noisy synthetic recovery and resolution/coverage diagnostics.
4. **R09C.4:** documented real measured-data qualification; versioned
   reproducible publication and scientifically honest UI.

The outline is provisional; pass each gate on its own evidence and retain
inversion fail-closed until qualification. No hosted database migrations are
needed for R09C.1A.

R09C.1A was validated on `42bc653ac6b43dab47b15dd46ed0aed435910bb9`
(GitHub Actions run 52999052113). See
[R09C.1B immutable native admission](R09C1B_immutable_observation_admission.md)
for the explicit envelope, acquisition declarations and integration gate.
