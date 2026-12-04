from pathlib import Path
from getpass import getpass

import requests

BASE_URL = "http://127.0.0.1:8000"
CSV_PATH = Path("sample_upload_test.csv")

session = requests.Session()

if not CSV_PATH.exists():
    raise SystemExit("Sample CSV file not found.")

email = "khanmkd@gmail.com"
password = getpass("Enter your Nexus BI password: ")

# 1. Login
login = session.post(
    f"{BASE_URL}/api/v1/auth/login",
    json={"email": email, "password": password},
)

print("\nLOGIN STATUS:", login.status_code)

if login.status_code != 200:
    print("Login failed:", login.text)
    raise SystemExit(1)

access_token = login.json()["data"]["access_token"]
csrf = session.cookies.get("nexus_bi_csrf")

print("Login successful.")

# 2. Upload CSV
headers = {
    "Authorization": f"Bearer {access_token}"
}

with CSV_PATH.open("rb") as csv_file:
    upload = session.post(
        f"{BASE_URL}/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                CSV_PATH.name,
                csv_file,
                "text/csv",
            )
        },
    )

print("\nUPLOAD STATUS:", upload.status_code)

try:
    result = upload.json()
    print("Upload response:", result)
except ValueError:
    print("Upload returned a non-JSON response.")

# 3. Logout and clear the test session
if csrf:
    logout = session.post(
        f"{BASE_URL}/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf},
    )
    print("\nLOGOUT STATUS:", logout.status_code)
else:
    print("\nLogout skipped: CSRF cookie not found.")
