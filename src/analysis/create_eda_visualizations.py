
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.io as pio


# --------------------------------------------------
# 1. PATHS AND DATA
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "security_master_eda.csv"
)

REPORTS_DIR = PROJECT_ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = REPORTS_DIR / "security_master_dashboard.html"

df = pd.read_csv(DATA_PATH)


# --------------------------------------------------
# 2. CALCULATE KEY METRICS
# --------------------------------------------------

total = len(df)
main_board = int((df["market_segment"] == "MAIN_BOARD").sum())
sme = int((df["market_segment"] == "SME").sum())
unique_isins = df["isin_number"].nunique()

missing_cells = int(df.isna().sum().sum())
duplicate_symbols = int(df["symbol"].duplicated().sum())


# --------------------------------------------------
# 3. CHART 1: LISTINGS BY YEAR
# --------------------------------------------------

listings = (
    df.groupby("listing_year")
    .size()
    .reset_index(name="number_of_securities")
)

fig1 = px.bar(
    listings,
    x="listing_year",
    y="number_of_securities",
    title="Securities by Listing Year",
    labels={
        "listing_year": "Listing Year",
        "number_of_securities": "Number of Securities"
    },
    hover_data=["number_of_securities"]
)

fig1.update_layout(
    template="plotly_white",
    height=400,
    margin=dict(l=40, r=30, t=65, b=40)
)


# --------------------------------------------------
# 4. CHART 2: MARKET SEGMENT DISTRIBUTION
# --------------------------------------------------

segments = (
    df["market_segment"]
    .value_counts()
    .rename_axis("market_segment")
    .reset_index(name="count")
)

fig2 = px.pie(
    segments,
    names="market_segment",
    values="count",
    title="Market Segment Distribution",
    hole=0.5
)

fig2.update_traces(
    textinfo="label+percent+value",
    hovertemplate="%{label}<br>Securities: %{value}<br>Share: %{percent}<extra></extra>"
)

fig2.update_layout(
    template="plotly_white",
    height=400,
    margin=dict(l=30, r=30, t=65, b=30)
)


# --------------------------------------------------
# 5. CHART 3: TRADING SERIES DISTRIBUTION
# --------------------------------------------------

series = (
    df["series"]
    .value_counts()
    .rename_axis("series")
    .reset_index(name="count")
)

fig3 = px.bar(
    series,
    x="series",
    y="count",
    title="Trading Series Distribution",
    text="count",
    labels={
        "series": "Trading Series",
        "count": "Number of Securities"
    }
)

fig3.update_traces(textposition="outside")

fig3.update_layout(
    template="plotly_white",
    height=400,
    margin=dict(l=40, r=30, t=65, b=40)
)


# --------------------------------------------------
# 6. DATA QUALITY SUMMARY
# --------------------------------------------------

quality = pd.DataFrame({
    "Metric": [
        "Total records",
        "Unique symbols",
        "Unique ISINs",
        "Duplicate symbols",
        "Missing cells"
    ],
    "Value": [
        total,
        df["symbol"].nunique(),
        unique_isins,
        duplicate_symbols,
        missing_cells
    ]
})

quality_html = quality.to_html(
    index=False,
    classes="quality-table",
    border=0
)


# --------------------------------------------------
# 7. KEY OBSERVATIONS
# --------------------------------------------------

top_series = series.iloc[0]["series"]
top_series_count = int(series.iloc[0]["count"])

observations = f"""
<ul>
    <li>The dataset contains <strong>{total:,}</strong> securities.</li>
    <li>Main Board accounts for <strong>{main_board:,}</strong>
        securities, while SME accounts for <strong>{sme:,}</strong>.</li>
    <li><strong>{top_series}</strong> is the most common trading series,
        with {top_series_count:,} securities.</li>
    <li>The dataset contains {unique_isins:,} unique ISINs.</li>
    <li>There are {missing_cells:,} missing cells.
        The missing market-lot values belong to SME records.</li>
</ul>
"""


