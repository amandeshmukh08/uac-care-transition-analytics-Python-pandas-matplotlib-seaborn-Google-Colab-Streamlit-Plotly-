"""Care Transition Efficiency and Placement Outcome Analytics (UAC program).
Run:  streamlit run app.py
Put the CSV in a folder named data:  data/HHS_Unaccompanied_Alien_Children_Program.csv
"""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Care Transition Analytics", layout="wide")
DATA = Path(__file__).parent / "data" / "HHS_Unaccompanied_Alien_Children_Program.csv"
COLS = ["Intake", "CBP_Custody", "Transferred", "HHS_Care", "Discharged"]


@st.cache_data
def load():
    d = pd.read_csv(DATA)
    d.columns = ["Date"] + COLS
    d = d.dropna(how="all")
    d["Date"] = pd.to_datetime(d["Date"])
    d["HHS_Care"] = pd.to_numeric(d["HHS_Care"].astype(str).str.replace(",", ""))
    d[COLS] = d[COLS].astype(int)
    d = d.sort_values("Date").reset_index(drop=True)
    d["TER"] = d["Transferred"] / d["CBP_Custody"]      # Transfer Efficiency Ratio
    d["DE"] = d["Discharged"] / d["HHS_Care"]           # Discharge Effectiveness
    d["NetCBP"] = d["Intake"] - d["Transferred"]        # > 0: CBP queue grows
    d["NetHHS"] = d["Transferred"] - d["Discharged"]    # > 0: HHS care load grows
    return d


def add_rolling(d, w):
    """Rolling metrics on the full history, so the start of a selected range is not blank."""
    d = d.copy()
    d["TER_r"] = d["TER"].rolling(w).mean()
    d["DE_r"] = d["DE"].rolling(w).mean() * 100
    d["Thr_r"] = d["Discharged"].rolling(w).sum() / d["Intake"].rolling(w).sum().replace(0, np.nan)
    d["Net_r"] = d["NetHHS"].rolling(w).sum()
    d["HHS_chg"] = d["HHS_Care"].pct_change(14).abs()
    d14 = d["Discharged"].rolling(14).mean()
    d["DischargeChange"] = d14 / d14.shift(14) - 1
    return d


def kpis(g):
    de = g["DE"]
    return {
        "ter": g["TER"].mean(),
        "de": de.mean() * 100,
        "thr": g["Discharged"].sum() / max(g["Intake"].sum(), 1),
        "backlog": g["NetHHS"].mean(),
        "stab": float(np.clip(1 - de.std() / de.mean(), 0, 1)) if len(g) > 1 else np.nan,
    }


def sustained_runs(g):
    pos = g["Net_r"] > 0
    grp = (pos != pos.shift()).cumsum()
    runs = [(x["Date"].iloc[0].date(), x["Date"].iloc[-1].date(), len(x)) for _, x in g[pos].groupby(grp[pos])]
    return pd.DataFrame(runs, columns=["Start", "End", "Reporting days"]).sort_values("Reporting days", ascending=False)


def current_streak(g):
    pos = (g["Net_r"] > 0).tolist()
    n = 0
    for v in reversed(pos):
        if not v:
            break
        n += 1
    return n


# ---- app ----
full = load()
st.sidebar.title("Care Transition Analytics")
page = st.sidebar.radio("Page", ["Overview", "Pipeline flow", "Efficiency", "Bottlenecks", "Outcome trends", "Summary"])

lo, hi = full["Date"].min().date(), full["Date"].max().date()
rng = st.sidebar.date_input("Date range", (lo, hi), min_value=lo, max_value=hi)
if len(rng) != 2:
    st.info("Select both a start and an end date.")
    st.stop()
w = st.sidebar.select_slider("Rolling window (reporting days)", [7, 14, 30], value=14)
metrics = st.sidebar.multiselect("Efficiency metrics to show",
                                 ["Transfer Efficiency Ratio", "Discharge Effectiveness (%)", "Pipeline Throughput"],
                                 default=["Transfer Efficiency Ratio", "Discharge Effectiveness (%)"])
st.sidebar.subheader("Alert thresholds")
t_ter = st.sidebar.slider("Transfer efficiency below", 0.2, 1.0, 0.5, 0.05)
t_de = st.sidebar.slider("Discharge effectiveness below (% per day)", 0.5, 5.0, 1.0, 0.1)
t_run = st.sidebar.slider("Backlog streak above (reporting days)", 5, 60, 30, 5)
st.sidebar.caption("Data covers Sunday to Thursday reporting days only. Ratios are per reporting day.")

