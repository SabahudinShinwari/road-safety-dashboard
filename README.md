# 🚦 Road Safety Dashboard: Great Britain 2025

**When, where and for whom are road collisions most serious, and what should be fixed first?**

An interactive Streamlit dashboard built from 101,525 police-recorded collisions and 127,883 casualties.

**Live dashboard:** [road-safety-dashboard-gb.streamlit.app](https://road-safety-dashboard-gb.streamlit.app)

![Demo of the dashboard: filtering to rural 60 mph roads, then the other pages](figures/demo.gif)

## Main findings

| Finding | Share of all | Share of the worst |
|---|---|---|
| Rural 60 mph roads | 12% of collisions | **32% of fatal collisions** |
| Motorcyclists | 12% of people hurt | **25% of people killed** |
| People aged 75 or over | 6% of people hurt | **18% of people killed** |
| Dark roads without street lights | 6% of collisions | **18% of fatal collisions** |

The busiest hours are not the most serious: 25% of collisions from 15:00 to 17:59 are serious or fatal, against 33% from 00:00 to 04:59.

These are patterns, not proof of cause. The data has no traffic volume, so it does not show risk per journey.

## How to use the dashboard

1. Open the [live dashboard](https://road-safety-dashboard-gb.streamlit.app). If it has been asleep, click the button to wake it and wait about 30 seconds.
2. Use the **filters on the left** (months, area, weather and speed limit). Every page except Findings updates.
3. Move through the pages at the top, from **Overview** to **Findings**.
4. Hover over any chart to see exact numbers.
5. Click **Reset filters** to see all the data again.

## Features

- Six pages: Overview, When and where, Road conditions, People, Findings, About the data
- 13 interactive charts, including a heat map, scatter plot, box plot and map
- Filters for month, area, weather and speed limit
- A full cleaning log and data dictionary inside the app

![When and where](figures/dashboard_when-where.png)

## Run it on your computer

You need Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

If `streamlit` is not recognized, use `python -m streamlit run app.py`.

The cleaned data is included. To rebuild it, download the three files below into `data/raw/`, named as shown:

| Save as | File on the [official page](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data) |
|---|---|
| `collision-2025.csv` | Road Safety Data - Collisions - 2025 |
| `casualty-2025.csv` | Road Safety Data - Casualties - 2025 |
| `data-guide-2025.xlsx` | Road safety open dataset data guide |

```bash
python src/clean.py   # raw data -> data/clean
python src/eda.py     # figures and summary tables
```

## Project structure

```
app.py               the dashboard
src/clean.py         cleaning, checks and data dictionary
src/eda.py           exploratory data analysis
notebooks/           step-by-step cleaning and EDA in Google Colab
data/clean/          cleaned data, cleaning log, data dictionary
figures/             report figures and screenshots
reports/             EDA tables
```

## Data and license

The code is under the [MIT License](LICENSE). The data contains public sector information from the UK Department for Transport, licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## About this project

This started as a university group project for CCS3133 Information Visualisation. Built with Python, pandas, Plotly and Streamlit, with help from an AI assistant.
