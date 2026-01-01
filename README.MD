## Google Cloud / Google Drive Authentication

### GCP Service Account Creation and Authentication
* This service reads data from a particular folder from google drive and uploads to S3.
* To authenticate the service to read from google drive:
    1. Create a Google Cloud Service Account with permissions to read Google Drive APIs.
    2. Generate a .JSON credential set for the Service Account.
    3. Place the .JSON credential set in S3, and provide the `S3 URI` to the file.
* The service pulls a .JSON credential (configurable name) using the provided `S3 URI`.

###  Ensuring Service Account can access files on Google Drive 
* Service Account has an associated email but no files (of course).
* After creating the service account, share folder (**must be uniquely named**) with the SA's email.

### Upload behaviour and considerations
* Shared folder must be uniquely named. Script raises ValueError if more than one folder matches.
* **Only binary files can be uploaded, .jpg, .pdf, .png, etc.**. Google Docs, Sheets, and Slides are not stored as binary files in Drive.
    * FUTURE: GCP Public API for Exporting Google Docs/Sheets/Slides to binary can be used before uploading binary.
* Nested folders in the Shared Folder are skipped.

## Usage
```sh
python -m googledrive_s3_uploader --folder [relative google drive path] --s3-region [s3 region] --s3-prefix [s3 URI] --s3-cred-uri [s3 URI]
python -m googledrive_s3_uploader --folder test --s3-region "eu-west-2" --s3-upload-uri "s3://bucket/dir/subdir/" --s3-cred-uri "s3://bucket/dir/credential.json"
```

## Development
```sh
python -m pip install -e ".[dev]"
python -m ruff format
python -m ruff check
python -m mypy .
python -m pytest
```
