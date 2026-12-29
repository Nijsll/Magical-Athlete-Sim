"""Optional chart export. Core simulation does not import plotting libraries."""


def chart(stats, destination):
    try:
        import pandas as pd
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ValueError("Install the analysis extra to export charts") from exc
    rows = stats.summary()["racers"]
    if not rows:
        raise ValueError("No race samples to chart")
    frame = pd.DataFrame(rows)
    table = frame.pivot(index=["racer", "race_size", "policy"], columns="board", values="top_two_rate")
    ax = table.plot.bar(figsize=(max(8, len(table)*0.45), 5), ylim=(0, 1))
    ax.set_ylabel("Top-two rate")
    ax.set_title("Racer performance by board")
    ax.figure.tight_layout()
    ax.figure.savefig(destination)
    plt.close(ax.figure)
