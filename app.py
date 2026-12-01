import os
import json
import fitz
import streamlit as st
from datetime import datetime
from langchain_groq import ChatGroq
from docx import Document as DocxDocument
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

os.makedirs("uploads", exist_ok=True)
os.makedirs("outputs", exist_ok=True)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

st.set_page_config(page_title="AI Contract Analyzer", layout="wide")

@st.cache_resource
def get_llm():
    return ChatGroq(groq_api_key=GROQ_API_KEY, model_name="openai/gpt-oss-120b", temperature=0)
    
def extract_pdf_text(pdf_path):
    text = ""
    doc = fitz.open(pdf_path)
    for page in doc:
        text += page.get_text()
    doc.close()
    return text

def run_prompt(prompt):
    llm = get_llm()
    response = llm.invoke(prompt)
    return response.content

def normalize_analysis(data):
    list_fields = ["parties_involved", "important_dates", "key_clauses", "obligations", "risk_analysis"]
    text_fields = ["executive_summary", "payment_terms"]

    for field in list_fields:
        value = data.get(field, [])
        if isinstance(value, str):
            parts = [p.strip() for p in value.replace("\n", ";").split(";")]
            value = [p for p in parts if p]
        elif not isinstance(value, list):
            value = [str(value)]
        data[field] = [str(v) for v in value]

    for field in text_fields:
        value = data.get(field, "")
        if isinstance(value, list):
            value = " ".join(str(v) for v in value)
        data[field] = str(value)

    return data

def analyze_contract(full_text):
    prompt = f"""
You are a senior legal contract analyst. Analyze the contract text below and return ONLY valid JSON with this exact schema, no markdown, no extra text:

{{
"executive_summary": "string",
"parties_involved": ["string"],
"important_dates": ["string"],
"payment_terms": "string",
"key_clauses": ["string"],
"obligations": ["string"],
"risk_analysis": ["string"]
}}

Every field shown as ["string"] MUST be a JSON array of separate strings, never a single string. Every field shown as "string" MUST be a single string.

Contract text:
{full_text[:12000]}
"""

Contract text:
{full_text[:12000]}
"""
    raw = run_prompt(prompt)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        data = json.loads(raw)
    except Exception:
        data = {
            "executive_summary": raw,
            "parties_involved": [],
            "important_dates": [],
            "payment_terms": "",
            "key_clauses": [],
            "obligations": [],
            "risk_analysis": []
        }
        return normalize_analysis(data)

def generate_pdf_report(data, output_path):
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    story.append(Paragraph("Contract Analysis Report", styles["Title"]))
    story.append(Spacer(1, 12))

    def clean(text):
        if not isinstance(text, str):
            return text
        text = text.replace("₹", "Rs. ")
        text = text.replace("–", "-").replace("—", "-")
        text = text.encode("ascii", "ignore").decode()
        return text

    sections = [
        ("Executive Summary", data.get("executive_summary", "")),
        ("Parties Involved", ", ".join(data.get("parties_involved", []))),
        ("Important Dates", ", ".join(data.get("important_dates", []))),
        ("Payment Terms", data.get("payment_terms", "")),
        ("Key Clauses", ", ".join(data.get("key_clauses", []))),
        ("Obligations", ", ".join(data.get("obligations", []))),
        ("Risk Analysis", ", ".join(data.get("risk_analysis", [])))
    ]

    for title, content in sections:
        story.append(Paragraph(title, styles["Heading2"]))
        story.append(Paragraph(content if content else "N/A", styles["Normal"]))
        story.append(Spacer(1, 10))

    doc.build(story)
    return output_path

def generate_docx_report(data, output_path):
    doc = DocxDocument()
    doc.add_heading("Contract Analysis Report", 0)

    sections = [
        ("Executive Summary", data.get("executive_summary", "")),
        ("Parties Involved", ", ".join(data.get("parties_involved", []))),
        ("Important Dates", ", ".join(data.get("important_dates", []))),
        ("Payment Terms", data.get("payment_terms", "")),
        ("Key Clauses", ", ".join(data.get("key_clauses", []))),
        ("Obligations", ", ".join(data.get("obligations", []))),
        ("Risk Analysis", ", ".join(data.get("risk_analysis", [])))
    ]

    for title, content in sections:
        doc.add_heading(title, level=1)
        doc.add_paragraph(content if content else "N/A")

    doc.save(output_path)
    return output_path

if "analysis_data" not in st.session_state:
    st.session_state.analysis_data = None
if "pdf_path" not in st.session_state:
    st.session_state.pdf_path = None

with st.sidebar:
    st.title("📑 AI Contract Analyzer")
    uploaded_file = st.file_uploader("Upload Contract PDF", type=["pdf"])

    if uploaded_file is not None:
        pdf_path = os.path.join("uploads", uploaded_file.name)
        with open(pdf_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        st.session_state.pdf_path = pdf_path
        st.success("File uploaded successfully")

    analyze_btn = st.button("🔍 Analyze Contract", use_container_width=True)

st.markdown("## AI Contract Analyzer")
st.caption("Upload a contract and get a structured AI-powered analysis.")

if analyze_btn:
    if st.session_state.pdf_path is None:
        st.warning("Please upload a PDF first.")
    else:
        with st.spinner("Extracting text..."):
            full_text = extract_pdf_text(st.session_state.pdf_path)

        with st.spinner("Running structured analysis..."):
            data = analyze_contract(full_text)
            st.session_state.analysis_data = data

        st.success("Analysis complete")

tab1, tab2 = st.tabs(["📊 Analysis", "⬇️ Download Reports"])

with tab1:
    data = st.session_state.analysis_data
    if data is None:
        st.info("Upload and analyze a contract to see results.")
    else:
        st.subheader("Executive Summary")
        st.write(data.get("executive_summary", ""))

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Parties Involved")
            for p in data.get("parties_involved", []):
                st.write(f"- {p}")

            st.subheader("Important Dates")
            for d in data.get("important_dates", []):
                st.write(f"- {d}")

            st.subheader("Payment Terms")
            st.write(data.get("payment_terms", ""))

        with col2:
            st.subheader("Key Clauses")
            for c in data.get("key_clauses", []):
                st.write(f"- {c}")

            st.subheader("Obligations")
            for o in data.get("obligations", []):
                st.write(f"- {o}")

            st.subheader("Risk Analysis")
            for r in data.get("risk_analysis", []):
                st.write(f"- ⚠️ {r}")


with tab2:
    if st.session_state.analysis_data is None:
        st.info("Analyze a contract first to generate reports.")
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_output = f"outputs/contract_report_{timestamp}.pdf"
        docx_output = f"outputs/contract_report_{timestamp}.docx"

        if st.button("Generate PDF Report"):
            generate_pdf_report(st.session_state.analysis_data, pdf_output)
            with open(pdf_output, "rb") as f:
                st.download_button("⬇️ Download PDF", f, file_name="contract_report.pdf")

        if st.button("Generate DOCX Report"):
            generate_docx_report(st.session_state.analysis_data, docx_output)
            with open(docx_output, "rb") as f:
                st.download_button("⬇️ Download DOCX", f, file_name="contract_report.docx")
