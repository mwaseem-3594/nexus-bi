import requests
from getpass import getpass

BASE_URL = "http://127.0.0.1:8000"
session = requests.Session()

email = "khanmkd@gmail.com"
password = getpass("Enter your Nexus BI password: ")

# Login
login = session.post(
    f"{BASE_URL}/api/v1/auth/login",
    json={"email": email, "password": password},
)

print("\nLOGIN STATUS:", login.status_code)

if login.status_code != 200:
    print("Login failed:", login.json())
    raise SystemExit(1)

print("Login successful.")

# Check cookies
csrf = session.cookies.get("nexus_bi_csrf")
refresh = session.cookies.get("nexus_bi_refresh")

print("Refresh cookie received:", bool(refresh))
print("CSRF cookie received:", bool(csrf))

if not csrf or not refresh:
    print("Required cookies are missing.")
    raise SystemExit(1)

# Refresh
response = session.post(
    f"{BASE_URL}/api/v1/auth/refresh",
    headers={"X-CSRF-Token": csrf},
)

print("\nREFRESH STATUS:", response.status_code)

try:
    data = response.json()
    print("Response:", {
        "status": data.get("status"),
        "message": data.get("message"),
        "error": data.get("error"),
    })
except ValueError:
    print("Invalid JSON response.")

print(
    "New refresh cookie received:",
    bool(session.cookies.get("nexus_bi_refresh")),
)

# Logout
logout_csrf = session.cookies.get("nexus_bi_csrf")

logout = session.post(
    f"{BASE_URL}/api/v1/auth/logout",
    headers={"X-CSRF-Token": logout_csrf},
)

print("\nLOGOUT STATUS:", logout.status_code)

try:
    data = logout.json()
    print("Response:", {
        "status": data.get("status"),
        "message": data.get("message"),
        "error": data.get("error"),
    })
except ValueError:
    print("Logout response received.")

print(
    "Refresh cookie cleared:",
    not bool(session.cookies.get("nexus_bi_refresh")),
)
