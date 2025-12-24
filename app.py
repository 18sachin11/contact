# app.py
import re
import io
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Email Splitter", layout="wide")

st.title("📧 Personal vs Organization Email Splitter")
st.write("Upload a CSV, and this app will split rows into **Personal** and **Organization** emails, display them, and let you download both.")

# Common personal email providers (extend as needed)
PERSONAL_DOMAINS = {
    "gmail.com", "googlemail.com",
    "yahoo.com", "yahoo.co.in",
    "outlook.com", "hotmail.com", "live.com", "msn.com",
    "icloud.com", "me.com",
    "aol.com",
    "proton.me", "protonmail.com",
    "zoho.com",
    "ymail.com", "rocketmail.com",
}

EMAIL_REGEX = re.compile(r"([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})", re.I)

def find_email_column(df: pd.DataFrame) -> str | None:
    """Try to locate the most likely email column."""
    candidates = [
        "E-mail 1 - Value", "E-mail 1 - Value ".strip(),
        "Email", "email", "E-mail", "e-mail",
        "E-mail 1", "Email Address", "email_address",
    ]
    for c in candidates:
        if c in df.columns:
            return c
    # fallback: any column containing 'mail'
    mail_cols = [c for c in df.columns if "mail" in c.lower()]
    return mail_cols[0] if mail_cols else None

def extract_first_email(value) -> str:
    """Extract first email from a cell that may contain multiple emails."""
    if pd.isna(value):
        return ""
    s = str(value).strip()
    m = EMAIL_REGEX.search(s)
    return m.group(1).lower() if m else ""

def is_personal_domain(email: str) -> bool:
    if "@" not in email:
        return False
    domain = email.split("@")[-1].lower()
    return domain in PERSONAL_DOMAINS

def classify_row(email: str, org_name: str | None, force_org_if_orgname: bool) -> str:
    """
    Classification rules:
    - If org name exists and force_org_if_orgname=True -> Organization
    - Else: personal domain -> Personal
    - Else if email present -> Organization
    - Else -> Unknown
    """
    email = (email or "").strip().lower()
    org_name = "" if org_name is None or (isinstance(org_name, float) and pd.isna(org_name)) else str(org_name).strip()

    if force_org_if_orgname and org_name:
        return "Organization"
    if email and is_personal_domain(email):
        return "Personal"
    if email:
        return "Organization"
    return "Unknown"

def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")

uploaded = st.file_uploader("Upload CSV", type=["csv"])

if uploaded:
    try:
        df = pd.read_csv(uploaded)
    except Exception:
        uploaded.seek(0)
        df = pd.read_csv(uploaded, encoding="latin-1")

    st.success(f"Loaded {len(df):,} rows and {len(df.columns)} columns.")

    email_col = find_email_column(df)
    if not email_col:
        st.error("Couldn't find an email column. Please ensure your CSV has a column like 'Email' or 'E-mail 1 - Value'.")
        st.stop()

    org_col = "Organization Name" if "Organization Name" in df.columns else None

    with st.sidebar:
        st.header("⚙️ Settings")
        force_org_if_orgname = st.checkbox("If Organization Name present → classify as Organization", value=True)
        st.caption("Turn off if you want classification to be based on email domain only.")
        extra_domains = st.text_area(
            "Add personal domains (one per line)",
            placeholder="example.com\nanothermail.com"
        )
        if extra_domains.strip():
            for d in extra_domains.splitlines():
                d = d.strip().lower()
                if d:
                    PERSONAL_DOMAINS.add(d)

    # Extract standardized email into a new column
    df = df.copy()
    df["_email_extracted"] = df[email_col].apply(extract_first_email)

    # Organization name values (optional)
    org_series = df[org_col] if org_col else pd.Series([None] * len(df))

    df["Email Type"] = [
        classify_row(email, org, force_org_if_orgname)
        for email, org in zip(df["_email_extracted"], org_series)
    ]

    personal_df = df[df["Email Type"] == "Personal"].drop(columns=["_email_extracted"])
    org_df = df[df["Email Type"] == "Organization"].drop(columns=["_email_extracted"])
    unknown_df = df[df["Email Type"] == "Unknown"].drop(columns=["_email_extracted"])

    c1, c2, c3 = st.columns(3)
    c1.metric("Personal", f"{len(personal_df):,}")
    c2.metric("Organization", f"{len(org_df):,}")
    c3.metric("Unknown / No Email", f"{len(unknown_df):,}")

    st.divider()

    tab1, tab2, tab3 = st.tabs(["Personal", "Organization", "Unknown"])

    with tab1:
        st.subheader("Personal Emails")
        st.dataframe(personal_df, use_container_width=True, height=500)
        st.download_button(
            "⬇️ Download Personal CSV",
            data=to_csv_bytes(personal_df),
            file_name="personal_emails.csv",
            mime="text/csv",
        )

    with tab2:
        st.subheader("Organization Emails")
        st.dataframe(org_df, use_container_width=True, height=500)
        st.download_button(
            "⬇️ Download Organization CSV",
            data=to_csv_bytes(org_df),
            file_name="organization_emails.csv",
            mime="text/csv",
        )

    with tab3:
        st.subheader("Unknown (missing or invalid email)")
        st.dataframe(unknown_df, use_container_width=True, height=500)
        st.download_button(
            "⬇️ Download Unknown CSV",
            data=to_csv_bytes(unknown_df),
            file_name="unknown_emails.csv",
            mime="text/csv",
        )

else:
    st.info("Upload a CSV to begin.")
