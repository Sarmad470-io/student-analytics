import base64
from datetime import datetime
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

# ---------------------------------------------------------
# 1. Page Setup & Styling
# ---------------------------------------------------------
st.set_page_config(page_title="Parhai Ka Meezan", page_icon="⚖️", layout="wide")

st.markdown(
    """
    <div style="
        background: rgba(255, 255, 255, 0.88);
        padding: 20px 28px;
        border-radius: 14px;
        border-left: 6px solid #0F766E;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        margin-bottom: 20px;
    ">
        <h1 style="margin: 0; color: #0F172A; font-size: 2.2rem;">⚖️ Parhai Ka Meezan</h1>
        <p style="margin: 6px 0 0 0; color: #475569; font-size: 1.05rem;">
            Student Performance & Attendance Analytics
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)


def set_background(image_path: str) -> None:
    """Set a soft background image if the file exists."""
    if not Path(image_path).exists():
        return
    encoded = base64.b64encode(Path(image_path).read_bytes()).decode()
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: linear-gradient(rgba(248, 250, 252, 0.86), rgba(248, 250, 252, 0.86)),
                              url("data:image/jpeg;base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


set_background("bg.jpg")
if Path("cartoon.png").exists():
    st.image("cartoon.png", width=130)


# ---------------------------------------------------------
# 2. Connect to Firebase
# ---------------------------------------------------------
@st.cache_resource
def get_db():
    """Initialize Firebase once and return the Firestore client."""
    if not firebase_admin._apps:
        if "firebase" in st.secrets:
            cred = credentials.Certificate(dict(st.secrets["firebase"]))
        else:
            cred = credentials.Certificate("serviceAccountKey.json")
        firebase_admin.initialize_app(cred)
    return firestore.client()


db = get_db()


# ---------------------------------------------------------
# 3. Helper Functions for Data & Charts
# ---------------------------------------------------------
def load_and_prepare_data(att_file, grd_file) -> pd.DataFrame:
    """Clean CSVs, merge them, and calculate totals and risk status."""
    attendance = pd.read_csv(att_file).drop_duplicates(subset=["Roll_No"])
    grades = pd.read_csv(grd_file).drop_duplicates(subset=["Roll_No"])

    attendance["Classes_Attended"] = attendance["Classes_Attended"].fillna(0)
    grades = grades.fillna(0)

    df = pd.merge(attendance, grades, on="Roll_No")
    df["Attendance_%"] = ((df["Classes_Attended"] / df["Total_Classes"]) * 100).round(1)
    df["Total_Marks"] = (
        df["Quiz_10"] + df["Assignment_10"] + df["Midterm_30"] + df["Final_50"]
    )

    at_risk = (df["Attendance_%"] < 75) | (df["Total_Marks"] < 50)
    df["Status"] = np.where(at_risk, "AT-RISK", "Safe")
    return df


def make_scatter_chart(df: pd.DataFrame, colors: list[str]):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(df["Attendance_%"], df["Total_Marks"], color=colors, s=100)
    ax.axvline(x=75, color="orange", linestyle="--", label="75% Attendance Limit")
    ax.axhline(y=50, color="blue", linestyle="--", label="50 Passing Marks")
    ax.set_title("Attendance Percentage vs. Total Marks")
    ax.set_xlabel("Attendance (%)")
    ax.set_ylabel("Total Marks (out of 100)")
    ax.legend()
    ax.grid(True)
    return fig


def make_bar_chart(df: pd.DataFrame, colors: list[str]):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(df["Student_Name"], df["Total_Marks"], color=colors)
    ax.axhline(y=50, color="black", linestyle="--", label="Passing Threshold (50)")
    ax.set_title("Student Academic Performance Overview")
    ax.set_xlabel("Student Name")
    ax.set_ylabel("Total Marks")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.legend()
    return fig


# ---------------------------------------------------------
# 4. Upload Files
# ---------------------------------------------------------
col1, col2 = st.columns(2)
with col1:
    att_file = st.file_uploader("Upload attendance.csv", type=["csv"])
with col2:
    grd_file = st.file_uploader("Upload grades.csv", type=["csv"])

if not (att_file and grd_file):
    st.info("Upload both CSV files above to see the dashboard and save to Firebase.")
    st.stop()


# ---------------------------------------------------------
# 5. Analyze Data & Show Dashboard
# ---------------------------------------------------------
data = load_and_prepare_data(att_file, grd_file)
at_risk_students = data[data["Status"] == "AT-RISK"]

mean_marks = round(float(np.mean(data["Total_Marks"])), 2)
median_marks = round(float(np.median(data["Total_Marks"])), 2)
std_marks = round(float(np.std(data["Total_Marks"])), 2)
mean_attendance = round(float(np.mean(data["Attendance_%"])), 2)
correlation = round(float(data["Attendance_%"].corr(data["Total_Marks"])), 2)

# Top KPI cards
m1, m2, m3, m4 = st.columns(4)
m1.metric("Average Marks", f"{mean_marks} / 100")
m2.metric("Median Marks", f"{median_marks} / 100")
m3.metric("Average Attendance", f"{mean_attendance}%")
m4.metric("At-Risk Students", f"{len(at_risk_students)} / {len(data)}")

# At-risk table
st.subheader("At-Risk Students Alert")
st.dataframe(
    at_risk_students[["Roll_No", "Student_Name", "Attendance_%", "Total_Marks", "Status"]],
    use_container_width=True,
)

# Charts
colors = ["red" if status == "AT-RISK" else "green" for status in data["Status"]]
c1, c2 = st.columns(2)
with c1:
    st.pyplot(make_scatter_chart(data, colors))
with c2:
    st.pyplot(make_bar_chart(data, colors))


# ---------------------------------------------------------
# 6. Save Report to Firebase
# ---------------------------------------------------------
summary_dict = {
    "Total_Students": int(len(data)),
    "At_Risk_Count": int(len(at_risk_students)),
    "Class_Average_Marks": mean_marks,
    "Class_Median_Marks": median_marks,
    "Marks_Std_Dev": std_marks,
    "Average_Attendance_%": mean_attendance,
    "Attendance_Grade_Correlation": correlation,
    "Saved_At": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
}

st.divider()
if st.button("Save Report to Firebase", type="primary"):
    doc_ref = db.collection("lab_reports").document()
    doc_ref.set({
        "summary": summary_dict,
        "students": data.to_dict(orient="records"),
    })
    st.success(f"Report saved to Firebase! Document ID: {doc_ref.id}")
```[cite: 1]

### Why this is easier to read
* **Small functions:** Data cleaning and chart creation are split out so you don't have to scroll through one giant `if` block[cite: 1].
* **Early stop (`st.stop()`):** Handles missing files right away, reducing indentation for the rest of the app[cite: 1].
* **Unused import removed:** Dropped `json` since it wasn't being used[cite: 1].