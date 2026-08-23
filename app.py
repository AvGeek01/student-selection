try:
    import streamlit as st  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - handled when the app is not installed in the local env
    st = None

import pandas as pd
import numpy as np
import re
from difflib import get_close_matches

if st is None:
    raise ImportError("The 'streamlit' package is required to run this app. Install it with: pip install streamlit")


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Student Selection Dashboard",
    layout="wide"
)


# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown(
    """
    <style>
        .main-title {
            font-size: 2.4rem;
            font-weight: 700;
            margin-bottom: 0.2rem;
        }

        .subtitle {
            color: #777;
            font-size: 1.05rem;
            margin-bottom: 1.5rem;
        }

        .metric-card {
            padding: 15px;
            border-radius: 10px;
        }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# TITLE
# ============================================================

st.markdown(
    '<div class="main-title"> Student Selection Dashboard</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Upload student data, automatically clean it, filter candidates, '
    'and manage student eligibility in real time.'
    '</div>',
    unsafe_allow_html=True
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def normalize_column_name(column):
    """
    Convert column names into a consistent format.
    """

    column = str(column).strip().lower()

    column = re.sub(r"[^a-z0-9]+", "_", column)

    column = column.strip("_")

    return column


def standardize_columns(df):
    """
    Standardize column names and map common variations
    to the required schema.
    """

    df = df.copy()

    df.columns = [normalize_column_name(col) for col in df.columns]

    column_mapping = {
        "student_name": "name",
        "student": "name",
        "full_name": "name",

        "sex": "gender",

        "academic_grade": "grade",
        "class": "grade",
        "standard": "grade",

        "mathematics": "math",
        "maths": "math",

        "science_marks": "science",

        "english_marks": "english",

        "total_marks": "total",
        "total_score": "total",
        "score": "total"
    }

    df.rename(columns=column_mapping, inplace=True)

    return df


def clean_text(value):
    """
    Basic text cleaning.
    """

    if pd.isna(value):
        return np.nan

    value = str(value).strip()

    # Strip surrounding quote characters (single or double) from names
    value = value.strip("\"'")

    # Collapse internal whitespace
    value = re.sub(r"\s+", " ", value)

    # Strip again in case quotes had surrounding spaces
    value = value.strip()

    return value


def fix_gender(value):
    """
    Standardize common gender typos/abbreviations.

    Returns "__INVALID__" for numeric values or inputs that cannot
    be meaningfully mapped to a gender, so the caller can drop those rows.
    """

    if pd.isna(value):
        return "Unknown"

    value = clean_text(value)

    # Reject purely numeric values (e.g. 1, 2, 0)
    try:
        float(value)
        return "__INVALID__"
    except ValueError:
        pass

    value_lower = value.lower()

    gender_map = {
        "m": "Male",
        "male": "Male",
        "man": "Male",
        "mal": "Male",
        "maale": "Male",
        "malee": "Male",

        "f": "Female",
        "female": "Female",
        "woman": "Female",
        "femal": "Female",
        "femle": "Female",
        "feemale": "Female",

        "o": "Other",
        "other": "Other"
    }

    if value_lower in gender_map:
        return gender_map[value_lower]

    # Fuzzy matching for small spelling mistakes
    choices = ["male", "female", "other"]

    match = get_close_matches(
        value_lower,
        choices,
        n=1,
        cutoff=0.70
    )

    if match:
        return match[0].capitalize()

    # Cannot resolve — flag as invalid
    return "__INVALID__"


def fix_grade(value):
    """
    Standardize grade values.

    Examples:
        10
        10th
        Grade 10
        grade-10

    become:
        Grade 10
    """

    if pd.isna(value):
        return "Unknown"

    value = clean_text(value)

    match = re.search(r"(\d+)", str(value))

    if match:
        return f"Grade {match.group(1)}"

    return value.title()


def clean_numeric_column(series):
    """
    Convert numeric values while handling:
    - commas
    - extra text
    - blanks
    - invalid values
    """

    series = series.astype(str)

    series = (
        series
        .str.replace(",", "", regex=False)
        .str.extract(r"(-?\d+(?:\.\d+)?)")[0]
    )

    return pd.to_numeric(series, errors="coerce")


def clean_student_data(df):
    """
    Complete student data cleaning pipeline.
    """

    df = df.copy()

    cleaning_report = {
        "initial_rows": len(df),
        "duplicates_removed": 0,
        "missing_values_filled": 0,
        "invalid_rows_removed": 0,
        "invalid_gender_removed": 0,
        "total_recalculated": 0
    }

    # --------------------------------------------------------
    # Standardize column names
    # --------------------------------------------------------

    df = standardize_columns(df)

    required_columns = [
        "name",
        "gender",
        "grade",
        "math",
        "science",
        "english"
    ]

    missing_required = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_required:

        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing_required)
        )

    # --------------------------------------------------------
    # Keep only useful columns
    # --------------------------------------------------------

    # If Total does not exist, create it later.
    for column in required_columns:
        if column not in df.columns:
            df[column] = np.nan

    # --------------------------------------------------------
    # Clean text columns
    # --------------------------------------------------------

    df["name"] = df["name"].apply(clean_text)
    df["gender"] = df["gender"].apply(fix_gender)
    df["grade"] = df["grade"].apply(fix_grade)

    # --------------------------------------------------------
    # Remove rows with invalid (unresolvable) gender values
    # --------------------------------------------------------

    invalid_gender_mask = df["gender"] == "__INVALID__"
    cleaning_report["invalid_gender_removed"] = int(invalid_gender_mask.sum())
    cleaning_report["invalid_rows_removed"] += cleaning_report["invalid_gender_removed"]
    df = df[~invalid_gender_mask]

    # --------------------------------------------------------
    # Remove completely empty rows
    # --------------------------------------------------------

    before = len(df)

    df = df.dropna(
        how="all",
        subset=required_columns
    )

    cleaning_report["invalid_rows_removed"] += (
        before - len(df)
    )

    # --------------------------------------------------------
    # Clean numeric columns
    # --------------------------------------------------------

    for column in ["math", "science", "english"]:

        df[column] = clean_numeric_column(df[column])

    # --------------------------------------------------------
    # Handle invalid marks
    # --------------------------------------------------------

    for column in ["math", "science", "english"]:

        df.loc[
            (df[column] < 0) | (df[column] > 100),
            column
        ] = np.nan

    # --------------------------------------------------------
    # Fill missing marks using median
    # --------------------------------------------------------

    for column in ["math", "science", "english"]:

        missing_before = df[column].isna().sum()

        if df[column].notna().any():

            median_value = df[column].median()

            df[column] = df[column].fillna(median_value)

        cleaning_report["missing_values_filled"] += missing_before

    # --------------------------------------------------------
    # Fill missing categorical values
    # --------------------------------------------------------

    for column in ["gender", "grade"]:

        missing_before = df[column].isna().sum()

        if df[column].notna().any():

            mode_values = df[column].mode()

            if len(mode_values) > 0:
                df[column] = df[column].fillna(
                    mode_values.iloc[0]
                )
            else:
                df[column] = df[column].fillna("Unknown")

        else:
            df[column] = df[column].fillna("Unknown")

        cleaning_report["missing_values_filled"] += missing_before

    # --------------------------------------------------------
    # Handle missing names
    # --------------------------------------------------------

    missing_names = df["name"].isna().sum()

    df["name"] = df["name"].fillna("Unknown Student")

    cleaning_report["missing_values_filled"] += missing_names

    # --------------------------------------------------------
    # Remove duplicate students
    # --------------------------------------------------------

    before = len(df)

    df = df.drop_duplicates(
        subset=[
            "name",
            "gender",
            "grade",
            "math",
            "science",
            "english"
        ]
    )

    cleaning_report["duplicates_removed"] = (
        before - len(df)
    )

    # --------------------------------------------------------
    # Recalculate Total
    # --------------------------------------------------------

    calculated_total = (
        df["math"]
        + df["science"]
        + df["english"]
    )

    if "total" in df.columns:

        old_total = clean_numeric_column(df["total"])

        different_totals = (
            old_total.fillna(-1) != calculated_total
        ).sum()

        cleaning_report["total_recalculated"] = int(
            different_totals
        )

    df["total"] = calculated_total

    # --------------------------------------------------------
    # Round numeric values
    # --------------------------------------------------------

    df["math"] = df["math"].round(2)
    df["science"] = df["science"].round(2)
    df["english"] = df["english"].round(2)
    df["total"] = df["total"].round(2)

    # --------------------------------------------------------
    # Add status
    # --------------------------------------------------------

    df["status"] = "Active"

    # --------------------------------------------------------
    # Reset index
    # --------------------------------------------------------

    df = df.reset_index(drop=True)

    cleaning_report["final_rows"] = len(df)

    return df, cleaning_report


# ============================================================
# SESSION STATE
# ============================================================

if "cleaned_data" not in st.session_state:
    st.session_state.cleaned_data = None

if "cleaning_report" not in st.session_state:
    st.session_state.cleaning_report = None


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.header("Controls")

    st.write(
        "Upload a CSV file containing student information."
    )

    uploaded_file = st.file_uploader(
        "Upload Student CSV",
        type=["csv"]
    )

    st.divider()

    st.info(
        """
        Required columns:

        • Name
        • Gender
        • Grade
        • Math
        • Science
        • English

        The Total column is automatically recalculated.
        """
    )


# ============================================================
# FILE UPLOAD AND CLEANING
# ============================================================

if uploaded_file is not None:

    try:

        raw_df = pd.read_csv(uploaded_file)

        # Prevent processing the same file unnecessarily
        file_identifier = (
            uploaded_file.name,
            uploaded_file.size
        )

        if (
            "file_identifier" not in st.session_state
            or st.session_state.file_identifier != file_identifier
        ):

            with st.spinner("Cleaning student data..."):

                cleaned_df, report = clean_student_data(
                    raw_df
                )

            st.session_state.cleaned_data = cleaned_df
            st.session_state.cleaning_report = report
            st.session_state.file_identifier = file_identifier

            # Reset editor state
            if "student_editor" in st.session_state:
                del st.session_state.student_editor

            st.success(
                "Dataset uploaded and cleaned successfully!"
            )

    except Exception as e:

        st.error(
            f"Unable to process the uploaded file: {e}"
        )


# ============================================================
# MAIN APPLICATION
# ============================================================

if st.session_state.cleaned_data is not None:

    df = st.session_state.cleaned_data.copy()

    report = st.session_state.cleaning_report

    # --------------------------------------------------------
    # DATA CLEANING SUMMARY
    # --------------------------------------------------------

    st.subheader("Data Cleaning Summary")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric(
            "Original Rows",
            report["initial_rows"]
        )

    with col2:
        st.metric(
            "Final Rows",
            report["final_rows"]
        )

    with col3:
        st.metric(
            "Duplicates Removed",
            report["duplicates_removed"]
        )

    with col4:
        st.metric(
            "Invalid Gender Removed",
            report["invalid_gender_removed"]
        )

    with col5:
        st.metric(
            "Totals Recalculated",
            report["total_recalculated"]
        )

    # --------------------------------------------------------
    # CLEANED DATA
    # --------------------------------------------------------

    st.subheader("Cleaned Student Data")

    st.caption(
        "Change a student's status to Debarred to immediately "
        "exclude them from the shortlist."
    )

    # Configure editable columns
    column_config = {

        "name": st.column_config.TextColumn(
            "Name",
            disabled=True
        ),

        "gender": st.column_config.TextColumn(
            "Gender",
            disabled=True
        ),

        "grade": st.column_config.TextColumn(
            "Grade",
            disabled=True
        ),

        "math": st.column_config.NumberColumn(
            "Math",
            disabled=True,
            format="%.2f"
        ),

        "science": st.column_config.NumberColumn(
            "Science",
            disabled=True,
            format="%.2f"
        ),

        "english": st.column_config.NumberColumn(
            "English",
            disabled=True,
            format="%.2f"
        ),

        "total": st.column_config.NumberColumn(
            "Total",
            disabled=True,
            format="%.2f"
        ),

        "status": st.column_config.SelectboxColumn(
            "Status",
            options=["Active", "Debarred"],
            required=True
        )
    }

    edited_df = st.data_editor(
        df,
        column_config=column_config,
        disabled=[
            "name",
            "gender",
            "grade",
            "math",
            "science",
            "english",
            "total"
        ],
        hide_index=True,
        use_container_width=True,
        key="student_editor"
    )

    # Save changes to session state
    st.session_state.cleaned_data = edited_df.copy()

    # --------------------------------------------------------
    # FILTER
    # --------------------------------------------------------

    st.divider()

    st.subheader("Candidate Selection")

    filter_col1, filter_col2 = st.columns([2, 1])

    with filter_col1:

        minimum_total = st.number_input(
            "Minimum Total Score",
            min_value=0.0,
            max_value=300.0,
            value=180.0,
            step=1.0
        )

    with filter_col2:

        st.write("")
        st.write("")

        active_count = (
            edited_df["status"] == "Active"
        ).sum()

        st.metric(
            "Active Students",
            active_count
        )

    # --------------------------------------------------------
    # LIVE SHORTLIST
    # --------------------------------------------------------

    shortlist = edited_df[
        (edited_df["status"] == "Active")
        &
        (edited_df["total"] >= minimum_total)
    ].copy()

    st.subheader("Live Shortlist")

    # --------------------------------------------------------
    # SHORTLIST STATISTICS
    # --------------------------------------------------------

    stat1, stat2, stat3, stat4 = st.columns(4)

    with stat1:
        st.metric(
            "Students Selected",
            len(shortlist)
        )

    with stat2:

        average_total = (
            shortlist["total"].mean()
            if len(shortlist) > 0
            else 0
        )

        st.metric(
            "Average Total",
            f"{average_total:.2f}"
        )

    with stat3:

        highest_score = (
            shortlist["total"].max()
            if len(shortlist) > 0
            else 0
        )

        st.metric(
            "Highest Total",
            f"{highest_score:.2f}"
        )

    with stat4:

        lowest_score = (
            shortlist["total"].min()
            if len(shortlist) > 0
            else 0
        )

        st.metric(
            "Lowest Total",
            f"{lowest_score:.2f}"
        )

    # --------------------------------------------------------
    # DISPLAY SHORTLIST
    # --------------------------------------------------------

    if len(shortlist) > 0:

        st.dataframe(
            shortlist,
            hide_index=True,
            use_container_width=True
        )

    else:

        st.warning(
            "No active students meet the minimum total score."
        )

    # --------------------------------------------------------
    # EXPORT
    # --------------------------------------------------------

    st.divider()

    st.subheader("Export Shortlist")

    export_columns = [
        "name",
        "gender",
        "grade",
        "math",
        "science",
        "english",
        "total"
    ]

    export_df = shortlist[export_columns].copy()

    csv_data = export_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download Shortlist as CSV",
        data=csv_data,
        file_name="student_shortlist.csv",
        mime="text/csv",
        disabled=len(shortlist) == 0
    )

else:

    # --------------------------------------------------------
    # LANDING SCREEN
    # --------------------------------------------------------

    st.info(
        "Upload a student CSV file from the sidebar to begin."
    )

    st.markdown(
        """
        ### How it works

        **1. Upload**  
        Upload the raw student CSV file.

        **2. Clean**  
        The application automatically handles missing values,
        duplicates, formatting inconsistencies, common typos,
        invalid marks, and recalculates Total.

        **3. Review**  
        Inspect the cleaned student dataset.

        **4. Manage Status**  
        Set individual students to **Active** or **Debarred**.

        **5. Filter**  
        Set the minimum Total score requirement.

        **6. Shortlist**  
        Only Active students meeting the threshold are selected.

        **7. Export**  
        Download the final shortlist as a CSV file.
        """
    )