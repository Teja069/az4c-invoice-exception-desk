import json
import os
import unittest
from unittest.mock import patch

from app.model import HostedModel, ModelFailure
from app.__main__ import score_case


class ModelTests(unittest.TestCase):
    def test_console_supports_unicode_model_rationale(self):
        from app.__main__ import configure_console
        with patch('sys.stdout') as stdout, patch('sys.stderr') as stderr:
            configure_console()
            stdout.reconfigure.assert_called_once_with(encoding='utf-8',errors='replace')
            stderr.reconfigure.assert_called_once_with(encoding='utf-8',errors='replace')

    def test_http_sets_application_user_agent(self):
        import io
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = io.StringIO('{"choices":[]}')
        with patch.dict(os.environ, {'GROQ_API_KEY':'test-placeholder','GROQ_BASE_URL':'https://api.groq.com','MODEL_PROVIDER':'groq'}), patch('urllib.request.urlopen',return_value=response) as open_url:
            HostedModel(lambda *a,**k:None)._http({'model':'test'})
            self.assertEqual(open_url.call_args.args[0].get_header('User-agent'),'AZ4C-Invoice-Desk/1.0')

    def test_invalid_json_is_retried_and_logged(self):
        events, calls = [], []
        replies = ['not json', '{"ok":true}']
        def transport(body):
            calls.append(body)
            return {'choices': [{'message': {'content': replies.pop(0)}}]}
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-placeholder', 'GROQ_BASE_URL': 'https://api.groq.com', 'MODEL_PROVIDER': 'groq'}):
            model = HostedModel(lambda event, **kw: events.append(event), transport, lambda _: None)
            result = model.ask('tax', {'task': 'test'}, lambda r: None)
        self.assertTrue(result['ok'])
        self.assertEqual(len(calls), 2)
        self.assertIn('model_validation_error', events)

    def test_semantic_failure_is_bounded(self):
        calls = []
        def transport(body):
            calls.append(body)
            return {'choices': [{'message': {'content': '{}'}}]}
        def reject(reply):
            raise ValueError('wrong findings')
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-placeholder', 'GROQ_BASE_URL': 'https://api.groq.com', 'MODEL_PROVIDER': 'groq'}):
            with self.assertRaises(ModelFailure):
                HostedModel(lambda *a, **k: None, transport, lambda _: None).ask('tax', {}, reject)
        self.assertEqual(len(calls), 3)

    def test_rate_limit_retried(self):
        import urllib.error
        calls = []
        def transport(body):
            calls.append(body)
            if len(calls) == 1:
                raise urllib.error.HTTPError('https://api.groq.com', 429, 'rate limit', {'Retry-After': '1'}, None)
            return {'choices': [{'message': {'content': '{"ok":true}'}}]}
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-placeholder', 'GROQ_BASE_URL': 'https://api.groq.com', 'MODEL_PROVIDER': 'groq'}):
            HostedModel(lambda *a, **k: None, transport, lambda _: None).ask('tax', {}, lambda _: None)
        self.assertEqual(len(calls), 2)

    def test_fractional_retry_after_is_honored(self):
        import urllib.error
        calls=[]
        def transport(body):
            calls.append(body)
            if len(calls)==1:
                raise urllib.error.HTTPError('https://api.groq.com',429,'rate limit',{'Retry-After':'15.5'},None)
            return {'choices':[{'message':{'content':'{}'}}]}
        with patch.dict(os.environ,{'GROQ_API_KEY':'test-placeholder','GROQ_BASE_URL':'https://api.groq.com','MODEL_PROVIDER':'groq'}):
            delays=[]
            HostedModel(lambda *a,**k:None,transport,delays.append).ask('tax',{},lambda _:None)
        self.assertIn(15.5,delays)

    def test_score_checks_all_scored_fields(self):
        result = {'decision': 'pay', 'reason_code': 'CLEAN_MATCH', 'amount': 100, 'citations': ['PO-1'], 'needs_human': False}
        expected = {'decision': 'pay', 'reason_code': ['CLEAN_MATCH'], 'amount': {'value': 100, 'tolerance': 1}, 'must_cite': ['PO-1'], 'needs_human': False}
        self.assertEqual(score_case(result, expected), 1)
        self.assertLess(score_case({**result, 'citations': []}, expected), 1)


if __name__ == '__main__':
    unittest.main()
