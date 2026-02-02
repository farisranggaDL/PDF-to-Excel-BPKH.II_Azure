import streamlit as st
import pandas as pd
import os
from io import BytesIO
from azure.ai.formrecognizer import DocumentAnalysisClient
from azure.core.credentials import AzureKeyCredential

# ======================
# Azure Configuration
# ======================
ENDPOINT = st.secrets["AZURE_FORM_RECOGNIZER_ENDPOINT"]
KEY = st.secrets["AZURE_FORM_RECOGNIZER_KEY"]

client = DocumentAnalysisClient(
    endpoint=ENDPOINT,
    credential=AzureKeyCredential(KEY)
)

st.set_page_config(page_title="Scanned PDF → Excel", layout="centered")
st.title("📄➡️📊 Scanned PDF to Excel (High Accuracy OCR)")

uploaded_file = st.file_uploader("Upload a scanned PDF", type=["pdf"])

# ======================
# Helper Functions
# ======================
def extract_table_to_df(table):
    rows, cols = table.row_count, table.column_count
    data = [["" for _ in range(cols)] for _ in range(rows)]

    header_rows = set()

    for cell in table.cells:
        data[cell.row_index][cell.column_index] = cell.content
        if cell.kind == "columnHeader":
            header_rows.add(cell.row_index)

    df = pd.DataFrame(data)

    # Header detection logic
    if header_rows:
        header_row = min(header_rows)
        df.columns = df.iloc[header_row]
        df = df.iloc[header_row + 1 :]
    else:
        # fallback: assume first row is header
        df.columns = df.iloc[0]
        df = df.iloc[1:]

    df = df.reset_index(drop=True)
    return df


# ======================
# Main Logic
# ======================
if uploaded_file:
    with st.spinner("Running OCR and extracting tables..."):
        poller = client.begin_analyze_document(
            model_id="prebuilt-layout",
            document=uploaded_file
        )
        result = poller.result()

    pages_data = {}

    for table in result.tables:
        page_number = table.bounding_regions[0].page_number

        df = extract_table_to_df(table)

        if page_number not in pages_data:
            pages_data[page_number] = []
        pages_data[page_number].append(df)

    if not pages_data:
        st.warning("No tables found in this document.")
    else:
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            for page, tables in pages_data.items():
                combined_df = pd.concat(tables, ignore_index=True)
                sheet_name = f"Page_{page}"
                combined_df.to_excel(writer, sheet_name=sheet_name, index=False)

        st.success("✅ Excel file generated successfully!")

        st.download_button(
            "📥 Download Excel",
            data=output.getvalue(),
            file_name="converted_tables.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

        st.subheader("🔍 Preview")
        for page, tables in pages_data.items():
            st.markdown(f"### Page {page}")
            st.dataframe(pd.concat(tables, ignore_index=True))
