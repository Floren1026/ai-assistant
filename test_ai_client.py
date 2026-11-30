import io
import json
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from ai_client import chat, validate

class Tests(unittest.TestCase):
    def test_request(self):
        response = io.BytesIO(json.dumps({'choices':[{'message':{'content':'hello'}}]}).encode())
        opener = MagicMock()
        opener.open.return_value = response
        with patch('ai_client.request.build_opener', return_value=opener):
            self.assertEqual(chat(dict(base_url='https://example.com/v1', model='test', api_key='secret'), [{'role':'user','content':'hi'}]), 'hello')
        req = opener.open.call_args[0][0]
        self.assertEqual(req.full_url, 'https://example.com/v1/chat/completions')
        self.assertEqual(req.get_header('Authorization'), 'Bearer secret')
        self.assertFalse(json.loads(req.data)['stream'])
    def test_error(self):
        opener = MagicMock()
        opener.open.side_effect = HTTPError('https://example.com', 401, '', {}, None)
        with patch('ai_client.request.build_opener', return_value=opener):
            with self.assertRaisesRegex(ValueError, '401'):
                chat(dict(base_url='https://example.com', model='test'), [])
    def test_validation(self):
        for url in ['http://example.com', 'https://user:pass@example.com', 'file:///test']:
            with self.assertRaises(ValueError): validate(dict(base_url=url, model='x'))

if __name__ == '__main__': unittest.main()
