"""House style for the LinkedIn charts: a 4:5 'infographic' page with header and footer."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D

PAPER = "#F5F1E8"     # warm off-white background
INK = "#1B1B1B"       # main text
MUTED = "#8A8578"     # secondary text
RULE = "#D9D2C3"      # lines and gridlines
NEUTRAL = "#C4BCAA"   # "everything else"
ACCENT = "#E4572E"    # the story: premium over evidence
COOL = "#2E5EAA"      # discount to evidence

WIDTH, HEIGHT = 7.2, 9.0   # inches -> 1080 x 1350 px at dpi=150 (LinkedIn portrait)


def fonts(font_dir="../assets/fonts"):
    d = Path(font_dir)
    return {
        "headline": FontProperties(fname=d / "BarlowCondensed-Bold.ttf"),
        "kicker": FontProperties(fname=d / "BarlowCondensed-SemiBold.ttf"),
        "number": FontProperties(fname=d / "BarlowCondensed-Bold.ttf"),
        "body": FontProperties(fname=d / "Barlow-Regular.ttf"),
        "label": FontProperties(fname=d / "Barlow-SemiBold.ttf"),
        "bold": FontProperties(fname=d / "Barlow-Bold.ttf"),
    }


def page(F, kicker, headline, subtitle, source, page_no=None):
    """Blank 4:5 page with kicker, headline, subtitle and footer. Returns the figure."""
    fig = plt.figure(figsize=(WIDTH, HEIGHT), facecolor=PAPER)
    x = 0.07
    fig.text(x, 0.945, kicker.upper(), fontproperties=F["kicker"], fontsize=12, color=ACCENT)
    head = fig.text(x, 0.932, headline, fontproperties=F["headline"], fontsize=33, color=INK,
                    va="top", linespacing=0.95)
    bottom = head.get_window_extent(fig.canvas.get_renderer()).transformed(fig.transFigure.inverted()).y0
    fig.text(x, bottom - 0.018, subtitle, fontproperties=F["body"], fontsize=12,
             color=MUTED, va="top", linespacing=1.3)

    fig.add_artist(Line2D([x, 1 - x], [0.078, 0.078], color=INK, linewidth=1.2))
    fig.text(x, 0.062, source, fontproperties=F["body"], fontsize=8.5, color=MUTED, va="top",
             linespacing=1.4)
    right = "PRATIK DAS" + (f"   {page_no}" if page_no else "")
    fig.text(1 - x, 0.062, right, fontproperties=F["kicker"], fontsize=11, color=INK,
             ha="right", va="top")
    return fig


def clean(ax):
    """Strip an axes down to nothing: no frame, no ticks, paper background."""
    ax.set_facecolor(PAPER)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(length=0, labelbottom=False, labelleft=False)
    return ax
