import matplotlib.pyplot as plt
import tempfile
import os

def generate_plot():
    fig, ax = plt.subplots()
    ax.plot([1,2,3,4], [2,4,1,3])
    ax.set_title("QC Placeholder Plot")

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
    fig.savefig(tmp.name)
    plt.close(fig)
    return tmp.name
