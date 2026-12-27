"""Local site and consultation endpoint."""
import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import mimetypes

import sheets

gmail_password = None
CLINIC_EMAIL = 'dr.raksha.physio@gmail.com'
ROOT = Path(__file__).resolve().parent
LIMITS = dict(name=100, email=150, phone=25, concern=100, message=1200)
ADDRESS = re.compile(r"[A-Za-z0-9_+%'-]+(?:\.[A-Za-z0-9_+%'-]+)*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def validate(data):
    if not isinstance(data, dict):
        raise ValueError
    fields = {}
    for key, limit in LIMITS.items():
        value = data.get(key, '')
        if not isinstance(value, str) or len(value) > limit or '\x00' in value:
            raise ValueError
        if key != 'message' and ('\r' in value or '\n' in value):
            raise ValueError
        fields[key] = value.strip()
    if not fields['name'] or not ADDRESS.fullmatch(fields['email']):
        raise ValueError
    return fields


def send_enquiry(fields):
    env = os.environ
    user = env.get('SMTP_USER', CLINIC_EMAIL)
    sender = env.get('SMTP_FROM', user)
    recipient = env.get('CONTACT_EMAIL', CLINIC_EMAIL)
    if not ADDRESS.fullmatch(sender) or not ADDRESS.fullmatch(recipient):
        raise ValueError
    msg = EmailMessage()
    msg['Subject'] = 'The Neural League | Consultation enquiry'
    msg['From'] = sender
    msg['To'] = recipient
    msg['Reply-To'] = fields['email']
    msg.set_content(
        f"Name: {fields['name']}\nEmail: {fields['email']}\n"
        f"Phone: {fields['phone'] or 'Not provided'}\n"
        f"Area of concern: {fields['concern'] or 'General enquiry'}\n\n"
        f"Message:\n{fields['message'] or 'Not provided'}\n"
    )
    port = int(env.get('SMTP_PORT', '465'))
    context = ssl.create_default_context()
    host, password = env.get('SMTP_HOST', 'smtp.gmail.com'), gmail_password or env['SMTP_PASSWORD']
    if port == 465:
        smtp = smtplib.SMTP_SSL(host, port, timeout=15, context=context)
    else:
        smtp = smtplib.SMTP(host, port, timeout=15)
    try:
        if port != 465:
            smtp.starttls(context=context)
        smtp.login(user, password)
        smtp.send_message(msg)
    finally:
        smtp.close()


class Handler(BaseHTTPRequestHandler):
    enquiries_ready = False

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ('/', '/index.html'):
            file = ROOT / 'index.html'
        elif re.fullmatch(r'/assets/[\w-]+\.(?:svg|jpg|png|webp)', path):
            file = ROOT / path[1:]
        else:
            return self.send_error(404)
        if not file.is_file():
            return self.send_error(404)
        content = file.read_bytes()
        if file.name == 'index.html' and not self.enquiries_ready:
            try:
                sheets.connect()
                type(self).enquiries_ready = True
            except ValueError:
                pass
        if self.enquiries_ready and file.name == 'index.html':
            content = content.replace(b'<fieldset class="enquiry-fields" disabled>', b'<fieldset class="enquiry-fields">')
            content = content.replace(b'Online enquiries are currently unavailable. Please try again later.', b'')
        if gmail_password and file.name == 'index.html':
            content = content.replace(b'The Neural League will store your enquiry in Google Sheets to follow up with you.',
                                      b'Your details will be emailed to The Neural League.')
        return self.reply(200, content, mimetypes.guess_type(file.name)[0])

    def reply(self, code, body=b'{"sent":false}', mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != '/api/enquiry':
            return self.reply(404)
        if self.headers.get_content_type() != 'application/json':
            return self.reply(415)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16384:
                return self.reply(413)
            fields = validate(json.loads(self.rfile.read(size)))
        except (ValueError, RecursionError):
            return self.reply(400)
        try:
            if gmail_password:
                send_enquiry(fields)
            else:
                sheets.connect(fields)
        except (KeyError, ValueError, OSError, smtplib.SMTPException, OverflowError):
            return self.reply(503)
        return self.reply(200, b'{"sent":true}')


if __name__ == '__main__':
    import sys
    if '--gmail' in sys.argv:
        from getpass import getpass
        if not sys.stdin.isatty():
            sys.exit('Open this launcher in Terminal.')
        password = getpass(f'Google app password for {CLINIC_EMAIL} (hidden): ').replace(' ', '')
        if len(password) != 16:
            sys.exit('Please use a 16-character Google app password.')
        os.environ.update(SMTP_HOST='smtp.gmail.com', SMTP_PORT='465', SMTP_USER=CLINIC_EMAIL,
                          SMTP_FROM=CLINIC_EMAIL, CONTACT_EMAIL=CLINIC_EMAIL)
        gmail_password = password
        try:
            with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=15, context=ssl.create_default_context()) as smtp:
                smtp.login(CLINIC_EMAIL, password)
        except OSError:
            sys.exit('Could not sign in to Gmail. Check the connection and app password.')
        Handler.enquiries_ready = True
    else:
        if not os.getenv('GOOGLE_APPLICATION_CREDENTIALS') and not sheets.KEY.is_file() and '--open' in sys.argv and sys.stdin.isatty():
            import shlex
            print('Drag the Google service account JSON file into Terminal and press Return.')
            print('Use a file outside the website folder. See README.txt for setup.')
            paths = shlex.split(input('File path: '))
            if len(paths) != 1:
                sys.exit('Expected one JSON file.')
            os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = paths[0]
        try:
            sheets.connect()
            Handler.enquiries_ready = True
        except ValueError as error:
            if '--open' in sys.argv:
                sys.exit(str(error))
            print('Preview only.', error, flush=True)
    with ThreadingHTTPServer(('127.0.0.1', 8001), Handler) as server:
        print('http://127.0.0.1:8001/#contact', flush=True)
        if '--open' in sys.argv or '--gmail' in sys.argv:
            import webbrowser
            webbrowser.open('http://127.0.0.1:8001/#contact')
        server.serve_forever()
