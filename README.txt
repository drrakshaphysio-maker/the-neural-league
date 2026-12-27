PUBLISHING UPDATES
Push changes to main in https://github.com/drrakshaphysio-maker/the-neural-league
GitHub Actions tests the form, builds the public files and publishes to
https://dr-raksha-physio.pages.dev/ before checking the enquiry API.
Review results or manually rerun at
https://github.com/drrakshaphysio-maker/the-neural-league/actions

Cloudflare Pages project dr-raksha-physio uses the production secret
SHEETS_CREDENTIALS. Never put this key in Git or the public build.
GitHub Actions uses repository variable CLOUDFLARE_ACCOUNT_ID and secret
CLOUDFLARE_API_TOKEN with Cloudflare Pages Edit for the clinic account.
To check locally, run node --test test-cloudflare.mjs and
node build-cloudflare.mjs --pages. Only dist/pages is published.

THE NEURAL LEAGUE — LANDING PAGE STARTER
=======================================

GOOGLE SHEETS SETUP ON THIS MAC
Double-click Connect Google Sheets.command for first-time setup. Sign in to Google
Cloud with the clinic account. The launcher creates a dedicated project and
service account, enables the APIs and stores the private key outside the website.
Keep the sheet Restricted and share it as Editor with the email shown in Terminal.
Press Return to verify and start the site. Use Start Enquiries.command on later runs.
The Google Cloud CLI is installed under ~/.config/neural-league/google-cloud-sdk.

MANUAL GOOGLE SHEETS SETUP
1. Open https://docs.google.com/spreadsheets/d/1JNc7BZJJGPmZkOqc5OFfDuZR7j0CJm-Lv0ztrdlQkvI/edit#gid=0
   Under Share, set General access to Restricted. Review named users and groups.
   Keep the existing Web tab and A1:G1 headings. Each submission appends an
   India-time timestamp, name, email, phone, concern, message and New status.
2. In the same Google Cloud project, enable both APIs
   https://console.cloud.google.com/apis/library/sheets.googleapis.com
   https://console.cloud.google.com/apis/library/drive.googleapis.com
3. At https://console.cloud.google.com/iam-admin/serviceaccounts create a dedicated
   service account. No project role is needed. Share only the spreadsheet with
   the service account email as Editor. Under Keys, select Add key, Create new
   key, JSON. Keep this private file outside the project. Never paste it in chat.
4. Double-click Start Enquiries.command on Mac. Drag the downloaded JSON file
   into the Terminal prompt and press Return. To avoid the prompt, store it at
   ~/.config/neural-league/sheets.json or set GOOGLE_APPLICATION_CREDENTIALS.
   The launcher checks sharing and headers before opening the website.
5. Keep Terminal open. Submit a fictional test enquiry and check the new Web row.
   Press Control-C to stop. Static preview servers cannot save submissions.
   A network interruption may leave delivery uncertain. Check the sheet before retrying.

The Python 3.12 environment is installed locally. To recreate it on a new computer
  python3.12 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
  .venv/bin/python -B -m unittest
For local preview only run .venv/bin/python server.py
For the separate Gmail-only mode run .venv/bin/python server.py --gmail
It prompts for a Gmail app password. Sheets mode does not email submissions.
The local server listens on 127.0.0.1:8001. For production use managed
credentials, HTTPS, rate limits and a production application server.

HOW TO CUSTOMISE

FOUNDER PHOTO:
- The founder portrait is stored at assets/founder.jpg.
- The founder section identifies Dr. Raksha Mewada as Neurophysiotherapist.

BRANDING:
- Update colours under :root in the <style> block.
- The built-in SVG logo is a starter brand mark, not an existing registered logo.
- Fonts load from Google Fonts when an internet connection is present; local fallbacks work without it.

PHOTOGRAPHY:
- The approach photo is stored at assets/guided-leg-stretch.jpg. The hero uses a Pexels photo with an SVG fallback.
- Preview hero photo: https://www.pexels.com/photo/physiotherapist-instructing-a-patient-on-how-to-exercise-20860593/
- Credit: Funkcinės Terapijos Centras / Pexels (this photo is listed as free-to-use on Pexels; verify their license before public launch).
- The included SVG illustrations and placeholder are editable sample assets.

PUBLISHING CHECKLIST:
- Review the founder introduction.
- Confirm that the listed care areas match your real services and qualifications.
- Decide whether consultations are online, at a clinic, at home or a combination; this draft deliberately does not assume availability.
- Add real contact details, service city/address and booking process.
- Check all written claims and add privacy / consent policies before collecting enquiries.
- The landing page includes no invented success figures, patient testimonials, reviews or clinical credentials.

The enquiry form requires the Python backend.

