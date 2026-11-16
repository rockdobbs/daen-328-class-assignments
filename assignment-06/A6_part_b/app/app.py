# Made with the help of AI as per the syllabus

import pandas as pd
import os
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ---------------- CONFIG: edit these values ----------------
DB_NAME = os.environ["POSTGRES_DB"]
DB_USER = os.environ["POSTGRES_USER"]
DB_PASSWORD = os.environ["POSTGRES_PASSWORD"]
DB_HOST = "db"
DB_PORT = "5432"
# ------------------------------------------------------------

st.set_page_config(page_title="EmployeeDB Dashboard", layout="wide")
st.title("EmployeeDB: Workforce Dashboard")


# 1. Create one reusable database engine.
@st.cache_resource
def get_engine():
    connection_url = URL.create(
        drivername="postgresql+psycopg2",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )
    return create_engine(connection_url)


# 2. Cache query results. Filter values are passed separately as parameters.
@st.cache_data(ttl=600)
def run_query(sql, params=None):
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


# 3. Load filter choices and salary bounds from EmployeeDB.
try:
    divisions = run_query(
        "SELECT DISTINCT divtype FROM divisions ORDER BY divtype;"
    )["divtype"].dropna().tolist()

    departments = run_query(
        "SELECT DISTINCT departmentname FROM departments "
        "ORDER BY departmentname;"
    )["departmentname"].dropna().tolist()

    salary_bounds = run_query(
        "SELECT MIN(salary) AS min_salary, MAX(salary) AS max_salary "
        "FROM employeedetails;"
    )
except Exception as exc:
    st.error(
        "Could not connect to EmployeeDB or read the expected tables. "
        "Check the database settings and table/column names."
    )
    st.exception(exc)
    st.stop()

if not divisions:
    st.error("No divisions were found in the divisions table.")
    st.stop()

if salary_bounds.empty or pd.isna(salary_bounds.loc[0, "min_salary"]):
    st.error("No salary records were found in employeedetails.")
    st.stop()

salary_min_db = float(salary_bounds.loc[0, "min_salary"])
salary_max_db = float(salary_bounds.loc[0, "max_salary"])

# 4. Sidebar filters.
st.sidebar.header("Filters")

chosen_divisions = st.sidebar.multiselect(
    "Division",
    options=divisions,
    default=divisions,
)

chosen_department = st.sidebar.selectbox(
    "Department",
    options=["All"] + departments,
    index=0,
)

if salary_min_db < salary_max_db:
    salary_step = max((salary_max_db - salary_min_db) / 100, 1.0)
    chosen_salary_range = st.sidebar.slider(
        "Salary range",
        min_value=salary_min_db,
        max_value=salary_max_db,
        value=(salary_min_db, salary_max_db),
        step=salary_step,
        format="$%.0f",
    )
else:
    chosen_salary_range = (salary_min_db, salary_max_db)
    st.sidebar.caption(f"Salary range: ${salary_min_db:,.0f}")

if not chosen_divisions:
    st.warning("Select at least one division to display dashboard results.")
    st.stop()

# The same filters are applied to every KPI, chart, and the employee table.
# ANY(:divisions) passes the selected division names as a PostgreSQL array.
FILTER_FROM_WHERE = """
    FROM employeedetails e
    JOIN personaldetails p ON e.ssn = p.ssn
    JOIN departments d ON e.departmentid = d.departmentid
    JOIN divisions v ON e.divisionid = v.divisionid
    JOIN jobtitles jt ON e.jobtitleid = jt.jobtitleid
    WHERE v.divtype = ANY(:divisions)
      AND (:department = 'All' OR d.departmentname = :department)
      AND e.salary BETWEEN :salary_min AND :salary_max
"""

params = {
    "divisions": chosen_divisions,
    "department": chosen_department,
    "salary_min": chosen_salary_range[0],
    "salary_max": chosen_salary_range[1],
}

# 5. KPI row.
kpi = run_query(
    """
    SELECT
        COUNT(*) AS headcount,
        AVG(e.salary) AS average_salary,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e.salary) AS median_salary
    """
    + FILTER_FROM_WHERE
    + ";",
    params,
)

k1, k2, k3 = st.columns(3)
headcount = int(kpi.loc[0, "headcount"])
average_salary = kpi.loc[0, "average_salary"]
median_salary = kpi.loc[0, "median_salary"]

k1.metric("Headcount", f"{headcount:,}")
k2.metric(
    "Average salary",
    "N/A" if pd.isna(average_salary) else f"${average_salary:,.2f}",
)
k3.metric(
    "Median salary",
    "N/A" if pd.isna(median_salary) else f"${median_salary:,.2f}",
)

