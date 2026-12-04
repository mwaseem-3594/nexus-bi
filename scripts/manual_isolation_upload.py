from pathlib import Path
from getpass import getpass

import requests

BASE_URL = "http://127.0.0.1:8000"
CSV_PATH = Path("sample_upload_test.csv")
TEST_EMAIL = "nexus-isolation-test@example.com"

session = requests.Session()

if not CSV_PATH.exists():
    raise SystemExit("Sample CSV file not found.")

password = getpass("Enter the TEST organization admin password: ")

try:
    # 1. Login as the second organization admin
    login = session.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"email": TEST_EMAIL, "password": password},
        timeout=30,
    )

    print("\nLOGIN STATUS:", login.status_code)

    if login.status_code != 200:
        print("Login failed:", login.text)
        raise SystemExit(1)

    access_token = login.json()["data"]["access_token"]
    csrf = session.cookies.get("nexus_bi_csrf")

    print("Test organization login successful.")

    # 2. Upload the sample CSV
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
            timeout=60,
        )

    print("\nUPLOAD STATUS:", upload.status_code)

    try:
        result = upload.json()
        print("Upload response:", result)
    except ValueError:
        print("Upload returned a non-JSON response.")
        raise SystemExit(1)

    if upload.status_code != 200:
        print("Upload failed. Stop here and inspect the response.")
        raise SystemExit(1)

    # 3. Logout
    if csrf:
        logout = session.post(
            f"{BASE_URL}/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf},
            timeout=30,
        )
        print("\nLOGOUT STATUS:", logout.status_code)
    else:
        print("\nLogout skipped: CSRF cookie not found.")

    print("\nTEST ORGANIZATION UPLOAD COMPLETED.")

finally:
    session.close()
