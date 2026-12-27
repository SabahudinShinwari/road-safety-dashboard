"""Road Safety Dashboard - Great Britain 2025.   Run with:  streamlit run app.py"""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data/clean"
BLUE, RED, DARK_RED, LIGHT_BLUE = "#257de0", "#dc3c3d", "#7a1415", "#84b9f3"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUES = ["#f3f8fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SEVERITY = ["Slight", "Serious", "Fatal"]
SEVERITY_COLOR = {"Slight": LIGHT_BLUE, "Serious": RED, "Fatal": DARK_RED}
CITIES = [("London", 51.51, -.13), ("Birmingham", 52.48, -1.90), ("Manchester", 53.48, -2.24), ("Newcastle", 54.97, -1.61),
          ("Glasgow", 55.86, -4.25), ("Cardiff", 51.48, -3.18), ("Plymouth", 50.37, -4.14)]
MIN_GROUP = 100  # groups smaller than this are too small to give a reliable percentage

st.set_page_config(page_title="Road Safety Dashboard", page_icon="🚦", layout="wide")
st.html("<style>.block-container{padding-top:4.5rem} h1{font-size:2.1rem !important}</style>")


@st.cache_data
def load():
    return (pd.read_parquet(DATA / "collisions.parquet"), pd.read_parquet(DATA / "casualties.parquet"),
            pd.read_csv(DATA / "cleaning_log.csv"), pd.read_csv(DATA / "data_dictionary.csv"))


collisions, casualties, cleaning_log, dictionary = load()

# ------------------------------------------------------------------ filters
st.session_state.setdefault("version", 0)


def reset():
    """New widget keys make every filter go back to its default."""
    st.session_state.version += 1


v = st.session_state.version
with st.sidebar:
    st.header("Filters")
    months = st.select_slider("Months", MONTHS, value=("Jan", "Dec"), key=f"months{v}")
    area = st.radio("Area", ["All", "Urban", "Rural"], key=f"area{v}", horizontal=True)
    weather = st.multiselect("Weather", ["Fine", "Rain", "Snow", "Fog or mist", "Other", "Unknown"], key=f"weather{v}", placeholder="All weather")
    speed = st.multiselect("Speed limit (mph)", [20, 30, 40, 50, 60, 70], key=f"speed{v}", placeholder="All speed limits")
    st.button("Reset filters", on_click=reset, width="stretch")
    st.caption("Filters change every page except **Findings**, which always uses the whole year.")

first, last = (MONTHS.index(m) for m in months)
mask = collisions["month"].isin(MONTHS[first:last + 1])
if area != "All":
    mask &= collisions["area"].eq(area)
if weather:
    mask &= collisions["weather"].isin(weather)
if speed:
    mask &= collisions["speed_limit"].isin(speed)
c = collisions[mask]
p = casualties[casualties["collision_id"].isin(c["collision_id"])] if not mask.all() else casualties


# ------------------------------------------------------------------ helpers
def style(fig, height=340, x=None, y=None, legend=False):
    fig.update_layout(height=height, margin=dict(l=8, r=24, t=12, b=8), paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(size=13, color=INK), showlegend=legend, bargap=0.35,
                      hoverlabel=dict(bgcolor="white", font_color=INK), legend=dict(orientation="h", y=1.12, x=0))
    fig.update_xaxes(title=x, gridcolor=GRID, zeroline=False, title_font_color=MUTED, tickfont_color=MUTED, automargin=True)
    fig.update_yaxes(title=y, gridcolor=GRID, zeroline=False, title_font_color=MUTED, tickfont_color=MUTED, automargin=True)
    return fig


def show(title, why, fig, key):
    """One chart card: title, chart, and a short note on how to read it."""
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.plotly_chart(fig, width="stretch", key=key, config={"displayModeBar": False})
        st.caption(why)


def share_by(df, column, order=None, smallest=MIN_GROUP):
    """Size and serious-or-fatal percentage of each group. Small and 'Unknown' groups are left out."""
    g = df.groupby(column, observed=True).agg(n=("serious_or_fatal", "size"), share=("serious_or_fatal", "mean"))
    g = g[(g["n"] >= smallest) & ~g.index.astype(str).str.contains("nknown")]
    g["share"] *= 100
    return g.reindex([o for o in order if o in g.index]) if order else g.sort_values("share")


def share_bars(g, unit, horizontal=True):
    """Bar chart of the serious-or-fatal percentage. Red always means serious or fatal."""
    names, hover = [str(i) for i in g.index], "%{customdata:,} " + unit + "<br>%{text} serious or fatal<extra></extra>"
    text = [f"{v:.0f}%" for v in g["share"]]
    xy = dict(x=g["share"], y=names, orientation="h") if horizontal else dict(x=names, y=g["share"])
    fig = go.Figure(go.Bar(**xy, text=text, textposition="outside", cliponaxis=False, marker_color=RED,
                           marker_cornerradius=4, customdata=g["n"], hovertemplate=hover))
    top = dict(range=[0, max(g["share"].max() * 1.15, 1)], ticksuffix="%")
    if horizontal:
        fig.update_xaxes(**top)
    else:
        fig.update_yaxes(**top)
        fig.update_xaxes(type="category")
    return fig


def enough(g):
    if len(g) == 0:
        st.info("Not enough records for this chart. Try fewer filters.")
    return len(g) > 0


# ------------------------------------------------------------------ pages
def overview():
    st.title("When, where and for whom are road collisions most serious?")
    st.caption("Injury collisions reported to the police in Great Britain, 2025. Built for road safety officers and city planners.")
    k = st.columns(4)
    k[0].metric("Collisions", f"{len(c):,}", border=True)
    k[1].metric("People hurt", f"{len(p):,}", border=True)
    k[2].metric("People killed", f"{(p['severity'] == 'Fatal').sum():,}", border=True)
    k[3].metric("Collisions that are serious or fatal", f"{c['serious_or_fatal'].mean():.1%}", border=True)

    per_day = c.groupby("month").size().reindex(MONTHS[first:last + 1], fill_value=0)
    days = collisions.groupby("month")["date"].nunique().reindex(per_day.index)
    rate = per_day / days
    fig = go.Figure(go.Scatter(x=rate.index, y=rate, mode="lines+markers", line=dict(color=BLUE, width=2), marker_size=8,
                               customdata=per_day, hovertemplate="%{x}: %{y:.0f} a day<br>%{customdata:,} in the month<extra></extra>"))
    fig.update_yaxes(rangemode="tozero")
    show("Average collisions per day, by month",
         f"A line shows change over time. Daily averages are used because months have different lengths. Highest: {rate.idxmax()}; lowest: {rate.idxmin()}.",
         style(fig, 300, y="Collisions per day"), "line")

    a, b = st.columns(2)
    with a:
        s = c["severity"].value_counts().reindex(SEVERITY, fill_value=0)
        fig = go.Figure(go.Pie(labels=s.index, values=s, hole=.62, sort=False, direction="clockwise", textinfo="label+percent",
                               textposition="outside", marker=dict(colors=[SEVERITY_COLOR[i] for i in s.index], line=dict(color="white", width=2)),
                               hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>"))
        fig.add_annotation(text=f"<b>{len(c):,}</b><br>collisions", showarrow=False, font_size=16)
        fig = style(fig)
        fig.update_layout(margin=dict(l=40, r=40, t=40, b=40))
        show("Collisions by severity", "A donut shows parts of a whole, and there are only three groups.", fig, "donut")
    with b:
        g = c["road_type"].value_counts().drop("Unknown", errors="ignore").sort_values()
        fig = go.Figure(go.Bar(x=g, y=g.index, orientation="h", marker_color=BLUE, marker_cornerradius=4, text=[f"{v:,}" for v in g],
                               textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:,} collisions<extra></extra>"))
        fig.update_xaxes(range=[0, g.max() * 1.2], tickformat=",")
        show("Collisions by road type", "Horizontal bars leave room for long names. Unknown road types are not shown.", style(fig, x="Collisions"), "roadtype")


def when_where():
    st.title("When and where do collisions happen?")
    grid = c.groupby(["weekday", "hour"]).size().unstack(fill_value=0).reindex(index=DAYS, columns=range(24), fill_value=0)
    fig = go.Figure(go.Heatmap(z=grid, x=[f"{h:02d}" for h in range(24)], y=DAYS, xgap=2, ygap=2,
                               colorscale=[[i / 7, col] for i, col in enumerate(BLUES)], zmin=0, colorbar=dict(title="Collisions", thickness=12),
                               hovertemplate="%{y} %{x}:00<br>%{z:,} collisions<extra></extra>"))
    fig = style(fig, 330, x="Hour of the day")
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(type="category")
    day, hr = grid.stack().idxmax()
    show("Collisions by day and hour", f"Darker means more collisions. The peak is {day}, {hr:02d}:00-{hr:02d}:59.", fig, "heat")

    a, b = st.columns(2)
    with a:
        g = share_by(c, "hour")
        if enough(g):
            fig = go.Figure(go.Scatter(x=g["n"], y=g["share"], mode="markers+text", text=[f"{int(h):02d}" for h in g.index], textposition="top center",
                                       marker=dict(size=11, color=BLUE, line=dict(color="white", width=1)), textfont=dict(size=11, color=MUTED),
                                       hovertemplate="%{text}:00<br>%{x:,} collisions<br>%{y:.1f}% serious or fatal<extra></extra>"))
            fig.update_yaxes(ticksuffix="%")
            fig.update_xaxes(tickformat=",")
            r = g["n"].corr(g["share"]) if len(g) > 2 else float("nan")
            show("Busy hours and serious hours are not the same",
                 f"Each dot is one hour of the day. A scatter plot compares two numbers: how many collisions, and how many of them are serious. Correlation r = {r:.2f}.",
                 style(fig, 560, x="Collisions in that hour", y="Serious or fatal"), "scatter")
    with b:
        m = c[c["serious_or_fatal"]].dropna(subset=["latitude"])
        m = m.assign(lat=(m["latitude"] * 10).round() / 10, lon=(m["longitude"] * 10).round() / 10).groupby(["lat", "lon"]).size().reset_index(name="n")
        if enough(m):
            fig = go.Figure(go.Scattergeo(lon=m["lon"], lat=m["lat"], mode="markers", customdata=m["n"],
                                          marker=dict(size=m["n"], sizemode="area", sizeref=2 * m["n"].max() / 22 ** 2, sizemin=2, color=RED, opacity=.55, line_width=0),
                                          hovertemplate="%{customdata:,} serious or fatal collisions<extra></extra>"))
            fig.add_trace(go.Scattergeo(lon=[x[2] for x in CITIES], lat=[x[1] for x in CITIES], text=[x[0] for x in CITIES], mode="text",
                                        textposition="top center", textfont=dict(size=11, color=INK), hoverinfo="skip"))
            fig = style(fig, 560)
            # A real map projection keeps Great Britain's shape at any screen size or zoom.
            fig.update_geos(projection_type="mercator", resolution=50, lataxis_range=[49.7, 60.9], lonaxis_range=[-8.4, 2.4],
                            showland=True, landcolor="#f3f3f3", showocean=True, oceancolor="white", showcoastlines=True,
                            coastlinecolor="#bbbbbb", showcountries=False, showframe=False, bgcolor="white")
            fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
            show("Where serious and fatal collisions happen", "Each circle groups nearby collisions by their map position. Bigger means more. Large circles around cities partly reflect more people and traffic.", fig, "map")


def roads():
    st.title("Which road conditions are most serious?")
    st.caption("These charts show the **percentage** of collisions that are serious or fatal, not the number. Groups under 100 collisions are left out.")
    a, b = st.columns(2)
    with a:
        g = share_by(c, "speed_limit", [20, 30, 40, 50, 60, 70])
        if enough(g):
            show("By speed limit", "Vertical bars suit values with a natural order.",
                 style(share_bars(g, "collisions", False), x="Speed limit (mph)", y="Serious or fatal"), "speed_chart")
    with b:
        g = share_by(c, "light").rename({"Darkness - lights lit": "Dark, street lights on", "Darkness - lights unlit": "Dark, street lights off",
                                         "Darkness - no lighting": "Dark, no street lights"})
        if enough(g):
            show("By lighting", "Horizontal bars, sorted, make the groups easy to compare.", style(share_bars(g, "collisions"), x="Serious or fatal"), "light_chart")
    a, b = st.columns(2)
    with a:
        g = share_by(c, "weather").drop("Other", errors="ignore")
        if enough(g):
            show("By weather", "Compare Rain with Fine. Snow and fog have few collisions, so read them with care.", style(share_bars(g, "collisions"), x="Serious or fatal"), "weather_chart")
    with b:
        g = share_by(c, "junction").rename({"Not at junction or within 20 metres": "Not at a junction", "Junction with more than four arms (not roundabout)": "More than 4 arms",
                                            "Using private drive or entrance": "Private drive"})
        if enough(g):
            show("By junction", "Horizontal bars leave room for long names.", style(share_bars(g, "collisions"), x="Serious or fatal"), "junction_chart")


def people():
    st.title("Who gets hurt, and how badly?")
    g = share_by(p, "road_user")
    if enough(g):
        show("Serious or fatal injuries, by type of road user", "The percentage of hurt people in each group whose injury was serious or fatal.",
             style(share_bars(g, "people hurt"), x="Serious or fatal"), "user_chart")
    known = p.dropna(subset=["age"])
    if not enough(known):
        return
    a, b = st.columns(2)
    with a:
        bins = (known["age"].astype(int) // 5 * 5).value_counts().sort_index()
        fig = go.Figure(go.Bar(x=bins.index + 2.5, y=bins, width=4.7, marker_color=BLUE, customdata=[f"{i}-{i + 4}" for i in bins.index],
                               hovertemplate="Age %{customdata}: %{y:,} people<extra></extra>"))
        fig.update_xaxes(dtick=10)
        fig.update_yaxes(tickformat=",")
        show("Age of people hurt", f"A histogram shows how ages are spread, in 5-year groups. Median age: {known['age'].median():.0f}.", style(fig, 360, x="Age", y="People hurt"), "hist")
    with b:
        q = known.groupby("severity")["age"].quantile([0, .25, .5, .75, 1]).unstack().reindex(SEVERITY).dropna()
        fig = go.Figure()
        for name, row in q.iterrows():
            iqr = row[.75] - row[.25]
            ages = known.loc[known["severity"] == name, "age"]
            fig.add_trace(go.Box(y=[name], orientation="h", name=name, q1=[row[.25]], median=[row[.5]], q3=[row[.75]],
                                 lowerfence=[ages[ages >= row[.25] - 1.5 * iqr].min()], upperfence=[ages[ages <= row[.75] + 1.5 * iqr].max()],
                                 marker_color=SEVERITY_COLOR[name], line_width=2, width=.5))
        show("Age and injury severity", "A box plot compares groups: the line in each box is the median, and the box holds the middle half of ages. "
             + "Medians: " + ", ".join(f"{i} {v:.0f}" for i, v in q[.5].items()) + ".", style(fig, 360, x="Age"), "box")


def findings():
    st.title("What should be fixed first?")
    st.caption("Based on the whole of 2025. The filters do not change this page.")
    fatal, deaths = collisions["severity"].eq("Fatal"), casualties["severity"].eq("Fatal")
    rural60 = collisions["area"].eq("Rural") & collisions["speed_limit"].eq(60)
    unlit = collisions["light"].eq("Darkness - no lighting")
    bike = casualties["road_user"].eq("Motorcyclist")
    old = casualties["age"].ge(75).fillna(False)
    peak = collisions["hour"].between(15, 17)
    night = collisions["hour"].between(0, 4)
    sf = collisions["serious_or_fatal"]
    items = [
        ("Rural 60 mph roads are the top priority", f"They have {rural60.mean():.0%} of collisions but **{rural60[fatal].mean():.0%} of fatal collisions**.",
         "Review speed limits, bends and barriers on the rural 60 mph roads with the most serious collisions."),
        ("Motorcyclists face the greatest harm", f"They are {bike.mean():.0%} of people hurt but **{bike[deaths].mean():.0%} of people killed**.",
         "Put rider training and motorcycle-friendly road design first."),
        ("Older people are more likely to die", f"People aged 75 or over are {old.mean():.0%} of people hurt but **{old[deaths].mean():.0%} of people killed**.",
         "Improve crossings and junctions near places older people use."),
        ("Dark roads without street lights stand out", f"They have {unlit.mean():.0%} of collisions but **{unlit[fatal].mean():.0%} of fatal collisions**.",
         "Check reflective markings, signs and lighting at the worst places. Many of these roads are also rural and fast, so lighting may not be the only cause."),
        ("Busy hours need a different plan from night hours", f"15:00-17:59 has **{peak.mean():.0%} of collisions**. From 00:00 to 04:59 there are far fewer, but **{sf[night].mean():.0%}** are serious or fatal, against {sf[peak].mean():.0%} in the afternoon peak.",
         "Use traffic control in the afternoon, and target speed and impairment checks at night."),
    ]
    for i, (title, fact, action) in enumerate(items, 1):
        with st.container(border=True):
            st.markdown(f"#### {i}. {title}")
            st.markdown(fact)
            st.markdown(f"**Suggested action:** {action}")
    st.info("These are patterns, not proof of cause. The data does not say how much traffic uses each road, so it cannot show the risk per journey.")


def about():
    st.title("About the data")
    st.markdown(f"""
**Source:** [Road safety open data](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data), Department for Transport, 2025 final data.
Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

**Size:** {len(collisions):,} collisions and {len(casualties):,} casualties.

**Limits**
- Only collisions reported to the police, where someone was hurt, are included.
- Police forces record severity in different ways, so do not rank forces by their serious percentage.
- There is no traffic volume, so busy places and times naturally show more collisions.
""")
    tabs = st.tabs(["Cleaning steps", "Data dictionary", "Data table"])
    tabs[0].dataframe(cleaning_log, hide_index=True, width="stretch")
    tabs[1].dataframe(dictionary, hide_index=True, width="stretch")
    with tabs[2]:
        st.caption(f"{len(c):,} collisions match the filters. The first 1,000 are shown.")
        st.dataframe(c.head(1000), hide_index=True, width="stretch")
        st.download_button("Download the filtered data (CSV)", lambda: c.to_csv(index=False).encode(), "collisions_filtered.csv", "text/csv")


def guard(page):
    """Show a clear message when the filters leave no collisions."""
    def run():
        if len(c) == 0:
            st.warning("No collisions match these filters. Use **Reset filters** in the sidebar.")
        else:
            page()
    return run


st.navigation([
    st.Page(guard(overview), title="Overview", icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(guard(when_where), title="When and where", icon=":material/schedule:", url_path="when-where"),
    st.Page(guard(roads), title="Road conditions", icon=":material/add_road:", url_path="roads"),
    st.Page(guard(people), title="People", icon=":material/group:", url_path="people"),
    st.Page(findings, title="Findings", icon=":material/lightbulb:", url_path="findings"),
    st.Page(about, title="About the data", icon=":material/info:", url_path="about"),
], position="top").run()
