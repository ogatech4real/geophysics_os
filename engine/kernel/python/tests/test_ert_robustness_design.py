"""Fast design/identity tests; isolated numerical qualification runs in CI."""

import numpy as np
import pytest

from benchmarks import r09c3b1_robustness as b
from geophos_engine.ert_simpeg_inversion import BlockMap


def test_frozen_geometry_has_no_signed_or_reciprocal_leakage():
    b.validate_design()
    assert len(b.TRAIN) < b.CONFIG.block_nx*b.CONFIG.block_nz
    assert set(map(b.reciprocal_class,b.TRAIN)).isdisjoint(map(b.reciprocal_class,b.HOLDOUT))
    assert all(len(set(row))==4 for row in b.TRAIN+b.HOLDOUT)


def test_overlap_rejected(monkeypatch):
    monkeypatch.setattr(b,"HOLDOUT",[b.TRAIN[0],*b.HOLDOUT])
    with pytest.raises(ValueError,match="overlapping"):
        b.validate_design()


def test_synthetic_truths_are_different_and_sign_contrast_is_correct():
    for kind in b.TRUTHS:
        truth=b.truth_grid(kind,b.TRUTH_MESH)
        z=b.TRUTH_MESH.nz//b.CONFIG.block_nz
        x=b.TRUTH_MESH.nx//b.CONFIG.block_nx
        blocks=np.log(truth).reshape(b.CONFIG.block_nz,z,b.CONFIG.block_nx,x).mean(axis=(1,3))
        assert b.target_contrast(kind,blocks)>0.1
        assert truth.shape==(b.TRUTH_MESH.nz,b.TRUTH_MESH.nx)
    assert not np.array_equal(b.truth_grid("conductive_body",b.TRUTH_MESH),
                              b.truth_grid("resistive_body",b.TRUTH_MESH))


def test_single_factor_variants_reuse_same_noise_and_package_when_appropriate():
    base=b.CASE_PLAN[0]
    variants=b.CASE_PLAN[3:]
    for variant in variants:
        assert sum(x!=y for x,y in zip(base[1:],variant[1:]))==1
    noiseless=np.linspace(-.2,2,len(b.TRAIN))
    _,kind,frac,seed,*_=base
    blob,obs,std=b.data_pair(kind,frac,seed,noiseless,b.TRAIN,"train")
    assert b.data_pair(kind,frac,seed,noiseless,b.TRAIN,"train")[0]==blob
    high_blob,high_obs,high_std=b.data_pair(kind,.08,seed,noiseless,b.TRAIN,"train")
    assert high_blob!=blob
    np.testing.assert_allclose((obs-noiseless)/std,(high_obs-noiseless)/high_std,atol=1e-13)
    assert b.data_pair(kind,frac,seed,noiseless,b.TRAIN,"heldout")[0]!=blob


def test_mesh_screen_keeps_physical_block_model_identical():
    model=np.arange(b.CONFIG.block_nz*b.CONFIG.block_nx).reshape(b.CONFIG.shape)+10.
    coarse=BlockMap(b.MESH,b.CONFIG).expand(model)
    fine=BlockMap(b.TRUTH_MESH,b.CONFIG).expand(model)
    np.testing.assert_array_equal(fine[::2,::2],coarse)
    assert b.MESH.cell_size_m==2*b.TRUTH_MESH.cell_size_m
    assert b.MESH.x_min_m==b.TRUTH_MESH.x_min_m
    assert b.MESH.nx*b.MESH.cell_size_m==b.TRUTH_MESH.nx*b.TRUTH_MESH.cell_size_m
