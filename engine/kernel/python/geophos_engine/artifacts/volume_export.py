"""
3D Volume Export Utilities.

Exports 3D voxel models to VTK (.vtr), HDF5 (.h5), and NPZ (.npz) formats.
Includes axis conventions and CRS metadata.
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple
import io
import json


def export_vtk_vtr(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
    field_name: str = "density",
    axis_convention: Optional[Dict[str, Any]] = None,
    crs: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Export 3D volume to VTK RectilinearGrid (.vtr) format.
    
    Args:
        volume_data: 3D array (nz, ny, nx) - z-fastest, then y, then x
        x_coords: X coordinates (1D array, length nx)
        y_coords: Y coordinates (1D array, length ny)
        z_coords: Z coordinates (1D array, length nz)
        field_name: Name of the field (e.g., "density", "susceptibility")
        axis_convention: Axis convention metadata
        crs: Coordinate reference system metadata
        
    Returns:
        VTK .vtr file as bytes
    """
    nz, ny, nx = volume_data.shape
    
    # Default axis convention
    if axis_convention is None:
        axis_convention = {
            "x": "east-positive",
            "y": "north-positive",
            "z": "down-positive",
            "array_order": "(z, y, x)",
            "units": "m",
        }
    
    # Build VTK XML
    vtk_xml = f"""<?xml version="1.0"?>
<VTKFile type="RectilinearGrid" version="1.0" byte_order="LittleEndian">
  <RectilinearGrid WholeExtent="0 {nx-1} 0 {ny-1} 0 {nz-1}">
    <Piece Extent="0 {nx-1} 0 {ny-1} 0 {nz-1}">
      <Coordinates>
        <DataArray type="Float64" NumberOfComponents="1" format="ascii">
"""
    
    # X coordinates
    for x in x_coords:
        vtk_xml += f"          {x:.6e}\n"
    
    vtk_xml += """        </DataArray>
        <DataArray type="Float64" NumberOfComponents="1" format="ascii">
"""
    
    # Y coordinates
    for y in y_coords:
        vtk_xml += f"          {y:.6e}\n"
    
    vtk_xml += """        </DataArray>
        <DataArray type="Float64" NumberOfComponents="1" format="ascii">
"""
    
    # Z coordinates
    for z in z_coords:
        vtk_xml += f"          {z:.6e}\n"
    
    vtk_xml += f"""        </DataArray>
      </Coordinates>
      <PointData Scalars="{field_name}">
        <DataArray type="Float64" Name="{field_name}" format="ascii">
"""
    
    # Volume data (flattened in VTK order: x-fastest, then y, then z)
    # VTK uses (x, y, z) order, but our data is (z, y, x)
    # Need to transpose and flatten
    vtk_data = np.transpose(volume_data, (2, 1, 0))  # (nx, ny, nz)
    for val in vtk_data.flatten():
        vtk_xml += f"          {val:.6e}\n"
    
    vtk_xml += f"""        </DataArray>
      </PointData>
    </Piece>
  </RectilinearGrid>
  <FieldData>
    <DataArray type="String" Name="axis_convention" format="ascii">
      {json.dumps(axis_convention)}
    </DataArray>
"""
    
    if crs:
        vtk_xml += f"""    <DataArray type="String" Name="crs" format="ascii">
      {json.dumps(crs)}
    </DataArray>
"""
    
    vtk_xml += """  </FieldData>
</VTKFile>
"""
    
    return vtk_xml.encode("utf-8")


def export_hdf5(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
    field_name: str = "density",
    axis_convention: Optional[Dict[str, Any]] = None,
    crs: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Export 3D volume to HDF5 format.
    
    Note: This creates a simple HDF5-like structure. For full HDF5 support,
    use h5py library (not included in MVP to avoid dependencies).
    
    Args:
        volume_data: 3D array (nz, ny, nx)
        x_coords: X coordinates
        y_coords: Y coordinates
        z_coords: Z coordinates
        field_name: Name of the field
        axis_convention: Axis convention metadata
        crs: CRS metadata
        
    Returns:
        HDF5-like structure as JSON (for MVP, full HDF5 requires h5py)
    """
    # For MVP: return JSON representation
    # Full implementation would use h5py
    hdf5_structure = {
        "data": {
            field_name: volume_data.tolist(),
            "x_coords": x_coords.tolist(),
            "y_coords": y_coords.tolist(),
            "z_coords": z_coords.tolist(),
        },
        "metadata": {
            "axis_convention": axis_convention or {
                "x": "east-positive",
                "y": "north-positive",
                "z": "down-positive",
                "array_order": "(z, y, x)",
                "units": "m",
            },
            "crs": crs,
            "shape": volume_data.shape,
        },
    }
    
    return json.dumps(hdf5_structure, indent=2).encode("utf-8")


def export_npz(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
    field_name: str = "density",
    axis_convention: Optional[Dict[str, Any]] = None,
    crs: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Export 3D volume to NumPy NPZ format.
    
    Args:
        volume_data: 3D array (nz, ny, nx)
        x_coords: X coordinates
        y_coords: Y coordinates
        z_coords: Z coordinates
        field_name: Name of the field
        axis_convention: Axis convention metadata
        crs: CRS metadata
        
    Returns:
        NPZ file as bytes
    """
    # Create in-memory NPZ
    buffer = io.BytesIO()
    
    # Default axis convention
    if axis_convention is None:
        axis_convention = {
            "x": "east-positive",
            "y": "north-positive",
            "z": "down-positive",
            "array_order": "(z, y, x)",
            "units": "m",
        }
    
    # Save arrays
    np.savez_compressed(
        buffer,
        **{
            field_name: volume_data,
            "x_coords": x_coords,
            "y_coords": y_coords,
            "z_coords": z_coords,
            "axis_convention": json.dumps(axis_convention).encode("utf-8"),
            "crs": json.dumps(crs).encode("utf-8") if crs else b"",
        }
    )
    
    buffer.seek(0)
    return buffer.read()


def get_default_axis_convention() -> Dict[str, Any]:
    """Get default axis convention for 3D volumes."""
    return {
        "x": "east-positive",
        "y": "north-positive",
        "z": "down-positive",
        "array_order": "(z, y, x)",
        "units": "m",
    }

