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
