"""Append consultation requests to the clinic's private Web tab."""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials
from requests import RequestException

BOOK = '1JNc7BZJJGPmZkOqc5OFfDuZR7j0CJm-Lv0ztrdlQkvI'
VALUES = f'https://sheets.googleapis.com/v4/spreadsheets/{BOOK}/values/Web!'
FILE_INFO = f'https://www.googleapis.com/drive/v3/files/{BOOK}'
HEADERS = ['Date & Time', 'Name', 'Email', 'Phone', 'Concern', 'Message', 'Status']
KEY = Path.home() / '.config' / 'neural-league' / 'sheets.json'


def check_destination(session):
    response = session.get(FILE_INFO, params={'fields': 'capabilities(canEdit),permissions(type,role)'}, timeout=12)
    response.raise_for_status()
    access = response.json()
    permissions = access.get('permissions')
    if access.get('capabilities', {}).get('canEdit') is not True:
        raise ValueError('The website needs Editor access to the spreadsheet.')
    if (not permissions
            or any(p.get('type') not in ('user', 'group') for p in permissions)):
        raise ValueError('Check sharing. Set General access to Restricted.')
    response = session.get(VALUES + 'A1:G1', timeout=12)
    response.raise_for_status()
    if response.json().get('values') != [HEADERS]:
        raise ValueError('Check the Web tab and its seven column titles.')


def append_row(session, fields):
    timestamp = datetime.now(ZoneInfo('Asia/Kolkata')).strftime('%Y-%m-%d %H:%M:%S')
    row = [timestamp, fields['name'], fields['email'], fields['phone'],
           fields['concern'] or 'General enquiry', fields['message'], 'New']
    response = session.post(VALUES + 'A1:G:append',
                            params={'valueInputOption': 'RAW', 'insertDataOption': 'INSERT_ROWS'},
                            json={'values': [row]}, timeout=15)
    response.raise_for_status()
    updates = response.json().get('updates', {})
    if updates.get('updatedRows') != 1 or updates.get('updatedColumns') != 7:
        raise ValueError('Could not confirm the new row.')


def connect(fields=None):
    path = Path(os.environ.get('GOOGLE_APPLICATION_CREDENTIALS', KEY)).expanduser()
    if path.resolve().is_relative_to(Path(__file__).resolve().parent):
        raise ValueError('Move the key outside the website folder.')
    if not path.is_file():
        raise ValueError(f'Missing Google service account key at {path}. See README.txt.')
    try:
        credentials = Credentials.from_service_account_file(
            str(path), scopes=['https://www.googleapis.com/auth/spreadsheets',
                               'https://www.googleapis.com/auth/drive.metadata.readonly'])
        if fields is None:
            print('Required spreadsheet editor:', credentials.service_account_email)
        with AuthorizedSession(credentials) as session:
            check_destination(session)
            if fields is not None:
                append_row(session, fields)
    except (RequestException, GoogleAuthError, OSError) as exc:
        raise ValueError('Check Google credentials, API access and spreadsheet sharing.') from exc
