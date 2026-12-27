import io
import json
import os
import unittest
from unittest.mock import patch
from server import Handler


class EnquiryTest(unittest.TestCase):
    def post(self, **changes):
        data = dict(name='Sample Visitor', email='sample@example.org', phone='12345',
                    concern='General enquiry', message='Please call tomorrow.')
        data.update(changes)
        body = json.dumps(data).encode()
        handler = Handler.__new__(Handler)
        handler.path = '/api/enquiry'
        from email.message import Message
        handler.headers = Message()
        handler.headers['Content-Type'] = 'application/json'
        handler.headers['Content-Length'] = str(len(body))
        handler.rfile = io.BytesIO(body)
        handler.reply = lambda status, payload=None: (status, payload)
        return handler.do_POST()

    @patch.dict(os.environ, dict(SMTP_HOST='smtp.example.org', SMTP_USER='site@example.org',
                                 CONTACT_EMAIL='clinic@example.org', SMTP_PASSWORD='fake'), clear=True)
    @patch('server.gmail_password', 'fake')
    @patch('server.smtplib.SMTP_SSL')
    def test_send(self, smtp):
        self.assertEqual(self.post(), (200, b'{"sent":true}'))
        msg, = smtp.return_value.send_message.call_args.args
        self.assertEqual(msg['To'], 'clinic@example.org')
        self.assertEqual(msg['Reply-To'], 'sample@example.org')
        for value in ('Sample Visitor', 'sample@example.org', '12345', 'General enquiry', 'Please call tomorrow.'):
            self.assertIn(value, msg.get_content())
        smtp.return_value.send_message.side_effect = OSError
        self.assertEqual(self.post()[0], 503)

    @patch.dict(os.environ, {'SMTP_PASSWORD': 'fake'}, clear=True)
    @patch('server.gmail_password', 'fake')
    @patch('server.smtplib.SMTP_SSL')
    def test_gmail_defaults(self, smtp):
        self.assertEqual(self.post()[0], 200)
        self.assertEqual(smtp.call_args.args, ('smtp.gmail.com', 465))
        smtp.return_value.login.assert_called_once_with('dr.raksha.physio@gmail.com', 'fake')
        msg, = smtp.return_value.send_message.call_args.args
        self.assertEqual(msg['To'], 'dr.raksha.physio@gmail.com')
        self.assertEqual(msg['From'], msg['To'])

    @patch.dict(os.environ, {}, clear=True)
    @patch('sheets.Path.is_file', return_value=False)
    def test_invalid_and_unconfigured(self, exists):
        self.assertEqual(self.post()[0], 503)
        self.assertEqual(self.post(name=' ')[0], 400)
        self.assertEqual(self.post(email='a@example.org\r\nBcc: b@example.org')[0], 400)
        self.assertEqual(self.post(message='x' * 1201)[0], 400)

    @patch('sheets.Credentials.from_service_account_file')
    @patch('sheets.Path.is_file', return_value=True)
    @patch('sheets.AuthorizedSession')
    def test_sheet(self, authorized, exists, credentials):
        from sheets import HEADERS, VALUES
        client = authorized.return_value.__enter__.return_value
        access = {'capabilities': {'canEdit': True}, 'permissions': [{'type': 'user', 'role': 'owner'}]}
        header = {'values': [HEADERS]}
        client.get.return_value.json.side_effect = [
            {'capabilities': {'canEdit': True}, 'permissions': [{'type': 'anyone', 'role': 'writer'}]},
            access, {'values': [['wrong']]}, access, header, access, header]
        self.assertEqual(self.post()[0], 503)
        self.assertEqual(self.post()[0], 503)
        client.post.assert_not_called()
        client.post.return_value.json.return_value = {'updates': {'updatedRows': 1, 'updatedColumns': 7}}
        self.assertEqual(self.post(message='=1+1', phone='+910000')[0], 200)
        args, options = client.post.call_args
        self.assertEqual(args[0], VALUES + 'A1:G:append')
        self.assertEqual(options['params']['valueInputOption'], 'RAW')
        self.assertEqual(options['json']['values'][0][1:], ['Sample Visitor', 'sample@example.org',
                         '+910000', 'General enquiry', '=1+1', 'New'])
        client.post.return_value.json.return_value = {}
        self.assertEqual(self.post()[0], 503)

    @patch('sheets.Credentials.from_service_account_file')
    @patch('sheets.AuthorizedSession')
    def test_http_form(self, authorized, credentials):
        from threading import Thread
        from urllib.request import urlopen, Request
        from http.server import ThreadingHTTPServer
        from sheets import HEADERS
        client = authorized.return_value.__enter__.return_value
        client.get.return_value.json.side_effect = [
            {'capabilities': {'canEdit': True}, 'permissions': [{'type': 'user', 'role': 'owner'}]}, {'values': [HEADERS]}]
        client.post.return_value.json.return_value = {'updates': {'updatedRows': 1, 'updatedColumns': 7}}
        with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            url = 'http://127.0.0.1:%d' % server.server_port
            with patch('sheets.connect', side_effect=ValueError), urlopen(url) as response:
                self.assertIn(b'enquiry-fields" disabled', response.read())
            with patch.object(Handler, 'enquiries_ready', True), urlopen(url) as response:
                html = response.read()
                self.assertNotIn(b'enquiry-fields" disabled', html)
                self.assertIn(b'action="/api/enquiry"', html)
            data = dict(name='Test Visitor', email='test@example.org', phone='+910000',
                        concern='General enquiry', message='Test message')
            req = Request(url + '/api/enquiry', json.dumps(data).encode(), {'Content-Type': 'application/json'})
            with patch('sheets.Path.is_file', return_value=True), urlopen(req) as response:
                self.assertEqual(json.load(response), {'sent': True})
            self.assertEqual(client.post.call_args.kwargs['json']['values'][0][1:], [*data.values(), 'New'])
            server.shutdown()
