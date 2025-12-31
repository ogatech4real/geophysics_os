"""Tests for forward model registry."""

import sys
from pathlib import Path
import pytest

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine import (
    get_forward_model,
    list_forward_models,
    register_forward_model,
)
from geophos_engine.forward.ert_2d import ERT2DForwardModel


def test_list_forward_models():
    """Test listing forward models."""
    models = list_forward_models()
    assert len(models) > 0
    assert all(":" in key for key in models)  # Format: method:name:version


def test_list_forward_models_by_method():
    """Test listing models filtered by method."""
    ert_models = list_forward_models(method="ert")
    assert len(ert_models) > 0
    assert all(key.startswith("ert:") for key in ert_models)


def test_get_forward_model():
    """Test getting forward model by key."""
    models = list_forward_models()
    if models:
        model = get_forward_model(models[0])
        assert model is not None
        assert hasattr(model, "simulate")


def test_get_forward_model_not_found():
    """Test getting non-existent model."""
    model = get_forward_model("nonexistent:model:1.0.0")
    assert model is None


def test_model_identity():
    """Test model identity structure."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    if model:
        identity = model.get_identity()
        assert identity.method == "ert"
        assert identity.model_name == "ert_2d_fdm"
        assert identity.model_version == "1.0.0"


def test_registry_deterministic_ordering():
    """Test that registry returns models in deterministic order."""
    models1 = list_forward_models()
    models2 = list_forward_models()
    assert models1 == models2  # Should be identical (sorted)

