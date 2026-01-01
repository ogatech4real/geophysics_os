"""
3D Volume Plotting Utilities.

Generates slice plots and isosurface visualizations for 3D volumes.
"""

import numpy as np
import matplotlib.pyplot as plt
from typing import Dict, Any, List, Optional, Tuple
from .plotter import save_plot_to_bytes


def plot_volume_slice(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
    slice_type: str = "z",
    slice_index: Optional[int] = None,
    slice_value: Optional[float] = None,
    title: str = "3D Volume Slice",
    cbar_label: str = "Value",
    colormap: str = "viridis",
) -> Tuple[plt.Figure, bytes]:
    """Plot a 2D slice through a 3D volume.
    
    Args:
        volume_data: 3D array (nz, ny, nx)
        x_coords: X coordinates (1D array, length nx)
        y_coords: Y coordinates (1D array, length ny)
        z_coords: Z coordinates (1D array, length nz)
        slice_type: "x", "y", or "z" (which axis to slice)
        slice_index: Index along slice axis (if None, uses middle)
        slice_value: Value along slice axis (alternative to slice_index)
        title: Plot title
        cbar_label: Colorbar label
        colormap: Matplotlib colormap name
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    nz, ny, nx = volume_data.shape
    
    # Determine slice
    if slice_type == "z":
        # Horizontal slice (constant depth)
        if slice_index is None:
            if slice_value is not None:
                # Find closest z coordinate
                slice_index = np.argmin(np.abs(z_coords - slice_value))
            else:
                slice_index = nz // 2  # Middle slice
        
        slice_data = volume_data[slice_index, :, :]  # (ny, nx)
        X, Y = np.meshgrid(x_coords, y_coords)
        xlabel, ylabel = "X (m)", "Y (m)"
        slice_depth = z_coords[slice_index]
        title_full = f"{title} - Z = {slice_depth:.2f} m"
        
    elif slice_type == "y":
        # Y-normal slice (constant y)
        if slice_index is None:
            if slice_value is not None:
                slice_index = np.argmin(np.abs(y_coords - slice_value))
            else:
                slice_index = ny // 2
        
        slice_data = volume_data[:, slice_index, :]  # (nz, nx)
        X, Z = np.meshgrid(x_coords, z_coords)
        xlabel, ylabel = "X (m)", "Z (m)"
        slice_y = y_coords[slice_index]
        title_full = f"{title} - Y = {slice_y:.2f} m"
        
    elif slice_type == "x":
        # X-normal slice (constant x)
        if slice_index is None:
            if slice_value is not None:
                slice_index = np.argmin(np.abs(x_coords - slice_value))
            else:
                slice_index = nx // 2
        
        slice_data = volume_data[:, :, slice_index]  # (nz, ny)
        Y, Z = np.meshgrid(y_coords, z_coords)
        xlabel, ylabel = "Y (m)", "Z (m)"
        slice_x = x_coords[slice_index]
        title_full = f"{title} - X = {slice_x:.2f} m"
        
    else:
        raise ValueError(f"Invalid slice_type: {slice_type}. Must be 'x', 'y', or 'z'")
    
    # Plot
    fig, ax = plt.subplots(figsize=(12, 10))
    
    im = ax.contourf(X, Y if slice_type == "z" else Z, slice_data, levels=50, cmap=colormap)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label(cbar_label)
    
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title_full)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3, linestyle="--")
    
    if slice_type != "z":
        ax.invert_yaxis()  # Depth increases downward
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_volume_slices_grid(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
    n_slices: int = 3,
    slice_type: str = "z",
    title: str = "3D Volume Slices",
    cbar_label: str = "Value",
    colormap: str = "viridis",
) -> Tuple[plt.Figure, bytes]:
    """Plot multiple slices in a grid layout.
    
    Args:
        volume_data: 3D array (nz, ny, nx)
        x_coords: X coordinates
        y_coords: Y coordinates
        z_coords: Z coordinates
        n_slices: Number of slices to plot
        slice_type: "x", "y", or "z"
        title: Plot title
        cbar_label: Colorbar label
        colormap: Matplotlib colormap name
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    nz, ny, nx = volume_data.shape
    
    # Determine slice axis
    if slice_type == "z":
        n_total = nz
    elif slice_type == "y":
        n_total = ny
    elif slice_type == "x":
        n_total = nx
    else:
        raise ValueError(f"Invalid slice_type: {slice_type}")
    
    # Select slice indices
    slice_indices = np.linspace(0, n_total - 1, n_slices, dtype=int)
    
    # Create subplots
    fig, axes = plt.subplots(1, n_slices, figsize=(6 * n_slices, 6))
    if n_slices == 1:
        axes = [axes]
    
    for i, slice_idx in enumerate(slice_indices):
        ax = axes[i]
        
        # Get slice data
        if slice_type == "z":
            slice_data = volume_data[slice_idx, :, :]
            X, Y = np.meshgrid(x_coords, y_coords)
            xlabel, ylabel = "X (m)", "Y (m)"
            slice_value = z_coords[slice_idx]
            subplot_title = f"Z = {slice_value:.2f} m"
        elif slice_type == "y":
            slice_data = volume_data[:, slice_idx, :]
            X, Z = np.meshgrid(x_coords, z_coords)
            xlabel, ylabel = "X (m)", "Z (m)"
            slice_value = y_coords[slice_idx]
            subplot_title = f"Y = {slice_value:.2f} m"
        else:  # x
            slice_data = volume_data[:, :, slice_idx]
            Y, Z = np.meshgrid(y_coords, z_coords)
            xlabel, ylabel = "Y (m)", "Z (m)"
            slice_value = x_coords[slice_idx]
            subplot_title = f"X = {slice_value:.2f} m"
        
        im = ax.contourf(X, Y if slice_type == "z" else Z, slice_data, levels=50, cmap=colormap)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.set_title(subplot_title)
        ax.set_aspect("equal")
        ax.grid(True, alpha=0.3, linestyle="--")
        
        if slice_type != "z":
            ax.invert_yaxis()
    
    # Add colorbar
    plt.colorbar(im, ax=axes, label=cbar_label)
    
    fig.suptitle(title, fontsize=14, fontweight="bold")
    plt.tight_layout()
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes

