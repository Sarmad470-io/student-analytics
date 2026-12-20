import base64
import json
from datetime import datetime
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore

# --- 1. Page Setup ---
st.set_page_config(page_title="Student Analytics", layout="wide")
st.set_page_config(page_title="Parhai Ka Meezan", page_icon="⚖️", layout="wide")
st.markdown("""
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
""", unsafe_allow_html=True)


def set_background(image_file):
    with open(image_file, "rb") as f:
        encoded = base64.b64encode(f.read()).decode()
    st.markdown(f"""
        <style>
        .stApp {{
            background-image: linear-gradient(rgba(248, 250, 252, 0.86), rgba(248, 250, 252, 0.86)),
                              url("data:image/jpeg;base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
        }}
        </style>
    """, unsafe_allow_html=True)

set_background("bg.jpg")
c_title, c_toon = st.columns([4, 1])
with c_title:
    st.title("⚖️ Parhai Ka Meezan")
    st.caption("Student Performance & Attendance Analytics")
with c_toon:
    st.image("https://giphy.com", width=110)


# --- 2. Connect to Firebase ---
@st.cache_resource
def init_firestore():
    if not firebase_admin._apps:
        if "firebase" in st.secrets:
            cred = credentials.Certificate(dict(st.secrets["firebase"]))
        else:
            cred = credentials.Certificate("serviceAccountKey.json")
        firebase_admin.initialize_app(cred)
    return firestore.client()


# --- 3. File Upload Section ---
col1, col2 = st.columns(2)
with col1:
    att_file = st.file_uploader("Upload attendance.csv", type=["csv"])
with col2:
    grd_file = st.file_uploader("Upload grades.csv", type=["csv"])

if att_file and grd_file:
    # Load & Clean Data
    attendance_df = pd.read_csv(att_file).drop_duplicates(subset=["Roll_No"])
    grades_df = pd.read_csv(grd_file).drop_duplicates(subset=["Roll_No"])

    attendance_df["Classes_Attended"] = attendance_df["Classes_Attended"].fillna(0)
    grades_df = grades_df.fillna(0)

    data = pd.merge(attendance_df, grades_df, on="Roll_No")

    # Calculations & At-Risk Flagging
    data["Attendance_%"] = ((data["Classes_Attended"] / data["Total_Classes"]) * 100).round(1)
    data["Total_Marks"] = (
        data["Quiz_10"] + data["Assignment_10"] + data["Midterm_30"] + data["Final_50"]
    )
    conditions = (data["Attendance_%"] < 75) | (data["Total_Marks"] < 50)
    data["Status"] = np.where(conditions, "AT-RISK", "Safe")

    # Descriptive Statistics
    mean_marks = round(float(np.mean(data["Total_Marks"])), 2)
    median_marks = round(float(np.median(data["Total_Marks"])), 2)
    std_marks = round(float(np.std(data["Total_Marks"])), 2)
    mean_attendance = round(float(np.mean(data["Attendance_%"])), 2)
    correlation = round(float(data["Attendance_%"].corr(data["Total_Marks"])), 2)
    at_risk_students = data[data["Status"] == "AT-RISK"]

    # Summary Metrics
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Average Marks", f"{mean_marks} / 100")
    m2.metric("Median Marks", f"{median_marks} / 100")
    m3.metric("Average Attendance", f"{mean_attendance}%")
    m4.metric("At-Risk Students", f"{len(at_risk_students)} / {len(data)}")

    # At-Risk Table
    st.subheader("At-Risk Students Alert")
    st.dataframe(
        at_risk_students[["Roll_No", "Student_Name", "Attendance_%", "Total_Marks", "Status"]],
        use_container_width=True,
    )

    # Charts
    c1, c2 = st.columns(2)
    colors = ["red" if status == "AT-RISK" else "green" for status in data["Status"]]

    with c1:
        fig1, ax1 = plt.subplots(figsize=(7, 4.5))
        ax1.scatter(data["Attendance_%"], data["Total_Marks"], color=colors, s=100)
        ax1.axvline(x=75, color="orange", linestyle="--", label="75% Attendance Limit")
        ax1.axhline(y=50, color="blue", linestyle="--", label="50 Passing Marks")
        ax1.set_title("Attendance Percentage vs. Total Marks")
        ax1.set_xlabel("Attendance (%)")
        ax1.set_ylabel("Total Marks (out of 100)")
        ax1.legend()
        ax1.grid(True)
        st.pyplot(fig1)

    with c2:
        fig2, ax2 = plt.subplots(figsize=(7, 4.5))
        ax2.bar(data["Student_Name"], data["Total_Marks"], color=colors)
        ax2.axhline(y=50, color="black", linestyle="--", label="Passing Threshold (50)")
        ax2.set_title("Student Academic Performance Overview")
        ax2.set_xlabel("Student Name")
        ax2.set_ylabel("Total Marks")
        plt.setp(ax2.get_xticklabels(), rotation=30, ha="right")
        ax2.legend()
        st.pyplot(fig2)

    # Save to Firebase Button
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
else:
    st.info("Upload both CSV files above to see the dashboard and save to Firebase.")