data = add_rolling(full, w)
sel = data[(data["Date"].dt.date >= rng[0]) & (data["Date"].dt.date <= rng[1])].reset_index(drop=True)
if sel.empty:
    st.warning("No reporting days in this range.")
    st.stop()
sel["Month"] = sel["Date"].dt.to_period("M").astype(str)
k = kpis(sel)

if page == "Overview":
    st.title("Care transition efficiency and placement outcomes")
    st.caption(f"{rng[0]} to {rng[1]} | {len(sel)} reporting days")
    a, b, c, d, e = st.columns(5)
    a.metric("Transfer efficiency", f"{k['ter']:.2f}")
    b.metric("Discharge effectiveness", f"{k['de']:.2f}% / day")
    c.metric("Pipeline throughput", f"{k['thr']:.2f}")
    d.metric("Backlog rate (HHS)", f"{k['backlog']:+.1f} / day")
    e.metric("Outcome stability", f"{k['stab']:.2f}")
    st.subheader("Alerts (latest day in range)")
    last = sel.iloc[-1]
    streak = current_streak(sel)
    for ok, bad, good in [
        (pd.isna(last["TER_r"]) or last["TER_r"] >= t_ter,
         f"Transfer efficiency {last['TER_r']:.2f} is below {t_ter:.2f}", "Transfer efficiency is above the threshold"),
        (pd.isna(last["DE_r"]) or last["DE_r"] >= t_de,
         f"Discharge effectiveness {last['DE_r']:.2f}% is below {t_de:.1f}%", "Discharge effectiveness is above the threshold"),
        (streak < t_run, f"HHS inflow has exceeded discharges for {streak} reporting days (limit {t_run})",
         f"No sustained backlog (current streak {streak} reporting days)")]:
        (st.success if ok else st.error)(good if ok else bad)
    l, r = st.columns(2)
    l.plotly_chart(px.line(sel, x="Date", y=["HHS_Care"], title="Children in HHS care"), use_container_width=True)
    r.plotly_chart(px.line(sel, x="Date", y=["CBP_Custody"], title="Children in CBP custody"), use_container_width=True)

elif page == "Pipeline flow":
    st.title("Care pipeline flow")
    tot = [sel["Intake"].sum(), sel["Transferred"].sum(), sel["Discharged"].sum()]
    fig = go.Figure(go.Sankey(
        node=dict(label=["Apprehended", "CBP custody", "HHS care", "Sponsor placement"], pad=28, thickness=22),
        link=dict(source=[0, 1, 2], target=[1, 2, 3], value=tot,
                  label=[f"{v:,} children" for v in tot])))
    fig.update_layout(title="Total flow in the selected range", height=380)
    st.plotly_chart(fig, use_container_width=True)
    a, b, c = st.columns(3)
    a.metric("CBP stage: transfers / apprehensions", f"{tot[1] / max(tot[0], 1):.2f}")
    b.metric("HHS stage: discharges / transfers", f"{tot[2] / max(tot[1], 1):.2f}")
    c.metric("End to end: discharges / apprehensions", f"{tot[2] / max(tot[0], 1):.2f}")
    st.caption("A stage value above 1 means more children left the stage than entered it, so it is shrinking.")
    flows = sel.melt("Date", ["Intake", "Transferred", "Discharged"], var_name="Flow", value_name="Children")
    flows["Children"] = flows.groupby("Flow")["Children"].transform(lambda s: s.rolling(w, min_periods=1).mean())
    st.plotly_chart(px.line(flows, x="Date", y="Children", color="Flow",
                            title=f"Daily flows ({w} reporting-day average)"), use_container_width=True)

