#!/bin/zsh
set -eu
umask 077
cd "$(dirname "$0")"
base="$HOME/.config/neural-league"
cli="$base/google-cloud-sdk/bin/gcloud"
export CLOUDSDK_PYTHON="$PWD/.venv/bin/python"
export CLOUDSDK_CONFIG="$base/cloud"
export CLOUDSDK_CORE_DISABLE_USAGE_REPORTING=true
export CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK=true
unset GOOGLE_APPLICATION_CREDENTIALS
sheet='https://docs.google.com/spreadsheets/d/1JNc7BZJJGPmZkOqc5OFfDuZR7j0CJm-Lv0ztrdlQkvI/edit#gid=0'
if [[ ! -f "$base/sheets.json" ]]; then
  if [[ ! -x "$cli" ]]; then
    echo 'Google Cloud CLI is missing. See README.txt for manual setup.'
    exit 1
  fi
  if [[ ! -s "$base/project" ]]; then
    echo "tnl-enquiries-$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(5))')" > "$base/project"
  fi
  project=$(cat "$base/project")
  account="website-enquiries@$project.iam.gserviceaccount.com"
  echo "Sign in to Google Cloud with the clinic account."
  echo "This creates project $project, enables Sheets, Drive and IAM, and creates a dedicated service account."
  echo "Its private key stays in $base/sheets.json. No billing account will be linked."
  if [[ -z "$("$cli" auth list --filter=status:ACTIVE --format='value(account)')" ]]; then
    "$cli" auth login --brief
  fi
  if ! "$cli" projects describe "$project" >/dev/null 2>&1; then
    "$cli" projects create "$project" --name="Neural League Enquiries"
  fi
  "$cli" services enable iam.googleapis.com sheets.googleapis.com drive.googleapis.com --project="$project"
  if ! "$cli" iam service-accounts describe "$account" --project="$project" >/dev/null 2>&1; then
    "$cli" iam service-accounts create website-enquiries --display-name="Website enquiries" --project="$project"
  fi
  for delay in 2 5 10 15; do
    sleep "$delay"
    if "$cli" iam service-accounts keys create "$base/sheets.json" --iam-account="$account" --project="$project"; then
      break
    fi
    [[ ! -e "$base/sheets.json" ]] || exit 1
  done
  [[ -s "$base/sheets.json" ]] || exit 1
  "$cli" auth revoke --quiet || echo "Please sign out of the dedicated Google Cloud CLI configuration manually."
fi
email=$(.venv/bin/python -c 'import json, sheets; print(json.loads(sheets.KEY.read_text())["client_email"])')
echo
echo 'Open the spreadsheet below and keep General access set to Restricted.'
echo "$sheet"
echo 'Share this spreadsheet as Editor with this exact service account:'
echo "$email"
echo
read -r 'reply?After sharing, press Return to verify and start the website. '
exec .venv/bin/python -B server.py --open
