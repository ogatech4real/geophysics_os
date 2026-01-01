"""
Central plotting functions.

Supports saving PNG (required) and PDF (optional).
Produces deterministic outputs as much as practical.
"""

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
import io
import hashlib


def save_plot_to_bytes(
    fig,
    format: str = "png",
    dpi: int = 150,
) -> bytes:
    """Save matplotlib figure to bytes.
    
    Args:
        fig: Matplotlib figure
        format: Output format ("png" or "pdf")
        dpi: Resolution for PNG (default 150 for publication quality)
        
    Returns:
        Plot bytes
    """
    buf = io.BytesIO()
    
    if format == "png":
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    elif format == "pdf":
        fig.savefig(buf, format="pdf", bbox_inches="tight", facecolor="white")
    else:
        raise ValueError(f"Unsupported format: {format}")
    
    buf.seek(0)
    return buf.read()


def plot_pseudosection(
    measurements: List[Dict[str, Any]],
    title: str = "Apparent Resistivity Pseudosection",
) -> Tuple[plt.Figure, bytes]:
    """Plot ERT pseudosection.
    
    Args:
        measurements: List of measurement dictionaries
        title: Plot title
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    # Extract electrode positions and resistivities
    positions = []
    resistivities = []
    
    for m in measurements:
        electrodes = m.get("electrodes", {})
        a = electrodes.get("a", 0)
        b = electrodes.get("b", 0)
        m_pos = electrodes.get("m", 0)
        n_pos = electrodes.get("n", 0)
        
        # Compute midpoint and half-spacing
        midpoint = (a + b + m_pos + n_pos) / 4.0
        spacing = abs(max(a, b, m_pos, n_pos) - min(a, b, m_pos, n_pos))
        
        positions.append(midpoint)
        resistivities.append(m.get("apparent_resistivity", 0.0))
    
    fig, ax = plt.subplots(figsize=(10, 8))
    
    if positions and resistivities:
        scatter = ax.scatter(
            positions,
            [i for i in range(len(positions))],
            c=resistivities,
            cmap="viridis",
            s=50,
            alpha=0.7,
        )
        plt.colorbar(scatter, ax=ax, label="Apparent Resistivity (Ω·m)")
    
    ax.set_xlabel("Electrode Position")
    ax.set_ylabel("Measurement Index")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes


def plot_section(
    model: np.ndarray,
    x_coords: np.ndarray,
    z_coords: np.ndarray,
    title: str = "Resistivity Section",
    units: str = "Ω·m",
    colormap: str = "viridis",
    log_scale: bool = True,
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D resistivity section (or other 2D model).
    
    Args:
        model: 2D array of model values (shape: [nz, nx])
        x_coords: X coordinates (1D array, length nx)
        z_coords: Z coordinates (1D array, length nz)
        title: Plot title
        units: Units for colorbar label
        colormap: Matplotlib colormap name
        log_scale: Whether to use log scale for colorbar
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Ensure model is 2D
    if model.ndim != 2:
        raise ValueError(f"Model must be 2D array, got shape {model.shape}")
    
    # Create meshgrid for plotting
    X, Z = np.meshgrid(x_coords, z_coords)
    
    # Plot
    if log_scale:
        # Use log scale
        model_plot = np.log10(np.maximum(model, 1e-3))  # Avoid log(0)
        im = ax.contourf(X, Z, model_plot, levels=50, cmap=colormap)
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label(f"log₁₀({units})")
    else:
        im = ax.contourf(X, Z, model, levels=50, cmap=colormap)
        cbar = plt.colorbar(im, ax=ax)
        cbar.set_label(f"{units}")
    
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Depth (m)")
    ax.set_title(title)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3, linestyle="--")
    
    # Invert y-axis for depth (down is positive)
    ax.invert_yaxis()
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_coverage(
    measurements: List[Dict[str, Any]],
    title: str = "Measurement Coverage",
) -> Tuple[plt.Figure, bytes]:
    """Plot measurement coverage.
    
    Args:
        measurements: List of measurement dictionaries
        title: Plot title
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    # Extract all electrode positions
    all_electrodes = set()
    for m in measurements:
        electrodes = m.get("electrodes", {})
        all_electrodes.add(electrodes.get("a", 0))
        all_electrodes.add(electrodes.get("b", 0))
        all_electrodes.add(electrodes.get("m", 0))
        all_electrodes.add(electrodes.get("n", 0))
    
    electrode_list = sorted(all_electrodes)
    usage_count = {e: 0 for e in electrode_list}
    
    for m in measurements:
        electrodes = m.get("electrodes", {})
        for key in ["a", "b", "m", "n"]:
            e = electrodes.get(key, 0)
            if e in usage_count:
                usage_count[e] += 1
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    if electrode_list:
        ax.bar(
            electrode_list,
            [usage_count[e] for e in electrode_list],
            alpha=0.7,
        )
    
    ax.set_xlabel("Electrode Number")
    ax.set_ylabel("Usage Count")
    ax.set_title(title)
    ax.grid(True, alpha=0.3, axis="y")
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes


