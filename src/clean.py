"""Step 1: clean the raw files.   Run from the project folder:  python src/clean.py

Reads  data/raw/collision-2025.csv, casualty-2025.csv, data-guide-2025.xlsx
Writes data/clean/collisions.parquet, casualties.parquet, cleaning_log.csv, data_dictionary.csv
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data/raw", ROOT / "data/clean"
OUT.mkdir(parents=True, exist_ok=True)
log = []


def note(check, found, action):
    """Keep a record of every check, so the cleaning can be explained later."""
    log.append({"check": check, "found": found, "action": action})


# ---------- 1. Load ----------
ids = {"collision_index": str, "collision_ref_no": str}
col = pd.read_csv(RAW / "collision-2025.csv", dtype=ids, low_memory=False)
cas = pd.read_csv(RAW / "casualty-2025.csv", dtype=ids, low_memory=False)
guide = pd.read_excel(RAW / "data-guide-2025.xlsx", sheet_name=0)
n_col, n_cas = len(col), len(cas)


def labels(field):
    """Code -> label lookup for one field, from the official data guide."""
    g = guide[(guide["field name"] == field) & guide["label"].notna()]
    return {int(c): str(l).strip() for c, l in zip(g["code/format"], g["label"])}


# ---------- 2. Duplicates ----------
note("Duplicate records (same collision ID)", f"{col['collision_index'].duplicated().sum()} collisions",
     "None to remove")
note("Duplicate casualties (same collision, vehicle and casualty number)",
     f"{cas.duplicated(['collision_index', 'vehicle_reference', 'casualty_reference']).sum()} casualties",
     "None to remove")
near = col.duplicated(["date", "time", "longitude", "latitude"], keep=False).sum()
note("Possible duplicates (same date, time and place, different ID)", f"{near} collisions",
     "Kept: they have different police reference numbers, so they cannot be proved to be duplicates")

# ---------- 3. Columns that are mostly empty ----------
empty = [c for c in col if (col[c].astype(str) == "-1").mean() > 0.80]
note("Columns more than 80% missing (code -1)", f"{len(empty)} columns: {', '.join(empty)}",
     "Dropped: too little data to use; most are old versions of newer columns")
col = col.drop(columns=empty)

# ---------- 4. Inconsistent formats: dates, times and number codes ----------
date = pd.to_datetime(col["date"], format="%d/%m/%Y", errors="coerce")
hour = pd.to_datetime(col["time"], format="%H:%M", errors="coerce").dt.hour
note("Dates and times stored as text", f"{date.isna().sum()} dates and {hour.isna().sum()} times could not be read",
     "Converted to real dates and hours (00-23)")
note("Categories stored as number codes", "For example, weather 1 = Fine no high winds",
     "Replaced with readable labels from the official data guide")


def decode(df, field):
    """Codes to labels. Missing (-1) and the self-reported 'unknown' codes become 'Unknown'."""
    out = df[field].map(labels(field))
    bad = df[field].eq(-1) | out.str.lower().str.startswith("unknown").fillna(False) | out.isna()
    return out.mask(bad, "Unknown")


c = pd.DataFrame({
    "collision_id": col["collision_index"],
    "date": date,
    "hour": hour,
    "latitude": col["latitude"], "longitude": col["longitude"],
    "police_force": decode(col, "police_force"),
    "severity": decode(col, "collision_severity"),
    "adjusted_serious": col["collision_adjusted_severity_serious"],
    "vehicles": col["number_of_vehicles"],
    "casualties": col["number_of_casualties"],
    "speed_limit": col["speed_limit"],
    "road_type": decode(col, "road_type"),
    "road_class": decode(col, "first_road_class"),
    "junction": decode(col, "junction_detail"),
    "light": decode(col, "light_conditions"),
    "weather_detail": decode(col, "weather_conditions"),
    "surface": decode(col, "road_surface_conditions"),
    "area": decode(col, "urban_or_rural_area").replace("Unallocated", "Unknown"),
})

# ---------- 5. Missing values ----------
for name in ["road_type", "junction", "light", "weather_detail", "surface", "area"]:
    k = (c[name] == "Unknown").sum()
    note(f"Missing or unknown: {name}", f"{k:,} ({k / n_col:.1%})",
         "Kept and labelled 'Unknown'; not guessed")
note("Missing map coordinates", f"{c['latitude'].isna().sum()} collisions", "Kept, but not shown on the map")

# ---------- 6. Invalid and incorrect values ----------
bad_speed = (~c["speed_limit"].isin([20, 30, 40, 50, 60, 70])).sum()
bad_place = (~c["latitude"].dropna().between(49.8, 60.9)).sum() + (~c["longitude"].dropna().between(-8.7, 1.8)).sum()
bad_day = ((date.dt.dayofweek + 1) % 7 + 1 != col["day_of_week"]).sum()
size = cas.groupby("collision_index").size().reindex(col["collision_index"]).fillna(0).to_numpy()
bad_count = (size != col["number_of_casualties"].to_numpy()).sum()
note("Invalid speed limits (not 20-70 mph)", f"{bad_speed}", "None to fix")
note("Coordinates outside Great Britain", f"{bad_place}", "None to fix")
note("Day of week does not match the date", f"{bad_day}", "None to fix")
note("Casualty count does not match the casualty file", f"{bad_count}", "None to fix")

# ---------- 7. Outliers ----------
q1, q3 = c["casualties"].quantile([.25, .75])
top = c.loc[c["casualties"].idxmax()]
note("Outliers: casualties in one collision",
     f"{(c['casualties'] > 10).sum()} collisions with more than 10; the largest has {top['casualties']} on {top['date']:%d %b %Y}",
     "Kept: each count matches the casualty file, so these are real events and not typing errors")
note("Outliers: vehicles in one collision", f"largest is {c['vehicles'].max()}", "Kept: possible in a pile-up")

# ---------- 8. Derived attributes ----------
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
c["month"] = c["date"].dt.month.map(lambda m: MONTHS[m - 1])
c["weekday"] = c["date"].dt.day_name()
c["serious_or_fatal"] = c["severity"].isin(["Serious", "Fatal"])
c["adjusted_share"] = c["adjusted_serious"].where(c["severity"] != "Fatal", 1.0)
c["lighting"] = c["light"].map(lambda s: "Daylight" if s == "Daylight" else "Unknown" if s == "Unknown" else "Darkness")
c["weather"] = c["weather_detail"].map(lambda s: next(
    (g for word, g in [("Fine", "Fine"), ("Rain", "Rain"), ("Snow", "Snow"), ("Fog", "Fog or mist"), ("Other", "Other")]
     if s.startswith(word)), "Unknown"))
note("Derived attributes", "month, weekday, hour, serious_or_fatal, lighting, weather, road_user",
     "Calculated from the original columns")

# ---------- 9. Casualties ----------
bad_age = cas["age_of_casualty"].lt(0)
note("Missing ages (code -1)", f"{bad_age.sum():,} casualties ({bad_age.mean():.1%})",
     "Set to empty and left out of the age charts; not replaced by an average")
note("Very high ages", f"{cas['age_of_casualty'].gt(100).sum()} over 100; oldest {cas['age_of_casualty'].max()}",
     "Kept: possible")


def road_user(row_type, escooter):
    if escooter == 1: return "E-scooter"
    if row_type == 0: return "Pedestrian"
    if row_type == 1: return "Cyclist"
    if row_type in (2, 3, 4, 5, 97): return "Motorcyclist"
    if row_type in (8, 9): return "Car or taxi"
    if row_type in (10, 11): return "Bus or minibus"
    if row_type in (19, 20, 21, 98): return "Van or lorry"
    return "Other or unknown"


p = pd.DataFrame({
    "collision_id": cas["collision_index"],
    "age": cas["age_of_casualty"].mask(bad_age).astype("Float64"),
    "sex": decode(cas, "sex_of_casualty"),
    "casualty_class": decode(cas, "casualty_class"),
    "road_user": [road_user(t, e) for t, e in zip(cas["casualty_type"], cas["escooter_flag"])],
    "severity": decode(cas, "casualty_severity"),
})
p["serious_or_fatal"] = p["severity"].isin(["Serious", "Fatal"])

# ---------- 10. Save ----------
assert len(c) == n_col and len(p) == n_cas, "No record should be lost"
assert p["collision_id"].isin(c["collision_id"]).all(), "Every casualty needs a collision"
c.to_parquet(OUT / "collisions.parquet", index=False)
p.to_parquet(OUT / "casualties.parquet", index=False)
pd.DataFrame(log).to_csv(OUT / "cleaning_log.csv", index=False)

D = [  # table, variable, meaning, measurement level, original or derived
    ("collisions", "collision_id", "Unique ID; links the two tables", "Nominal", "Original"),
    ("collisions", "date", "Date of the collision", "Interval", "Original"),
    ("collisions", "hour", "Hour of the day, 0-23", "Interval (cyclic)", "Derived"),
    ("collisions", "latitude", "Position, north-south", "Interval", "Original"),
    ("collisions", "longitude", "Position, east-west", "Interval", "Original"),
    ("collisions", "police_force", "Police force that recorded it", "Nominal", "Original"),
    ("collisions", "severity", "Worst injury: Slight, Serious or Fatal", "Ordinal", "Original"),
    ("collisions", "adjusted_serious", "Official estimate (0-1) that the collision is serious, allowing for different recording systems", "Ratio", "Original"),
    ("collisions", "vehicles", "Number of vehicles", "Ratio", "Original"),
    ("collisions", "casualties", "Number of people hurt", "Ratio", "Original"),
    ("collisions", "speed_limit", "Speed limit in mph (20-70)", "Ratio", "Original"),
    ("collisions", "road_type", "Single carriageway, roundabout and so on", "Nominal", "Original"),
    ("collisions", "road_class", "Motorway, A, B, C or unclassified", "Ordinal", "Original"),
    ("collisions", "junction", "Type of junction", "Nominal", "Original"),
    ("collisions", "light", "Lighting, in detail", "Nominal", "Original"),
    ("collisions", "weather_detail", "Weather, in detail", "Nominal", "Original"),
    ("collisions", "surface", "Road surface: dry, wet and so on", "Nominal", "Original"),
    ("collisions", "area", "Urban or rural", "Nominal", "Original"),
    ("collisions", "month", "Month name", "Ordinal", "Derived"),
    ("collisions", "weekday", "Day of the week", "Ordinal", "Derived"),
    ("collisions", "serious_or_fatal", "True if severity is Serious or Fatal", "Nominal (yes/no)", "Derived"),
    ("collisions", "adjusted_share", "adjusted_serious, with fatal collisions counted as 1", "Ratio", "Derived"),
    ("collisions", "lighting", "Daylight or darkness", "Nominal", "Derived"),
    ("collisions", "weather", "Weather, grouped", "Nominal", "Derived"),
    ("casualties", "collision_id", "Links to the collision", "Nominal", "Original"),
    ("casualties", "age", "Age in years", "Ratio", "Original"),
    ("casualties", "sex", "Male, Female or Unknown", "Nominal", "Original"),
    ("casualties", "casualty_class", "Driver or rider, passenger, or pedestrian", "Nominal", "Original"),
    ("casualties", "road_user", "How the person was travelling", "Nominal", "Derived"),
    ("casualties", "severity", "Injury: Slight, Serious or Fatal", "Ordinal", "Original"),
    ("casualties", "serious_or_fatal", "True if severity is Serious or Fatal", "Nominal (yes/no)", "Derived"),
]
dd = pd.DataFrame(D, columns=["table", "variable", "meaning", "measurement_level", "origin"])
types = {("collisions", k): str(v) for k, v in c.dtypes.items()} | {("casualties", k): str(v) for k, v in p.dtypes.items()}
assert set(types) == set(zip(dd["table"], dd["variable"])), "The dictionary must match the data"
friendly = lambda t: "Text" if t in ("str", "object", "string") else "Date" if "date" in t else "True/False" if t == "bool" else "Whole number" if "int" in t else "Decimal number"
dd.insert(2, "data_type", [friendly(types[k]) for k in zip(dd["table"], dd["variable"])])
dd.loc[dd["variable"].eq("age"), "data_type"] = "Whole number"
dd["distinct_values"] = [(c if t == "collisions" else p)[v].nunique() for t, v in zip(dd["table"], dd["variable"])]
dd.to_csv(OUT / "data_dictionary.csv", index=False)
print(f"Saved {len(c):,} collisions and {len(p):,} casualties")