elif page == "Efficiency":
    st.title("Transfer and discharge efficiency")
    if not metrics:
        st.info("Choose at least one metric in the sidebar.")
    spec = {"Transfer Efficiency Ratio": ("TER_r", t_ter, "Threshold"),
            "Discharge Effectiveness (%)": ("DE_r", t_de, "Threshold"),
            "Pipeline Throughput": ("Thr_r", 1.0, "1.0 = entries equal exits")}
    for m in metrics:
        col, thr, lab = spec[m]
        fig = px.line(sel, x="Date", y=col, title=f"{m} ({w} reporting-day average)")
        fig.add_hline(y=thr, line_dash="dash", line_color="red", annotation_text=lab)
        if m != "Pipeline Throughput":
            bad = sel[sel[col] < thr]
            fig.add_trace(go.Scatter(x=bad["Date"], y=bad[col], mode="markers", name="Below threshold",
                                     marker=dict(color="red", size=5)))
        st.plotly_chart(fig, use_container_width=True)
    yr = sel.assign(Year=sel["Date"].dt.year).groupby("Year").agg(
        TER=("TER", "mean"), DE=("DE", lambda s: s.mean() * 100)).round(3)
    yr["Implied days in care (rough)"] = (100 / yr["DE"]).round(0)
    st.subheader("By year")
    st.dataframe(yr)

elif page == "Bottlenecks":
    st.title("Bottleneck detection")
    mo = sel.groupby("Month").agg(NetHHS=("NetHHS", "mean"), NetCBP=("NetCBP", "mean")).reset_index()
    mo["State"] = np.where(mo["NetHHS"] > 0, "Backlog growing", "Backlog shrinking")
    st.plotly_chart(px.bar(mo, x="Month", y="NetHHS", color="State",
                           color_discrete_map={"Backlog growing": "#d62728", "Backlog shrinking": "#2ca02c"},
                           title="HHS stage: average daily transfers in minus discharges out"),
                    use_container_width=True)
    st.plotly_chart(px.bar(mo, x="Month", y="NetCBP", title="CBP stage: average daily apprehensions minus transfers"),
                    use_container_width=True)
    fig = px.line(sel, x="Date", y="Net_r", title=f"Net inflow into HHS care ({w} reporting-day sum)")
    fig.add_hline(y=0, line_color="gray")
    st.plotly_chart(fig, use_container_width=True)
    runs = sustained_runs(sel)
    st.subheader("Longest sustained build-ups")
    st.dataframe(runs.head(5), hide_index=True)
    stag = (sel["HHS_chg"] < 0.02).mean() * 100
    st.metric("Reporting days in stagnation", f"{stag:.1f}%",
              help="HHS care load changed by less than 2% over the previous 14 reporting days")

elif page == "Outcome trends":
    st.title("Placement outcome trends")
    mo = sel.groupby("Month").agg(Discharged=("Discharged", "mean"), Transferred=("Transferred", "mean"),
                                  DE=("DE", "mean"), DEsd=("DE", "std")).reset_index()
    mo["Stability"] = (1 - mo["DEsd"] / mo["DE"]).clip(0, 1)
    st.plotly_chart(px.line(mo, x="Month", y=["Discharged", "Transferred"], markers=True,
                            title="Average children per reporting day"), use_container_width=True)
    st.plotly_chart(px.bar(mo, x="Month", y="Stability", title="Monthly Outcome Stability Score (1 = steady)"),
                    use_container_width=True)
    drops = sel[sel["DischargeChange"] < -0.4][["Date", "DischargeChange"]].copy()
    drops["Fall vs previous 14 days"] = (drops["DischargeChange"] * 100).round(0).astype(int).astype(str) + "%"
    st.subheader("Sudden drops in discharges")
    st.caption(f"{len(drops)} reporting days where the 14-day average fell by more than 40%")
    if not drops.empty:
        st.dataframe(drops.sort_values("DischargeChange").head(10)[["Date", "Fall vs previous 14 days"]],
                     hide_index=True)

else:
    st.title("Summary")
    st.markdown("""
- **CBP to HHS transfers work well.** In all 36 months, average daily transfers were higher than apprehensions, so CBP custody did not build a backlog.
- **The pressure point is HHS care.** In 13 of 36 months inflow exceeded discharges. The longest build-up ran from 1 Oct 2024 to 1 Jan 2025 (63 reporting days).
- **Placement speed fell in 2025.** Daily discharge effectiveness dropped from about 3% (2023 and 2024) to 0.9%, which implies much longer time in care, and monthly stability fell to 0.14 in March 2025.
- **Volumes collapsed in 2025.** About 13 apprehensions per reporting day, against 118 in 2023 and 148 in 2024, so 2025 ratios rest on small numbers.
- **Limits.** Daily aggregate counts only, Sunday to Thursday reporting, and a rough implied time in care. The results describe process efficiency, not causes.
""")
    st.caption("Figures above cover the full period. Use the sidebar date range to explore other windows.")