# --------------------------------------------------
# 8. BUILD ONE HTML DASHBOARD
# --------------------------------------------------

chart1_html = pio.to_html(
    fig1,
    full_html=False,
    include_plotlyjs="cdn"
)

chart2_html = pio.to_html(
    fig2,
    full_html=False,
    include_plotlyjs=False
)

chart3_html = pio.to_html(
    fig3,
    full_html=False,
    include_plotlyjs=False
)

dashboard_html = f"""
<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>Equity Intelligence | NSE Dashboard</title>

    <style>
        * {{
            box-sizing: border-box;
        }}

        body {{
            margin: 0;
            padding: 30px;
            background: #f4f6fa;
            color: #202938;
            font-family: Arial, sans-serif;
        }}

        .container {{
            max-width: 1400px;
            margin: auto;
        }}

        header {{
            margin-bottom: 30px;
        }}

        header h1 {{
            margin-bottom: 8px;
            font-size: 30px;
        }}

        header p {{
            color: #64748b;
            margin: 0;
        }}

        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 18px;
            margin-bottom: 24px;
        }}

        .kpi-card, .panel {{
            background: white;
            border-radius: 12px;
            padding: 22px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.04);
        }}

        .kpi-card h2 {{
            font-size: 28px;
            margin: 8px 0;
        }}

        .kpi-card p {{
            color: #64748b;
            margin: 0;
            font-size: 14px;
        }}

        .chart-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }}

        .panel h2 {{
            font-size: 19px;
            margin-top: 0;
        }}

        .wide {{
            grid-column: 1 / -1;
        }}

        .quality-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .quality-table th,
        .quality-table td {{
            padding: 12px;
            border-bottom: 1px solid #e5e7eb;
            text-align: left;
        }}

        .quality-table th {{
            background: #f8fafc;
        }}

        .observations {{
            line-height: 1.9;
        }}

        footer {{
            margin-top: 25px;
            color: #64748b;
            font-size: 12px;
            text-align: center;
        }}

        @media (max-width: 850px) {{
            .kpi-grid {{
                grid-template-columns: repeat(2, 1fr);
            }}

            .chart-grid {{
                grid-template-columns: 1fr;
            }}

            .wide {{
                grid-column: auto;
            }}
        }}

        @media (max-width: 500px) {{
            body {{
                padding: 15px;
            }}

            .kpi-grid {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>

<body>

<div class="container">

    <header>
        <h1>Equity Intelligence Platform</h1>
        <p>NSE Security Master | Exploratory Data Analysis</p>
    </header>

    <section class="kpi-grid">

        <div class="kpi-card">
            <p>Total Securities</p>
            <h2>{total:,}</h2>
        </div>

        <div class="kpi-card">
            <p>Main Board Securities</p>
            <h2>{main_board:,}</h2>
        </div>

        <div class="kpi-card">
            <p>SME Securities</p>
            <h2>{sme:,}</h2>
        </div>

        <div class="kpi-card">
            <p>Unique ISINs</p>
            <h2>{unique_isins:,}</h2>
        </div>

    </section>

    <section class="chart-grid">

        <div class="panel wide">
            {chart1_html}
        </div>

        <div class="panel">
            {chart2_html}
        </div>

        <div class="panel">
            {chart3_html}
        </div>

        <div class="panel">
            <h2>Data Quality Summary</h2>
            {quality_html}
        </div>

        <div class="panel">
            <h2>Key Observations</h2>
            <div class="observations">
                {observations}
            </div>
        </div>

    </section>

    <footer>
        Equity Intelligence Platform | Data source: NSE security master
        | Snapshot-based analysis
    </footer>

</div>

</body>
</html>
"""

OUTPUT_PATH.write_text(dashboard_html, encoding="utf-8")

print("Dashboard generated successfully!")
print(f"Saved to: {OUTPUT_PATH}")
