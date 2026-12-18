import os

import gspread
import streamlit as st

from dotenv import load_dotenv
from google.oauth2.service_account import Credentials
from gspread.exceptions import SpreadsheetNotFound

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]


def _get_secret_or_env(name: str):
    """Read a setting from Streamlit Cloud secrets, then local environment."""
    try:
        value = st.secrets.get(name)
        if value:
            return value
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        pass

    return os.getenv(name)


def get_google_credentials():
    """Build service-account credentials from Streamlit secrets or a local JSON file."""
    try:
        service_account = st.secrets.get("gcp_service_account")
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        service_account = None

    if service_account:
        return Credentials.from_service_account_info(
            dict(service_account),
            scopes=SCOPES,
        )

    credentials_path = os.getenv("GOOGLE_CREDENTIALS_PATH")
    if not credentials_path:
        raise RuntimeError(
            "Google credentials are missing. Configure [gcp_service_account] "
            "in Streamlit Cloud Secrets, or set GOOGLE_CREDENTIALS_PATH locally."
        )

    return Credentials.from_service_account_file(
        credentials_path,
        scopes=SCOPES,
    )


def _get_orders_worksheet():
    """Connect lazily so a Sheets configuration issue does not crash app startup."""
    spreadsheet_id = _get_secret_or_env("GOOGLE_SHEET_ID")
    if not spreadsheet_id:
        raise RuntimeError(
            "GOOGLE_SHEET_ID is missing. Add it to Streamlit Cloud Secrets "
            "or your local .env file."
        )

    credentials = get_google_credentials()
    client = gspread.authorize(credentials)

    try:
        spreadsheet = client.open_by_key(str(spreadsheet_id).strip())
        return spreadsheet.worksheet("Orders")
    except SpreadsheetNotFound as exc:
        service_account_email = getattr(credentials, "service_account_email", None)
        raise RuntimeError(
            "Google Sheets could not find or access the configured spreadsheet. "
            "Verify that GOOGLE_SHEET_ID is the ID from the sheet URL, that the "
            "'Orders' spreadsheet exists, and that the sheet is shared with the "
            f"service-account email: {service_account_email or 'check your credentials'} "
            "with at least Viewer access. Also verify that Google Sheets API is enabled."
        ) from exc


def get_order(order_id: str):
    """Look up an order by ID in the Orders worksheet."""
    worksheet = _get_orders_worksheet()
    records = worksheet.get_all_records()

    for order in records:
        if str(order.get("order_id", "")).strip().upper() == order_id.strip().upper():
            return order

    return f"Order {order_id} was not found."