def plot_histogram(
    values: List[float],
    title: str = "Histogram",
    xlabel: str = "Value",
    bins: int = 50,
) -> Tuple[plt.Figure, bytes]:
    """Plot histogram.
    
    Args:
        values: List of values
        title: Plot title
        xlabel: X-axis label
        bins: Number of bins
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    clean_values = [v for v in values if v is not None and not (isinstance(v, float) and (np.isnan(v) or np.isinf(v)))]
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    if clean_values:
        ax.hist(clean_values, bins=bins, alpha=0.7, edgecolor="black")
    
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Frequency")
    ax.set_title(title)
    ax.grid(True, alpha=0.3, axis="y")
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes


def plot_decay_curve(
    time_points: List[float],
    voltage_values: List[float],
    title: str = "IP Decay Curve",
    xlabel: str = "Time (ms)",
    ylabel: str = "Voltage (mV)",
) -> Tuple[plt.Figure, bytes]:
    """Plot IP decay curve.
    
    Args:
        time_points: Time points in milliseconds
        voltage_values: Voltage values in millivolts
        title: Plot title
        xlabel: X-axis label
        ylabel: Y-axis label
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    # Filter out invalid values
    pairs = [(t, v) for t, v in zip(time_points, voltage_values)
             if (t is not None and v is not None and
                 not (isinstance(t, float) and (np.isnan(t) or np.isinf(t))) and
                 not (isinstance(v, float) and (np.isnan(v) or np.isinf(v))) and
                 t >= 0 and v >= 0)]
    
    if not pairs:
        # Create empty plot
        fig, ax = plt.subplots(figsize=(10, 6))
    else:
        t_clean, v_clean = zip(*pairs)
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.semilogy(t_clean, v_clean, 'o-', markersize=4, linewidth=1.5)
        ax.grid(True, alpha=0.3, which="both")
    
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_chargeability_pseudosection(
    measurements: List[Dict[str, Any]],
    title: str = "Chargeability Pseudosection",
) -> Tuple[plt.Figure, bytes]:
    """Plot IP chargeability pseudosection.
    
    Args:
        measurements: List of measurement dictionaries with chargeability
        title: Plot title
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    # Extract electrode positions and chargeabilities
    positions = []
    chargeabilities = []
    
    for m in measurements:
        electrodes = m.get("electrodes", {})
        a = electrodes.get("a", 0)
        b = electrodes.get("b", 0)
        m_pos = electrodes.get("m", 0)
        n_pos = electrodes.get("n", 0)
        
        # Compute midpoint and half-spacing
        midpoint = (a + b + m_pos + n_pos) / 4.0
        spacing = abs(max(a, b, m_pos, n_pos) - min(a, b, m_pos, n_pos))
        
        charge = m.get("chargeability", 0.0)
        if charge > 0:  # Only plot positive chargeability
            positions.append(midpoint)
            chargeabilities.append(charge)
    
    fig, ax = plt.subplots(figsize=(10, 8))
    
    if positions and chargeabilities:
        scatter = ax.scatter(
            positions,
            [i for i in range(len(positions))],
            c=chargeabilities,
            cmap="plasma",
            s=50,
            alpha=0.7,
        )
        plt.colorbar(scatter, ax=ax, label="Chargeability (mV/V)")
    
    ax.set_xlabel("Electrode Position")
    ax.set_ylabel("Measurement Index")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_scatter(
    x: List[float],
    y: List[float],
    title: str = "Scatter Plot",
    xlabel: str = "X",
    ylabel: str = "Y",
) -> Tuple[plt.Figure, bytes]:
    """Plot scatter plot.
    
    Args:
        x: X values
        y: Y values
        title: Plot title
        xlabel: X-axis label
        ylabel: Y-axis label
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    # Filter out invalid values
    pairs = [(xi, yi) for xi, yi in zip(x, y)
             if (xi is not None and yi is not None and
                 not (isinstance(xi, float) and (np.isnan(xi) or np.isinf(xi))) and
                 not (isinstance(yi, float) and (np.isnan(yi) or np.isinf(yi))))]
    
    if not pairs:
        # Create empty plot
        fig, ax = plt.subplots(figsize=(10, 6))
    else:
        x_clean, y_clean = zip(*pairs)
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.scatter(x_clean, y_clean, alpha=0.6, s=20)
    
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes


