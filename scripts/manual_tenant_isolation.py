
import getpass
import os
import sys

import requests


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_URL = "http://127.0.0.1:8000"
TEST_EMAIL = "nexus-isolation-test@example.com"
ORIGINAL_EMAIL = os.getenv("NEXUS_BI_ORIGINAL_ADMIN_EMAIL")
TIMEOUT = 15

if not ORIGINAL_EMAIL:
    print("ERROR: Set NEXUS_BI_ORIGINAL_ADMIN_EMAIL first.")
    sys.exit(1)


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

def login(email):
    password = getpass.getpass(f"Password for {email}: ")

    session = requests.Session()

    response = session.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"email": email, "password": password},
        timeout=TIMEOUT,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Login failed for {email}. "
            f"HTTP status: {response.status_code}"
        )

    data = response.json().get("data", {})
    access_token = data.get("access_token")

    if not access_token:
        raise RuntimeError("Login response did not contain access_token.")

    session.headers.update({
        "Authorization": f"Bearer {access_token}"
    })

    print(f"[PASS] Login successful: {email}")
    return session


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

def logout(session):
    csrf_token = session.cookies.get("nexus_bi_csrf")

    if not csrf_token:
        print("[WARNING] CSRF cookie missing. Logout skipped.")
        return

    response = session.post(
        f"{BASE_URL}/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
        timeout=TIMEOUT,
    )

    if response.status_code == 200:
        print("[PASS] Logout successful")
    else:
        print(f"[WARNING] Logout returned HTTP {response.status_code}")


# --------------------------------------------------
# GET DATASETS
# --------------------------------------------------

def get_datasets(session):
    response = session.get(
        f"{BASE_URL}/api/v1/datasets",
        timeout=TIMEOUT,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"Dataset request failed: HTTP {response.status_code}"
        )

    result = response.json()
    data = result.get("data", result)

    if isinstance(data, dict):
        datasets = data.get("datasets", [])
    elif isinstance(data, list):
        datasets = data
    else:
        raise RuntimeError("Unexpected dataset response format.")

    if not isinstance(datasets, list):
        raise RuntimeError("Dataset list is invalid.")

    return datasets


# --------------------------------------------------
# TENANT ISOLATION TEST
# --------------------------------------------------

def run_test():
    print("\n====================================")
    print("       TENANT ISOLATION TEST")
    print("====================================\n")

    test_session = None
    original_session = None

    results = {}

    try:
        # 1. Login to test organization
        test_session = login(TEST_EMAIL)

        # 2. Get test organization's datasets
        test_datasets = get_datasets(test_session)

        if not test_datasets:
            raise RuntimeError(
                "Test organization has no datasets. "
                "Upload a dataset before running this test."
            )

        test_dataset_id = (
            test_datasets[0].get("dataset_id")
            or test_datasets[0].get("id")
        )

        if not test_dataset_id:
            raise RuntimeError("Dataset ID not found.")

        print(f"[INFO] Test dataset: {test_dataset_id}")

        results["test_org_list"] = True

        # 3. Access own dataset
        own_response = test_session.get(
            f"{BASE_URL}/api/v1/datasets/{test_dataset_id}",
            timeout=TIMEOUT,
        )

        results["test_org_own_dataset"] = (
            own_response.status_code == 200
        )

        print(
            "[PASS]" if results["test_org_own_dataset"] else "[FAIL]",
            "Test organization can access its own dataset"
        )

        # 4. Login to original organization
        original_session = login(ORIGINAL_EMAIL)

        # 5. Get original organization's datasets
        original_datasets = get_datasets(original_session)

        original_dataset_ids = {
            str(dataset.get("dataset_id") or dataset.get("id"))
            for dataset in original_datasets
        }

        results["original_org_list"] = True

        results["foreign_dataset_hidden"] = (
            str(test_dataset_id) not in original_dataset_ids
        )

        print(
            "[PASS]" if results["foreign_dataset_hidden"] else "[FAIL]",
            "Original organization cannot see test dataset"
        )

        # 6. Try direct access to foreign dataset
        foreign_response = original_session.get(
            f"{BASE_URL}/api/v1/datasets/{test_dataset_id}",
            timeout=TIMEOUT,
        )

        results["foreign_dataset_blocked"] = (
            foreign_response.status_code == 404
        )

        print(
            "[PASS]" if results["foreign_dataset_blocked"] else "[FAIL]",
            "Original organization receives 404 for foreign dataset"
        )

        # 7. Final results
        print("\n====================================")
        print("             RESULTS")
        print("====================================")

        for name, passed in results.items():
            print(f"{'PASS' if passed else 'FAIL'}: {name}")

        # Correct: there are five checks, not four.
        all_passed = (
            len(results) == 5
            and all(results.values())
        )

        print("\n====================================")

        if all_passed:
            print("TENANT ISOLATION TEST: PASSED")
        else:
            print("TENANT ISOLATION TEST: FAILED")

        print("====================================\n")

        return all_passed

    finally:
        if original_session:
            logout(original_session)

        if test_session:
            logout(test_session)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    try:
        success = run_test()
        sys.exit(0 if success else 1)

    except requests.RequestException as error:
        print(f"\nNETWORK ERROR: {error}")
        sys.exit(1)

    except Exception as error:
        print(f"\nTEST ERROR: {error}")
        sys.exit(1)
