import argparse

from . import upload_google_drive_s3


def main():
    parser = argparse.ArgumentParser(description="Upload all Google Drive files from a folder to S3")
    parser.add_argument("--folder", required=True, help="Google Drive Folder Name or ID")
    parser.add_argument("--s3-region", default="eu-west-2", help="S3 Region, default is eu-west-2")
    parser.add_argument(
        "--s3-upload-uri",
        required=True,
        help="S3 URI where Google Drive folder will be uploaded. Eg. s3://bucket/ or s3://bucket/dir/",
    )
    parser.add_argument(
        "--s3-cred-uri",
        required=True,
        help="S3 URI for GCP Service Account credential .json. Eg. s3://bucket/credential.json",
    )
    args = parser.parse_args()

    upload_google_drive_s3(
        googledrive_folder=args.folder,
        s3_region=args.s3_region,
        s3_upload_uri=args.s3_upload_uri,
        s3_credential_uri=args.s3_cred_uri,
    )


if __name__ == "__main__":
    main()
