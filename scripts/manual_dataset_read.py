from getpass import getpass
import requests

BASE_URL = "http://127.0.0.1:8000"
DATASET_ID = "158e11ce-f224-4a42-a08f-4bf08eb13fb5"

session = requests.Session()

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

headers = {
    "Authorization": f"Bearer {access_token}"
}

print("Login successful.")

# 2. List datasets
listing = session.get(
    f"{BASE_URL}/api/v1/datasets",
    headers=headers,
)

print("\nDATASET LIST STATUS:", listing.status_code)

if listing.status_code == 200:
    list_data = listing.json()["data"]
    print("Total datasets:", list_data["total_datasets"])

    for dataset in list_data["datasets"]:
        print(
            dataset["dataset_id"],
            "|",
            dataset["filename"],
            "| Rows:",
            dataset["row_count"],
            "| Columns:",
            dataset["column_count"],
        )
else:
    print("List error:", listing.text)

# 3. Get dataset details
details = session.get(
    f"{BASE_URL}/api/v1/datasets/{DATASET_ID}",
    headers=headers,
)

print("\nDATASET DETAILS STATUS:", details.status_code)

if details.status_code == 200:
    dataset = details.json()["data"]["dataset"]
    print("Dataset ID:", dataset["dataset_id"])
    print("Filename:", dataset["filename"])
    print("File type:", dataset["file_type"])
    print("Rows:", dataset["row_count"])
    print("Columns:", dataset["column_count"])
else:
    print("Details error:", details.text)

# 4. Logout
if csrf:
    logout = session.post(
        f"{BASE_URL}/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf},
    )
    print("\nLOGOUT STATUS:", logout.status_code)
else:
    print("\nLogout skipped: CSRF cookie not found.")
