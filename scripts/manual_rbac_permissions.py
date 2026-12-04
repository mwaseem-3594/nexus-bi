
from getpass import getpass
from io import BytesIO

import requests


BASE_URL = "http://127.0.0.1:8000"
DATASETS_URL = f"{BASE_URL}/api/v1/datasets"

ADMIN_EMAIL = "nexus-isolation-test@example.com"
ANALYST_EMAIL = "nexus-analyst-test@example.com"
VIEWER_EMAIL = "nexus-viewer-test@example.com"

CSV_CONTENT = (
    b"order_id,product,quantity,unit_price\n"
    b"9001,Laptop,2,150000\n"
    b"9002,Mouse,5,2500\n"
)

results = {}
sessions = {}
headers = {}

admin_dataset_id = None
analyst_dataset_id = None
viewer_dataset_id = None


def login(role, email, password):
    session = requests.Session()

    response = session.post(
        f"{BASE_URL}/api/v1/auth/login",
        json={"email": email, "password": password},
        timeout=30,
    )

    print(f"{role} login: HTTP {response.status_code}")

    if response.status_code != 200:
        session.close()
        raise RuntimeError(f"{role} login failed.")

    token = response.json()["data"]["access_token"]

    sessions[role] = session
    headers[role] = {
        "Authorization": f"Bearer {token}"
    }


def upload_dataset(role):
    response = sessions[role].post(
        f"{DATASETS_URL}/upload",
        headers=headers[role],
        files={
            "file": (
                "rbac_test.csv",
                BytesIO(CSV_CONTENT),
                "text/csv",
            )
        },
        timeout=60,
    )

    print(f"{role} upload: HTTP {response.status_code}")

    dataset_id = None

    if response.status_code == 200:
        dataset_id = response.json()["data"]["dataset_id"]

    return response.status_code, dataset_id


def list_datasets(role):
    response = sessions[role].get(
        DATASETS_URL,
        headers=headers[role],
        timeout=30,
    )

    print(f"{role} list: HTTP {response.status_code}")

    if response.status_code != 200:
        return None

    return response.json()


def contains_dataset(data, dataset_id):
    if data is None:
        return False

    datasets = data["data"]["datasets"]

    return any(
        item["dataset_id"] == dataset_id
        for item in datasets
    )


def get_dataset(role, dataset_id):
    response = sessions[role].get(
        f"{DATASETS_URL}/{dataset_id}",
        headers=headers[role],
        timeout=30,
    )

    print(f"{role} detail: HTTP {response.status_code}")

    return response.status_code


def delete_dataset(role, dataset_id):
    response = sessions[role].delete(
        f"{DATASETS_URL}/{dataset_id}",
        headers=headers[role],
        timeout=30,
    )

    print(f"{role} delete: HTTP {response.status_code}")

    return response.status_code


def logout_all():
    for role, session in list(sessions.items()):
        try:
            csrf = session.cookies.get("nexus_bi_csrf")

            if csrf:
                response = session.post(
                    f"{BASE_URL}/api/v1/auth/logout",
                    headers={"X-CSRF-Token": csrf},
                    timeout=30,
                )

                print(
                    f"{role} logout: HTTP "
                    f"{response.status_code}"
                )

        except requests.RequestException:
            print(f"{role} logout request failed.")

        finally:
            session.close()


def cleanup_datasets():
    global admin_dataset_id
    global analyst_dataset_id
    global viewer_dataset_id

    dataset_ids = [
        admin_dataset_id,
        analyst_dataset_id,
        viewer_dataset_id,
    ]

    dataset_ids = list(dict.fromkeys(
        dataset_id
        for dataset_id in dataset_ids
        if dataset_id is not None
    ))

    if not dataset_ids:
        print("No test datasets need cleanup.")
        return True

    if "ADMIN" not in sessions:
        print("CLEANUP FAILED: Admin session unavailable.")
        return False

    cleanup_success = True

    for dataset_id in dataset_ids:
        try:
            status = delete_dataset("ADMIN", dataset_id)

            # 200 = deleted; 404 = already absent
            if status in (200, 404):
                print(f"Cleanup successful for {dataset_id}")
            else:
                print(f"Cleanup failed for {dataset_id}")
                cleanup_success = False

        except requests.RequestException as error:
            print(f"Cleanup request failed: {error}")
            cleanup_success = False

    return cleanup_success


