# Configuring Amazon S3 Files Access with AWS Lambda

This guide walks you through setting up Amazon S3 Files (a shared file system backed by S3) with a Lambda function, including all required IAM roles, policies, and VPC configuration.

---

## Reference Documentation

- [Configuring Amazon S3 Files access (Lambda)](https://docs.aws.amazon.com/lambda/latest/dg/configuration-filesystem-s3files.html)
- [Prerequisites for S3 Files (IAM, Security Groups)](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-prereq-policies.html)
- [Getting started with Amazon S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-getting-started.html)
- [Giving Lambda functions access to a VPC](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html)
- [AWS managed policies for Amazon S3 Files](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-files-security-iam-awsmanpol.html)

---

## Architecture Overview

```
Lambda Function (in VPC)
       |
       | NFS (port 2049)
       v
  S3 Files Mount Target  <-->  S3 Files File System  <-->  S3 Bucket
```

---

## Prerequisites

- An AWS account
- An S3 general purpose bucket with **versioning enabled**
- Bucket encryption: SSE-S3 or SSE-KMS
- A VPC with subnets in the same region as your Lambda function

---

## Step 1 — Create the S3 Files File System

1. Go to the **S3 console** → **S3 Files** (left nav)
2. Click **Create file system**
3. Select your S3 bucket as the source
4. AWS will auto-create an IAM role for the file system (see Role A below)
5. Note the **File System ID** (e.g., `fs-xxxxxxxxx`)

> **Note:** S3 bucket versioning must be enabled before creating the file system.

---

## Step 2 — Create Mount Targets

1. In the S3 Files console, open your file system
2. Go to **Network** → **Create mount target**
3. Select the **VPC** and **subnets** where your Lambda will run
4. Assign a **security group** (see Step 3)
5. Repeat for each subnet/AZ your Lambda uses

---

## Step 3 — Configure Security Groups

You need two security group rules to allow NFS traffic between Lambda and the mount target.

| Security Group        | Rule Type | Protocol | Port | Source / Destination          |
|-----------------------|-----------|----------|------|-------------------------------|
| Lambda function SG    | Outbound  | TCP      | 2049 | Mount target security group   |
| Mount target SG       | Inbound   | TCP      | 2049 | Lambda function security group |

---

## Step 4 — IAM Roles and Policies

There are **two IAM roles** involved:

---

### Role A — S3 Files Service Role (for the file system itself)

> This role is **auto-created by AWS** when you create the file system via the console. If creating manually, use the following.

**Trusted entity (Trust Policy):**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowS3FilesAssumeRole",
      "Effect": "Allow",
      "Principal": {
        "Service": "elasticfilesystem.amazonaws.com"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "aws:SourceAccount": "YOUR_ACCOUNT_ID"
        },
        "ArnLike": {
          "aws:SourceArn": "arn:aws:s3files:YOUR_REGION:YOUR_ACCOUNT_ID:file-system/*"
        }
      }
    }
  ]
}
```

**Inline Policy (attach to Role A):**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3BucketPermissions",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket",
        "s3:ListBucketVersions"
      ],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME",
      "Condition": {
        "StringEquals": {
          "aws:ResourceAccount": "YOUR_ACCOUNT_ID"
        }
      }
    },
    {
      "Sid": "S3ObjectPermissions",
      "Effect": "Allow",
      "Action": [
        "s3:AbortMultipartUpload",
        "s3:DeleteObject*",
        "s3:GetObject*",
        "s3:List*",
        "s3:PutObject*"
      ],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceAccount": "YOUR_ACCOUNT_ID"
        }
      }
    },
    {
      "Sid": "EventBridgeManage",
      "Effect": "Allow",
      "Action": [
        "events:DeleteRule",
        "events:DisableRule",
        "events:EnableRule",
        "events:PutRule",
        "events:PutTargets",
        "events:RemoveTargets"
      ],
      "Condition": {
        "StringEquals": {
          "events:ManagedBy": "elasticfilesystem.amazonaws.com"
        }
      },
      "Resource": "arn:aws:events:*:*:rule/DO-NOT-DELETE-S3-Files*"
    },
    {
      "Sid": "EventBridgeRead",
      "Effect": "Allow",
      "Action": [
        "events:DescribeRule",
        "events:ListRuleNamesByTarget",
        "events:ListRules",
        "events:ListTargetsByRule"
      ],
      "Resource": "arn:aws:events:*:*:rule/*"
    }
  ]
}
```

---

### Role B — Lambda Execution Role

Create an IAM role with the following trust policy and attach the policies below.

**Trusted entity (Trust Policy):**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

**Attach these AWS Managed Policies:**

| Policy Name                          | Purpose                                      |
|--------------------------------------|----------------------------------------------|
| `AmazonS3FilesClientReadWriteAccess` | Mount and write to the S3 Files file system  |
| `AWSLambdaVPCAccessExecutionRole`    | Allow Lambda to create ENIs in your VPC      |
| `AWSLambdaBasicExecutionRole`        | CloudWatch Logs access                       |

**Inline Policy — Direct S3 Read Access (attach to Role B):**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3ObjectReadAccess",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion"
      ],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/*"
    },
    {
      "Sid": "S3BucketListAccess",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME"
    }
  ]
}
```

> Replace `YOUR_BUCKET_NAME`, `YOUR_ACCOUNT_ID`, and `YOUR_REGION` with your actual values.

---

## Step 5 — Create the Lambda Function

1. Go to **Lambda console** → **Create function**
2. Runtime: **Python 3.12** (or later)
3. Execution role: select **Role B** created above
4. Memory: set to **512 MB or more** (required for direct S3 reads)
5. VPC: attach to the same VPC as your mount targets
   - Select the subnets with mount targets
   - Assign the Lambda security group from Step 3

---

## Step 6 — Attach the S3 Files File System to Lambda

1. Open your Lambda function → **Configuration** → **File systems**
2. Click **Add file system**
3. Select **S3 Files**
4. Choose your **S3 file system** from the dropdown
5. Choose or create an **access point** (auto-created with UID/GID 1000:1000 if none exist)
6. Set **Local mount path**: `/mnt/s3files`
7. Click **Save**

---

## Step 7 — Deploy and Test the Lambda Function

Create a file `lambda_function.py` with the following code:

```python
import os
import json
import time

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
```

Deploy and invoke the function. A successful response looks like:

```json
{
  "statusCode": 200,
  "body": {
    "list_files": ["lambda_test.txt"],
    "write": "success",
    "read": "Hello from Lambda! Timestamp: 1713456789.123\n",
    "free_space_gb": 1024.0
  }
}
```

---

## Troubleshooting

| Symptom                          | Likely Cause                                                                 |
|----------------------------------|------------------------------------------------------------------------------|
| `list_files_error: No such file` | Mount path wrong or file system not attached yet                             |
| `Permission denied` on write     | Missing `s3files:ClientWrite` or `AmazonS3FilesClientReadWriteAccess` policy |
| Lambda timeout on cold start     | Mount target not in same subnet/AZ as Lambda                                 |
| NFS connection refused           | Security group missing TCP 2049 inbound/outbound rules                       |
| Slow reads                       | Lambda memory below 512 MB — direct S3 reads disabled                       |

---

## Placeholder Reference

| Placeholder        | Replace With                        |
|--------------------|-------------------------------------|
| `YOUR_BUCKET_NAME` | Your S3 bucket name                 |
| `YOUR_ACCOUNT_ID`  | Your 12-digit AWS account ID        |
| `YOUR_REGION`      | AWS region (e.g., `us-east-1`)      |
