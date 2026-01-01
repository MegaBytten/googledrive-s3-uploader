import re
import io
from tqdm import tqdm
import json

import boto3
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2 import service_account

import logging

logger = logging.getLogger(__file__)

# --- Google Drive Auth SCOPES --- #
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]


def parse_s3_uri(s3_uri):
    """Helper to parse S3 URI into bucket and prefix (no leading slash in prefix, may be '')."""
    if not s3_uri.startswith("s3://"):
        raise ValueError(f"Invalid S3 URI: {s3_uri}")
    _, _, uri_body = s3_uri.partition("s3://")
    bucket, _, key = uri_body.partition("/")
    return bucket, key


def get_service_account_creds_from_s3(s3_uri, scopes, region):
    """Fetch service account credentials JSON from an S3 URI (e.g. s3://bucket-name/path/to/file.json)"""
    bucket, key = parse_s3_uri(s3_uri)
    if not bucket or not key:
        raise ValueError(f"Invalid S3 URI: {s3_uri} (must be s3://bucket/key)")
    s3 = boto3.client("s3", region_name=region)
    obj = s3.get_object(Bucket=bucket, Key=key)
    data = obj["Body"].read().decode("utf-8")
    info = json.loads(data)
    return service_account.Credentials.from_service_account_info(info, scopes=scopes)


def validate_email(email) -> bool:
    pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"
    return re.match(pattern, email) is not None


def google_auth_flow() -> InstalledAppFlow.credentials:
    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)
    return creds


def find_shared_folder(service, folder_name):
    """Returns ID of first-matching Google Drive folder in Service Account's 'Shared With Me'.
    Folder cannot be trashed.
    """
    query = f"name = '{folder_name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    results = (
        service.files()
        .list(
            q=query,
            fields="files(id, name)",
            corpora="allDrives",
            includeItemsFromAllDrives=True,
            supportsAllDrives=True,
        )
        .execute()
    )

    folders = results.get("files", [])
    if not folders:
        raise ValueError(f"Folder '{folder_name}' not found.")

    if len(folders) > 1:
        raise ValueError(f"Folder {folder_name} returned more than 1 folders!")
    return folders[0]["id"]


def list_files_in_folder(service, folder_id) -> list[str]:
    """Lists all files in a folder, used to iterate"""
    files = []
    page_token = None
    query = f"'{folder_id}' in parents and trashed = false"
    while True:
        response = (
            service.files()
            .list(
                q=query,
                spaces="drive",
                fields="nextPageToken, files(id, name, mimeType)",
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
                pageToken=page_token,
            )
            .execute()
        )
        files.extend(response.get("files", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return files


def upload_to_s3(file_stream, filename, s3_client, bucket, s3_prefix=""):
    """Uploads file to S3 via bytes (file stream)."""
    if s3_prefix and not s3_prefix.endswith("/"):
        s3_prefix += "/"
    s3_key = f"{s3_prefix}{filename}"
    s3_client.upload_fileobj(Fileobj=file_stream, Bucket=bucket, Key=s3_key)


def upload_google_drive_s3(googledrive_folder: str, s3_region: str, s3_upload_uri: str, s3_credential_uri: str):
    """Entrypoint function, given the correct config, authenticates via S3-stored Google Cloud Service Account
    .JSON credentials, identifies first-matching folder, writes all binary files via byte streams to S3.
    """

    # --- Google Drive Auth (Service Account) --- #
    # --- Google Drive Auth (Service Account) --- #
    creds = get_service_account_creds_from_s3(s3_credential_uri, scopes=SCOPES, region=s3_region)
    service = build("drive", "v3", credentials=creds)

    # --- Find Folder & List Files --- #
    folder_id = find_shared_folder(service, googledrive_folder)
    files = list_files_in_folder(service, folder_id)

    if not files:
        logger.warning(f"No files found in folder: {googledrive_folder}")
        return

    s3_client = boto3.client("s3", region_name=s3_region)
    s3_bucket, s3_prefix = parse_s3_uri(s3_upload_uri)

    # --- Download Each File & Upload to S3 --- #
    for file in tqdm(files, desc="Uploading files", unit="file"):
        if file["mimeType"] == "application/vnd.google-apps.folder":  # type:ignore
            continue  # skip nested folders for now

        request = service.files().get_media(fileId=file["id"])  # type:ignore
        file_stream = io.BytesIO()
        downloader = MediaIoBaseDownload(file_stream, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        file_stream.seek(0)
        upload_to_s3(file_stream, file["name"], s3_client, s3_bucket, s3_prefix)  # type:ignore
        file_stream.close()

    print(f"Uploaded {len(files)} file(s) to S3 bucket '{s3_upload_uri}'.")
