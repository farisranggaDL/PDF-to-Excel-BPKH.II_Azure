import streamlit as st
import pandas as pd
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
st.title("📄➡️📊 Scanned PDF to Excel (OCR)")

uploaded_file = st.file_uploader("Upload a scanned PDF", type=["pdf"])

def extract_table_to_df(table):
    rows, cols = table.row_count, table.column_count
    data = [["" for _ in range(cols)] for _ in range(rows)]

    header_rows = set()

    for cell in table.cells:
        data[cell.row_index][cell.column_index] = cell.content
        if cell.kind == "columnHeader":
            header_rows.add(cell.row_index)

    df = pd.DataFrame(data)

    if header_rows:
        header_row = min(header_rows)
        df.columns = df.iloc[header_row]
        df = df.iloc[header_row + 1 :]
    else:
        df.columns = df.iloc[0]
        df = df.iloc[1:]

    return df.reset_index(drop=True)

if uploaded_file:
    with st.spinner("Running OCR..."):
        file_bytes = uploaded_file.read()

        poller = client.begin_analyze_document(
            model_id="prebuilt-layout",
            document=file_bytes
        )
        result = poller.result()

    pages = {}

    for table in result.tables:
        page = table.bounding_regions[0].page_number
        df = extract_table_to_df(table)

        pages.setdefault(page, []).append(df)

    if not pages:
        st.warning("No tables detected.")
    else:
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            for page, tables in pages.items():
                combined = pd.concat(tables, ignore_index=True)
                combined.to_excel(writer, sheet_name=f"Page_{page}", index=False)

        st.success("✅ Excel generated successfully")

        st.download_button(
            "📥 Download Excel",
            output.getvalue(),
            file_name="tables.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
