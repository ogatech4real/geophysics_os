"""
Input/output validation for forward models.
"""

from typing import Dict, Any, List
import numpy as np


def validate_forward_inputs(inputs: Dict[str, Any], required_fields: List[str]) -> None:
    """Validate forward model inputs.
    
    Args:
        inputs: Input dictionary
        required_fields: List of required field names
        
    Raises:
        ValueError: If validation fails
    """
    missing = [field for field in required_fields if field not in inputs]
    if missing:
        raise ValueError(f"Missing required fields: {missing}")


def validate_geometry(geometry: Dict[str, Any], method: str) -> None:
    """Validate survey geometry for a method.
    
    Args:
        geometry: Geometry dictionary
        method: Geophysical method
        
    Raises:
        ValueError: If validation fails
    """
    if method == "ert":
        required = ["electrodes"]
        validate_forward_inputs(geometry, required)
        electrodes = geometry["electrodes"]
        if not isinstance(electrodes, (list, np.ndarray)):
            raise ValueError("Electrodes must be a list or array")
        if len(electrodes) < 4:
            raise ValueError("At least 4 electrodes required for ERT")
    
    elif method == "seismic":
        required = ["sources", "receivers"]
        validate_forward_inputs(geometry, required)
    
    elif method in ["magnetics", "gravity"]:
        required = ["stations"]
        validate_forward_inputs(geometry, required)


def validate_subsurface(subsurface: Dict[str, Any], method: str) -> None:
    """Validate subsurface model for a method.
    
    Args:
        subsurface: Subsurface model dictionary
        method: Geophysical method
        
    Raises:
        ValueError: If validation fails
    """
    if method == "ert":
        if "resistivity" not in subsurface:
            raise ValueError("ERT requires resistivity model")
        rho = subsurface["resistivity"]
        if isinstance(rho, (list, np.ndarray)):
            if np.any(np.array(rho) <= 0):
                raise ValueError("Resistivity must be positive")
    
    elif method == "seismic":
        if "velocity" not in subsurface:
            raise ValueError("Seismic requires velocity model")
    
    elif method in ["magnetics", "gravity"]:
        if "density" not in subsurface and "susceptibility" not in subsurface:
            raise ValueError(f"{method} requires density or susceptibility model")


def validate_outputs(outputs: Dict[str, Any]) -> None:
    """Validate forward model outputs.
    
    Args:
        outputs: Output dictionary
        
    Raises:
        ValueError: If validation fails
    """
    if "predicted" not in outputs:
        raise ValueError("Outputs must include 'predicted'")
    
    predicted = outputs["predicted"]
    if not isinstance(predicted, dict):
        raise ValueError("'predicted' must be a dictionary")
    
    # Check for finite values
    for key, value in predicted.items():
        if isinstance(value, (list, np.ndarray)):
            arr = np.array(value)
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"Non-finite values in predicted['{key}']")

