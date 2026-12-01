# Care Transition Efficiency and Placement Outcome Analytics

Measuring how efficiently children move through the Unaccompanied Alien Children (UAC) care pipeline, from CBP custody to HHS care to sponsor placement, and finding where delays build up.

**Tools:** Python (pandas, matplotlib, seaborn), Google Colab, Streamlit (Plotly), Power BI

## Business problem
Counts of children in custody are monitored, but process efficiency is not. This project answers four questions:
- How efficiently are children transferred from CBP to HHS?
- Are discharges keeping pace with inflows?
- When and where do care backlogs build up?
- Are placement outcomes improving or getting worse over time?

## Data
HHS UAC Program daily report, 12 January 2023 to 21 December 2025.

| Column | Meaning |
|---|---|
| Date | Reporting date |
| Children apprehended and placed in CBP custody | Daily intake |
| Children in CBP custody | Active CBP care load |
| Children transferred out of CBP custody | Flow into HHS care |
| Children in HHS Care | Active HHS care load |
| Children discharged from HHS Care | Placements with sponsors |

**Cleaning:** removed 450 blank rows, converted text dates (stored newest first) and the HHS care column ("2,484") to proper types. 720 reporting days remain, with no duplicates, missing values or negative counts. The report covers **Sunday to Thursday only** (Friday has 2 rows, Saturday none), so all ratios are per reporting day.

## Approach
1. Modelled the system as a pipeline: CBP custody → HHS care → sponsor placement.
2. Built five process KPIs:

| KPI | Definition |
|---|---|
| Transfer Efficiency Ratio | Transfers ÷ children in CBP custody |
| Discharge Effectiveness | Discharges ÷ children in HHS care |
| Pipeline Throughput | Discharges ÷ apprehensions (also by stage) |
| Backlog Accumulation Rate | Transfers into HHS minus discharges, per day |
| Outcome Stability Score | 1 − coefficient of variation of daily discharge effectiveness in a month (0 to 1) |

3. Found sustained backlogs (14-day net inflow above zero), stagnation, sudden drops in discharges (more than 40% fall) and weekday patterns.
4. Built a Streamlit dashboard and a Power BI dashboard on the same metrics.

## Key findings
- **CBP to HHS transfers work well.** In all 36 months, transfers were higher than apprehensions, so CBP custody never built a backlog. About 70% of the CBP count was transferred on an average day.
- **The pressure point is HHS care.** In 13 of 36 months, inflow exceeded discharges (8 of them between February and December 2024). The longest build-up ran from **1 October 2024 to 1 January 2025 (63 reporting days)**.
- **Placement slowed sharply in 2025.** Daily discharge effectiveness fell from 3.3% (2023) and 2.9% (2024) to **0.9% (2025)**. As a rough indicator, implied time in care rose from about 30 days to about 111 days.
- **Outcomes became less stable.** Monthly stability was 0.73 to 0.84 from February 2023 to January 2025, then fell to **0.37 in February 2025 and 0.14 in March 2025**. On 40 reporting days the 14-day average of discharges fell by more than 40%.
- **The system shrank in 2025.** Apprehensions fell to about 13 per reporting day (from 148 in 2024), and children in HHS care fell from a peak of 11,516 (20 December 2023) to about 2,500.

## Recommendations
1. Monitor discharge effectiveness weekly, with an alert below 1% per day.
2. Flag any period where transfers into HHS exceed discharges for more than a month and review sponsor vetting and case management at that point.
3. Study the February to December 2025 slowdown.
4. Record each child's entry and exit dates, so real time in care can be measured.
5. Include Friday and Saturday in the daily report.

## Limitations
- Daily aggregate counts only, so the results show how well the process moves, not why.
- Sunday to Thursday reporting, so weekend processing cannot be compared.
- 2025 counts are small, which makes ratios volatile.
- Implied time in care is a rough estimate based on a steady-state assumption.
- The stability score is defined for this project and is not an official statistic.

## Power BI dashboard
![Pipeline overview](images/uac_pipeline_overview.png)
![Efficiency and outcomes](images/uac_efficiency_and_outcomes.png)
![Bottleneck detection](images/uac_bottleneck_detection.png)

## Streamlit dashboard
Six pages: overview with threshold alerts, pipeline flow, efficiency, bottlenecks, outcome trends and summary. Users can choose a date range and rolling window, toggle metrics and set alert thresholds.

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app reads `data/HHS_Unaccompanied_Alien_Children_Program.csv`, so keep the data folder next to `app.py`.

![Overview](images/hhs_stream_overview.png)
![Pipeline flow](images/hhs_stream_pipeline.png)
![Efficiency](images/hhs_stream_efficiency.png)
![Bottlenecks](images/hhs_stream_bottlenecks.png)
![Outcome trends](images/hhs_stream_outcometrends.png)
![Summary](images/hhs_stream_summary.png)

## Documents
- [Executive summary](docs/Executive_Summary.pdf)
- [Research paper](docs/Research_Paper.pdf)

## Repository structure
```
├── notebooks/UAC_Care_Transition_Analytics.ipynb
├── data/HHS_Unaccompanied_Alien_Children_Program.csv
├── dashboard/UAC_Dashboard.pbix
├── docs/                 # Executive_Summary.pdf, Research_Paper.pdf
├── images/               # Power BI and Streamlit screenshots
├── app.py                # Streamlit app
├── requirements.txt
└── README.md
```

## How to run the notebook
Upload the CSV to Google Drive, open the notebook in Google Colab, set `PATH` in the first code cell to the file's location, and run all cells.

## Author
Aman Deshmukh
