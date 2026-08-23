# Student Selection Dashboard

A Streamlit-based student data pipeline and selection dashboard.

The application allows users to upload a raw student CSV file, automatically clean and validate the data, inspect the cleaned dataset, manage Active/Debarred student status, filter candidates using a minimum total score, and export the final shortlist.

## Features

- CSV file upload
- Automatic data cleaning
- Duplicate removal
- Missing-value handling
- Text normalization
- Common typo correction
- Numeric validation
- Automatic Total recalculation
- Cleaned dataset preview
- Active/Debarred status management
- Real-time shortlist filtering
- Summary statistics
- CSV shortlist export

## Dataset Schema

The expected dataset contains:

- Name
- Gender
- Grade
- Math
- Science
- English
- Total

The application recalculates the Total column using:

Math + Science + English

rather than relying on the uploaded value.

## Data Cleaning Pipeline

The application performs the following steps:

1. Standardizes column names.
2. Removes completely empty rows.
3. Cleans text fields.
4. Standardizes gender values.
5. Normalizes grade values.
6. Converts marks into numeric values.
7. Handles invalid marks.
8. Fills missing numerical values using the median.
9. Fills missing categorical values using the mode.
10. Removes duplicate records.
11. Recalculates the Total score.
12. Adds an Active/Debarred status field.

## Installation

Clone the repository:

```bash
git clone https://github.com/AvGeek01/student-selection.git
streamlit run app.py
```

## Demo Video

[(https://drive.google.com/file/d/1dnEC2dSVrTDw1QRlojq1x120lgQ1Kva3/view?usp=sharing)](https://drive.google.com/file/d/1dnEC2dSVrTDw1QRlojq1x120lgQ1Kva3/view?usp=sharing)