st.divider()

# 6. Headcount by department.
st.subheader("Headcount by Department")
by_department = run_query(
    """
    SELECT d.departmentname, COUNT(*) AS headcount
    """
    + FILTER_FROM_WHERE
    + """
    GROUP BY d.departmentid, d.departmentname
    ORDER BY headcount DESC;
    """,
    params,
)

if by_department.empty:
    st.info("No employees match the selected filters.")
else:
    fig_department = px.bar(
        by_department,
        x="departmentname",
        y="headcount",
        labels={
            "departmentname": "Department",
            "headcount": "Number of employees",
        },
        title="Employee Headcount by Department",
    )
    st.plotly_chart(fig_department, width="stretch")

# 7. Salary distribution by division.
st.subheader("Salary Distribution by Division")
division_salaries = run_query(
    """
    SELECT v.divtype, e.salary
    """
    + FILTER_FROM_WHERE
    + """
    ORDER BY v.divtype;
    """,
    params,
)

if division_salaries.empty:
    st.info("No salary records match the selected filters.")
else:
    fig_box = px.box(
        division_salaries,
        x="divtype",
        y="salary",
        points="outliers",
        labels={
            "divtype": "Division",
            "salary": "Salary ($)",
        },
        title="Salary Distribution by Division",
    )
    st.plotly_chart(fig_box, width="stretch")

# 8. Average salary by age band. Age is calculated in SQL from birthdate.
st.subheader("Average Salary by Age Band")
age_salary = run_query(
    """
    WITH employee_ages AS (
        SELECT
            e.salary,
            EXTRACT(YEAR FROM AGE(CURRENT_DATE, p.birthdate))::int AS age
    """
    + FILTER_FROM_WHERE
    + """
        AND p.birthdate IS NOT NULL
    )
    SELECT
        CASE
            WHEN age < 30 THEN 'Under 30'
            WHEN age BETWEEN 30 AND 39 THEN '30-39'
            WHEN age BETWEEN 40 AND 49 THEN '40-49'
            WHEN age BETWEEN 50 AND 59 THEN '50-59'
            ELSE '60+'
        END AS age_band,
        AVG(salary) AS average_salary,
        COUNT(*) AS employee_count
    FROM employee_ages
    GROUP BY age_band;
    """,
    params,
)

age_order = ["Under 30", "30-39", "40-49", "50-59", "60+"]
age_salary = (
    age_salary.set_index("age_band")
    .reindex(age_order)
    .rename_axis("age_band")
    .reset_index()
)
age_salary["employee_count"] = age_salary["employee_count"].fillna(0).astype(int)

if age_salary["average_salary"].notna().any():
    fig_age = px.bar(
        age_salary,
        x="age_band",
        y="average_salary",
        text="employee_count",
        category_orders={"age_band": age_order},
        labels={
            "age_band": "Age band",
            "average_salary": "Average salary ($)",
            "employee_count": "Employees",
        },
        title="Average Salary by Age Band (Employee Count Shown on Bars)",
        hover_data={"employee_count": True, "average_salary": ":,.2f"},
    )
    fig_age.update_traces(texttemplate="%{text:,} employees", textposition="outside")
    st.plotly_chart(fig_age, width="stretch")
else:
    st.info("No employees with a recorded birthdate match these filters.")

# 9. Top 10 job titles by average salary.
st.subheader("Top 10 Job Titles by Average Salary")
top_jobs = run_query(
    """
    SELECT
        jt.jobtitle,
        AVG(e.salary) AS average_salary
    """
    + FILTER_FROM_WHERE
    + """
    GROUP BY jt.jobtitleid, jt.jobtitle
    ORDER BY average_salary DESC
    LIMIT 10;
    """,
    params,
)

if top_jobs.empty:
    st.info("No job titles match the selected filters.")
else:
    fig_jobs = px.bar(
        top_jobs.sort_values("average_salary", ascending=True),
        x="average_salary",
        y="jobtitle",
        orientation="h",
        labels={
            "average_salary": "Average salary ($)",
            "jobtitle": "Job title",
        },
        title="Top 10 Job Titles by Average Salary",
    )
    st.plotly_chart(fig_jobs, width="stretch")

# 10. Employee detail table.
with st.expander("View Employees"):
    employee_table = run_query(
        """
        SELECT
            p.name,
            jt.jobtitle,
            d.departmentname,
            v.divtype,
            e.salary
        """
        + FILTER_FROM_WHERE
        + """
        ORDER BY e.salary DESC;
        """,
        params,
    )
    st.dataframe(employee_table, width="stretch", hide_index=True)
