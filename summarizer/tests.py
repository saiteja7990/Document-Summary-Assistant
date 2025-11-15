from django.test import TestCase, Client
from django.urls import reverse

class SummarizerSmokeTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_index_loads(self):
        resp = self.client.get(reverse('index'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Document Summary Assistant', resp.content.decode('utf-8'))

    def test_summarize_get_not_allowed(self):
        resp = self.client.get(reverse('summarize'))
        self.assertEqual(resp.status_code, 405)

    def test_summarize_post_without_file(self):
        resp = self.client.post(reverse('summarize'), {})
        self.assertEqual(resp.status_code, 400)
