"""Validate stored YouTube OAuth credentials without uploading or modifying videos."""
import argparse
from pathlib import Path

# Executed by path from the repository root; this script's directory is on sys.path.
from youtube_upload import load_credentials, build_youtube_service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-secret", default="client_secret.json")
    parser.add_argument("--token", default="token.json")
    args = parser.parse_args()

    for label, path in (("OAuth client", args.client_secret), ("OAuth token", args.token)):
        if not Path(path).is_file() or Path(path).stat().st_size == 0:
            raise SystemExit(f"FAIL: {label} file is missing or empty.")

    credentials = load_credentials(args.client_secret, args.token)
    if not credentials or not credentials.valid:
        raise SystemExit("FAIL: OAuth credentials are not valid after refresh.")

    # Client construction does not invoke an API endpoint or upload anything.
    build_youtube_service(credentials)
    print("PASS: OAuth token is valid and YouTube API client initialized.")
    print("No channel identity/API permission check was performed; no videos were uploaded.")


if __name__ == "__main__":
    main()
