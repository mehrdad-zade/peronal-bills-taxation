import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

MAX_RETRIES = 4

TORONTO_TAX_URL = os.getenv(
    "TORONTO_TAX_URL",
    "https://www.toronto.ca/services-payments/property-taxes-utilities/"
    "property-tax/property-tax-lookup/",
)
TORONTO_UTILITY_URL = os.getenv(
    "TORONTO_UTILITY_URL",
    "https://www.toronto.ca/services-payments/property-taxes-utilities/"
    "utility-account-lookup/utility-account-lookup-terms-of-use/",
)


def _format_roll_number(raw):
    r = raw.replace("-", "").replace(" ", "")
    return f"{r[0:2]}-{r[2:4]}-{r[4:6]}-{r[6]}-{r[7:10]}-{r[10:15]}-{r[15:19]}-{r[19:21]}"


PROPERTIES = [
    {
        "label": os.getenv("PROPERTY1_LABEL", "Property 1"),
        "last_name": os.getenv("PROPERTY1_LAST_NAME", ""),
        "assessment_roll": _format_roll_number(os.getenv("PROPERTY1_ASSESSMENT_ROLL", "")),
        "customer_number": os.getenv("PROPERTY1_CUSTOMER_NUMBER", ""),
        "postal_code": os.getenv("PROPERTY1_POSTAL_CODE", ""),
    },
    {
        "label": os.getenv("PROPERTY2_LABEL", "Property 2"),
        "last_name": os.getenv("PROPERTY2_LAST_NAME", ""),
        "assessment_roll": _format_roll_number(os.getenv("PROPERTY2_ASSESSMENT_ROLL", "")),
        "customer_number": os.getenv("PROPERTY2_CUSTOMER_NUMBER", ""),
        "postal_code": os.getenv("PROPERTY2_POSTAL_CODE", ""),
    },
]

UTILITY = {
    "label": "Utility Account",
    "account_number": os.getenv("UTILITY_ACCOUNT_NUMBER", ""),
    "client_number": os.getenv("UTILITY_CLIENT_NUMBER", ""),
    "payment_method": os.getenv("UTILITY_PAYMENT_METHOD", ""),
    "last_name": os.getenv("UTILITY_LAST_NAME", ""),
    "postal_code": os.getenv("UTILITY_POSTAL_CODE", ""),
}

# Rogers
ROGERS_EMAIL = os.getenv("ROGERS_EMAIL", "")
ROGERS_PASSWORD = os.getenv("ROGERS_PASSWORD", "")
ROGERS_HOME_URL = os.getenv("ROGERS_HOME_URL", "https://www.rogers.com/")
ROGERS_PAYMENT_HISTORY_URL = os.getenv("ROGERS_PAYMENT_HISTORY_URL", "https://www.rogers.com/consumer/self-serve/payments/history")
ROGERS_DATA_FILE = Path(__file__).parent / "rogers_data.json"

# Fido
FIDO_EMAIL = os.getenv("FIDO_EMAIL", "")
FIDO_PASSWORD = os.getenv("FIDO_PASSWORD", "")
FIDO_ACCOUNT_NUMBER = os.getenv("FIDO_ACCOUNT_NUMBER", "")
FIDO_HOME_URL = os.getenv("FIDO_HOME_URL", "https://www.fido.ca/")
FIDO_DATA_FILE = Path(__file__).parent / "fido_data.json"

# Mortgages
MORTGAGES = [
    {
        "name":            os.getenv("PROPERTY1_LABEL", "Property 1"),
        "monthly_payment": float(os.getenv("x_MONTHLY_PAYMENT", 0)),
        "interest":        float(os.getenv("x_INTEREST", 0)),
        "rate":            float(os.getenv("x_RATE", 0.0)),
        "maintenance_fee": None,
    },
    {
        "name":            os.getenv("PROPERTY2_LABEL", "Property 2"),
        "monthly_payment": float(os.getenv("y_MONTHLY_PAYMENT", 0)),
        "interest":        float(os.getenv("y_INTEREST", 0)),
        "rate":            float(os.getenv("y_RATE", 0.0)),
        "maintenance_fee": float(os.getenv("y_MAINTENANCE_FEE", 0)),
    },
]