def plot_seismic_section(
    velocity_model: np.ndarray,
    x_coords: np.ndarray,
    z_coords: np.ndarray,
    title: str = "Seismic Velocity Section (2D)",
    units: str = "m/s",
    colormap: str = "seismic",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D seismic velocity section.
    
    Args:
        velocity_model: 2D array of velocity values (shape: [nz, nx])
        x_coords: X coordinates (1D array, length nx)
        z_coords: Z coordinates (1D array, length nz)
        title: Plot title
        units: Units for colorbar label
        colormap: Matplotlib colormap name
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Ensure model is 2D
    if velocity_model.ndim != 2:
        raise ValueError(f"Velocity model must be 2D array, got shape {velocity_model.shape}")
    
    # Create meshgrid for plotting
    X, Z = np.meshgrid(x_coords, z_coords)
    
    # Plot
    im = ax.contourf(X, Z, velocity_model, levels=50, cmap=colormap)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label(f"Velocity ({units})")
    
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Depth (m)")
    ax.set_title(title)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3, linestyle="--")
    
    # Invert y-axis for depth (down is positive)
    ax.invert_yaxis()
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_ray_coverage(
    sources: List[tuple],
    receivers: List[tuple],
    ray_paths: List[List[tuple]] = None,
    title: str = "Seismic Ray Coverage (2D)",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D seismic ray coverage.
    
    Args:
        sources: List of source positions [(x, z), ...]
        receivers: List of receiver positions [(x, z), ...]
        ray_paths: Optional list of ray paths [[(x, z), ...], ...]
        title: Plot title
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Plot sources
    if sources:
        source_x = [s[0] for s in sources if len(s) >= 2]
        source_z = [s[1] for s in sources if len(s) >= 2]
        ax.scatter(source_x, source_z, c='red', marker='*', s=200, label='Sources', zorder=5)
    
    # Plot receivers
    if receivers:
        receiver_x = [r[0] for r in receivers if len(r) >= 2]
        receiver_z = [r[1] for r in receivers if len(r) >= 2]
        ax.scatter(receiver_x, receiver_z, c='blue', marker='v', s=100, label='Receivers', zorder=5)
    
    # Plot ray paths if provided
    if ray_paths:
        for ray_path in ray_paths:
            if ray_path and len(ray_path) >= 2:
                ray_x = [p[0] for p in ray_path if len(p) >= 2]
                ray_z = [p[1] for p in ray_path if len(p) >= 2]
                if len(ray_x) == len(ray_z) and len(ray_x) >= 2:
                    ax.plot(ray_x, ray_z, 'gray', alpha=0.3, linewidth=0.5, zorder=1)
    
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Depth (m)")
    ax.set_title(title)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)
    ax.legend()
    
    # Invert y-axis for depth (down is positive)
    ax.invert_yaxis()
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_radargram(
    traces: List[List[float]],
    positions: List[float] = None,
    time_axis: List[float] = None,
    title: str = "GPR Radargram (2D)",
    colormap: str = "seismic",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D GPR radargram.
    
    Args:
        traces: List of trace arrays
        positions: X positions for each trace (if None, uses trace index)
        time_axis: Time axis for each trace (if None, uses sample index)
        title: Plot title
        colormap: Matplotlib colormap name
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    if not traces:
        ax.set_title(title)
        png_bytes = save_plot_to_bytes(fig, format="png")
        plt.close(fig)
        return fig, png_bytes
    
    # Prepare data matrix
    max_samples = max(len(t) for t in traces if t) if traces else 0
    if max_samples == 0:
        ax.set_title(title)
        png_bytes = save_plot_to_bytes(fig, format="png")
        plt.close(fig)
        return fig, png_bytes
    
    # Build data matrix
    data_matrix = []
    for trace in traces:
        if trace:
            clean_trace = [v if v is not None else 0.0 for v in trace]
            # Pad or truncate to max_samples
            if len(clean_trace) < max_samples:
                clean_trace.extend([0.0] * (max_samples - len(clean_trace)))
            else:
                clean_trace = clean_trace[:max_samples]
            data_matrix.append(clean_trace)
        else:
            data_matrix.append([0.0] * max_samples)
    
    data_array = np.array(data_matrix)
    
    # Create position and time axes
    if positions is None:
        positions = np.arange(len(traces))
    if time_axis is None:
        time_axis = np.arange(max_samples)
    
    # Create meshgrid
    X, T = np.meshgrid(positions, time_axis, indexing='ij')
    
    # Plot
    im = ax.contourf(X, T, data_array, levels=50, cmap=colormap)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Amplitude")
    
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Time (ns)")
    ax.set_title(title)
    ax.grid(True, alpha=0.3, linestyle="--")
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_depth_section(
    depth_model: np.ndarray,
    x_coords: np.ndarray,
    z_coords: np.ndarray,
    title: str = "GPR Depth Section (2D)",
    colormap: str = "gray",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D GPR depth section (after time-to-depth conversion).
    
    Args:
        depth_model: 2D array of depth values (shape: [nz, nx])
        x_coords: X coordinates (1D array, length nx)
        z_coords: Z coordinates (1D array, length nz)
        title: Plot title
        colormap: Matplotlib colormap name
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Ensure model is 2D
    if depth_model.ndim != 2:
        raise ValueError(f"Depth model must be 2D array, got shape {depth_model.shape}")
    
    # Create meshgrid for plotting
    X, Z = np.meshgrid(x_coords, z_coords)
    
    # Plot
    im = ax.contourf(X, Z, depth_model, levels=50, cmap=colormap)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("Reflectivity")
    
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Depth (m)")
    ax.set_title(title)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3, linestyle="--")
    
    # Invert y-axis for depth (down is positive)
    ax.invert_yaxis()
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_anomaly_profile(
    positions: List[float],
    values: List[float],
    title: str = "Anomaly Profile",
    xlabel: str = "Distance (m)",
    ylabel: str = "Anomaly",
    dimensionality: str = "2d",
) -> Tuple[plt.Figure, bytes]:
    """Plot 2D or 2.5D anomaly profile (for Gravity/Magnetics).
    
    Args:
        positions: X positions (1D array)
        values: Anomaly values (1D array)
        title: Plot title
        xlabel: X-axis label
        ylabel: Y-axis label
        dimensionality: "2d" or "2.5d" (for labeling)
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 6))
    
    if positions and values and len(positions) == len(values):
        # Filter out invalid values
        pairs = [(x, v) for x, v in zip(positions, values)
                 if (x is not None and v is not None and
                     not (isinstance(x, float) and (np.isnan(x) or np.isinf(x))) and
                     not (isinstance(v, float) and (np.isnan(v) or np.isinf(v))))]
        
        if pairs:
            x_clean, v_clean = zip(*pairs)
            ax.plot(x_clean, v_clean, 'o-', markersize=4, linewidth=1.5)
            ax.axhline(y=0, color='k', linestyle='--', alpha=0.3)
    
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(f"{title} ({dimensionality.upper()})")
    ax.grid(True, alpha=0.3)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)
    return fig, png_bytes


def plot_trace_preview(
    traces: List[List[float]],
    title: str = "Trace Preview",
    max_traces: int = 20,
) -> Tuple[plt.Figure, bytes]:
    """Plot trace preview (for seismic/GPR).
    
    Args:
        traces: List of trace arrays
        title: Plot title
        max_traces: Maximum number of traces to plot
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    traces_to_plot = traces[:max_traces]
    
    for i, trace in enumerate(traces_to_plot):
        if trace:
            clean_trace = [v for v in trace if v is not None and not (isinstance(v, float) and (np.isnan(v) or np.isinf(v)))]
            if clean_trace:
                ax.plot(clean_trace, label=f"Trace {i+1}", alpha=0.7, linewidth=0.5)
    
    ax.set_xlabel("Sample")
    ax.set_ylabel("Amplitude")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    if len(traces_to_plot) <= 10:
        ax.legend(loc="best", fontsize=8)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes


def plot_spectrum(
    signal: List[float],
    sample_rate: float = 1.0,
    title: str = "Frequency Spectrum",
) -> Tuple[plt.Figure, bytes]:
    """Plot frequency spectrum (FFT).
    
    Args:
        signal: Signal values
        sample_rate: Sample rate (Hz)
        title: Plot title
        
    Returns:
        Tuple of (figure, PNG bytes)
    """
    import numpy as np
    
    clean_signal = [v for v in signal if v is not None and not (isinstance(v, float) and (np.isnan(v) or np.isinf(v)))]
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    if len(clean_signal) > 1:
        fft = np.fft.fft(clean_signal)
        freqs = np.fft.fftfreq(len(clean_signal), 1.0 / sample_rate)
        magnitude = np.abs(fft)
        
        # Plot only positive frequencies
        positive_freqs = freqs[:len(freqs)//2]
        positive_magnitude = magnitude[:len(magnitude)//2]
        
        ax.plot(positive_freqs, positive_magnitude, linewidth=1)
    
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Magnitude")
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    
    png_bytes = save_plot_to_bytes(fig, format="png")
    plt.close(fig)  # Close to free memory
    return fig, png_bytes