def main():
    global admin_dataset_id
    global analyst_dataset_id
    global viewer_dataset_id

    print("Enter passwords for the three test accounts.")
    print("Passwords will not be displayed.\n")

    admin_password = getpass("Admin password: ")
    analyst_password = getpass("Analyst password: ")
    viewer_password = getpass("Viewer password: ")

    tests_started = False

    try:
        # --------------------------------
        # 1. LOGIN ALL THREE ROLES
        # --------------------------------

        login("ADMIN", ADMIN_EMAIL, admin_password)
        login("ANALYST", ANALYST_EMAIL, analyst_password)
        login("VIEWER", VIEWER_EMAIL, viewer_password)

        tests_started = True

        # --------------------------------
        # 2. ADMIN TESTS
        # --------------------------------

        print("\n========== ADMIN TESTS ==========")

        status, admin_dataset_id = upload_dataset("ADMIN")
        results["admin_upload"] = status == 200

        if admin_dataset_id:
            admin_list = list_datasets("ADMIN")

            results["admin_list"] = contains_dataset(
                admin_list,
                admin_dataset_id,
            )

            results["admin_detail"] = (
                get_dataset("ADMIN", admin_dataset_id) == 200
            )

            delete_status = delete_dataset(
                "ADMIN",
                admin_dataset_id,
            )

            results["admin_delete"] = delete_status == 200

            if delete_status == 200:
                admin_dataset_id = None

        # --------------------------------
        # 3. ANALYST TESTS
        # --------------------------------

        print("\n========== ANALYST TESTS ==========")

        status, analyst_dataset_id = upload_dataset("ANALYST")
        results["analyst_upload"] = status == 200

        if analyst_dataset_id:
            analyst_list = list_datasets("ANALYST")

            results["analyst_list"] = contains_dataset(
                analyst_list,
                analyst_dataset_id,
            )

            results["analyst_detail"] = (
                get_dataset("ANALYST", analyst_dataset_id) == 200
            )

            results["analyst_delete_denied"] = (
                delete_dataset("ANALYST", analyst_dataset_id) == 403
            )

        # --------------------------------
        # 4. VIEWER TESTS
        # --------------------------------

        print("\n========== VIEWER TESTS ==========")

        viewer_list = list_datasets("VIEWER")

        results["viewer_list"] = (
            viewer_list is not None
            and (
                analyst_dataset_id is None
                or contains_dataset(viewer_list, analyst_dataset_id)
            )
        )

        if analyst_dataset_id:
            results["viewer_detail"] = (
                get_dataset("VIEWER", analyst_dataset_id) == 200
            )

            results["viewer_delete_denied"] = (
                delete_dataset("VIEWER", analyst_dataset_id) == 403
            )

        status, viewer_dataset_id = upload_dataset("VIEWER")

        # Only HTTP 403 counts as correct denial.
        results["viewer_upload_denied"] = status == 403

    except (RuntimeError, requests.RequestException, KeyError) as error:
        print(f"\nTEST EXECUTION ERROR: {error}")

    finally:
        print("\n========== CLEANUP ==========")

        if tests_started:
            results["cleanup"] = cleanup_datasets()

        logout_all()

    # --------------------------------
    # 5. FINAL RESULTS
    # --------------------------------

    print("\n========== RBAC TEST RESULTS ==========")

    for test_name, passed in results.items():
        print(
            f"{test_name}: "
            f"{'PASS' if passed else 'FAIL'}"
        )

    expected_tests = [
        "admin_upload",
        "admin_list",
        "admin_detail",
        "admin_delete",
        "analyst_upload",
        "analyst_list",
        "analyst_detail",
        "analyst_delete_denied",
        "viewer_list",
        "viewer_detail",
        "viewer_delete_denied",
        "viewer_upload_denied",
        "cleanup",
    ]

    all_passed = (
        tests_started
        and all(
            results.get(test_name, False)
            for test_name in expected_tests
        )
    )

    print("\n========================================")

    if all_passed:
        print("RBAC TEST: PASSED")
    else:
        print("RBAC TEST: FAILED")
        print("Review the individual results above.")


if __name__ == "__main__":
    main()
