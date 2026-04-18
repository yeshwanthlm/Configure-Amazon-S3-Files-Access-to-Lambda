import os
import json
import time

# The mount path you configured in Lambda console
MOUNT_PATH = "/mnt/s3files"

def lambda_handler(event, context):
    results = {}

    # 1. List files at the mount root
    try:
        files = os.listdir(MOUNT_PATH)
        results["list_files"] = files
    except Exception as e:
        results["list_files_error"] = str(e)

    # 2. Write a test file
    test_file = os.path.join(MOUNT_PATH, "lambda_test.txt")
    try:
        with open(test_file, "w") as f:
            f.write(f"Hello from Lambda! Timestamp: {time.time()}\n")
        results["write"] = "success"
    except Exception as e:
        results["write_error"] = str(e)

    # 3. Read it back
    try:
        with open(test_file, "r") as f:
            content = f.read()
        results["read"] = content
    except Exception as e:
        results["read_error"] = str(e)

    # 4. Check free space
    try:
        stat = os.statvfs(MOUNT_PATH)
        free_gb = (stat.f_bavail * stat.f_frsize) / (1024 ** 3)
        results["free_space_gb"] = round(free_gb, 2)
    except Exception as e:
        results["statvfs_error"] = str(e)

    return {
        "statusCode": 200,
        "body": json.dumps(results, indent=2)
    }
