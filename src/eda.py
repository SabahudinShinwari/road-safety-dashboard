"""Step 2: explore the data (EDA).   Run:  python src/eda.py
Writes the report figures to figures/ and the summary tables to reports/eda_tables.txt
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
(ROOT / "reports").mkdir(exist_ok=True)
c = pd.read_parquet(ROOT / "data/clean/collisions.parquet")
p = pd.read_parquet(ROOT / "data/clean/casualties.parquet")
age = p["age"].astype(float)
BLUE, RED, DARK_RED, LIGHT = "#257de0", "#dc3c3d", "#7a1415", "#84b9f3"
SEV = ["Slight", "Serious", "Fatal"]
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#bbbbbb",
                     "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 170, "savefig.bbox": "tight"})


def save(fig, name):
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


# ---------- Tables ----------
def share(df, by):
    g = df.groupby(by).agg(count=("severity", "size"), fatal=("severity", lambda s: (s == "Fatal").sum()), serious_or_fatal_pct=("serious_or_fatal", "mean"))
    g["serious_or_fatal_pct"] = (g["serious_or_fatal_pct"] * 100).round(1)
    g.insert(1, "pct_of_total", (g["count"] / len(df) * 100).round(1))
    return g


numbers = c[["vehicles", "casualties", "speed_limit"]]
parts = [("Descriptive statistics: collisions", numbers.describe().round(2)), ("Descriptive statistics: age", age.describe().round(2)),
         ("Age by severity", age.groupby(p["severity"]).describe().round(1).reindex(SEV)),
         ("Spearman correlation", c[["vehicles", "casualties", "speed_limit", "hour"]].corr("spearman").round(2))]
parts += [(f"Collisions by {k}", share(c, k)) for k in ["severity", "month", "weekday", "hour", "area", "speed_limit", "road_type", "light", "weather", "junction"]]
parts += [(f"Casualties by {k}", share(p, k)) for k in ["severity", "road_user", "sex"]]
(ROOT / "reports/eda_tables.txt").write_text("\n\n".join(f"== {t} ==\n{d.to_string()}" for t, d in parts), encoding="utf-8")

# ---------- Figures ----------
fig, ax = plt.subplots(figsize=(6.2, 3))
ax.hist(age.dropna(), bins=range(0, 110, 5), color=BLUE, edgecolor="white")
ax.axvline(age.median(), color="#444444", ls="--", lw=1.5)
ax.text(age.median() + 1.5, ax.get_ylim()[1] * .96, f"Median {age.median():.0f}", va="top")
ax.set(title="Age of people hurt", xlabel="Age", ylabel="People hurt")
ax.yaxis.set_major_formatter("{x:,.0f}")
save(fig, "eda_age_histogram")

fig, ax = plt.subplots(figsize=(6.2, 2.6))
box = ax.boxplot([age[p["severity"].eq(s)].dropna() for s in SEV], orientation="horizontal", tick_labels=SEV, patch_artist=True, widths=.55,
                 flierprops=dict(marker=".", markersize=2, alpha=.3), medianprops=dict(color="black", lw=2))
for patch, colour in zip(box["boxes"], [LIGHT, RED, DARK_RED]):
    patch.set(facecolor=colour, alpha=.75)
ax.set(title="Age and injury severity", xlabel="Age")
save(fig, "eda_age_boxplot")

fig, ax = plt.subplots(figsize=(4.6, 3.6))
names = ["vehicles", "casualties", "speed_limit", "hour"]
r = c[names].corr("spearman")
ax.imshow(r, cmap="RdBu_r", vmin=-1, vmax=1)
for i in range(4):
    for j in range(4):
        ax.text(j, i, f"{r.iloc[i, j]:.2f}", ha="center", va="center", color="white" if i == j else "black")
nice = ["Vehicles", "Casualties", "Speed limit", "Hour"]
ax.set_xticks(range(4), nice)
ax.set_yticks(range(4), nice)
ax.set_title("Correlation between number variables")
ax.spines[:].set_visible(False)
save(fig, "eda_correlation")
print("Figures and tables saved")
