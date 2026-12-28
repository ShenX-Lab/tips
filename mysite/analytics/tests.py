from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from analytics.views import _client_ip, _geo, _is_public_ip


class GeoHelpersTests(SimpleTestCase):
    def test_private_and_public_ips(self):
        self.assertFalse(_is_public_ip('127.0.0.1'))
        self.assertFalse(_is_public_ip('192.168.1.1'))
        self.assertTrue(_is_public_ip('8.8.8.8'))
        self.assertFalse(_is_public_ip('not-an-ip'))

    @override_settings(TIPS_TRUST_PROXY=True)
    def test_client_ip_prefers_real_ip_behind_proxy(self):
        request = SimpleNamespace(
            META={'HTTP_X_REAL_IP': '8.8.8.8', 'REMOTE_ADDR': '10.0.0.1'},
        )
        self.assertEqual(_client_ip(request), '8.8.8.8')

    def test_geo_falls_back_to_xx(self):
        with patch('analytics.views._get_geoip_reader', return_value=None):
            geo = _geo('8.8.8.8')
        self.assertEqual(geo['country_code'], 'XX')
        self.assertEqual(geo['region_name'], '')
        self.assertEqual(geo['latitude'], 0.0)

    def test_geo_returns_region_and_location(self):
        response = SimpleNamespace(
            country=SimpleNamespace(iso_code='US', name='United States'),
            subdivisions=SimpleNamespace(
                most_specific=SimpleNamespace(name='California'),
            ),
            location=SimpleNamespace(latitude=37.4, longitude=-122.1),
        )
        reader = SimpleNamespace(city=lambda ip: response)
        with patch('analytics.views._get_geoip_reader', return_value=reader):
            geo = _geo('8.8.8.8')
        self.assertEqual(geo['country_code'], 'US')
        self.assertEqual(geo['region_name'], 'California')
        self.assertAlmostEqual(geo['latitude'], 37.4)
        self.assertAlmostEqual(geo['longitude'], -122.1)


@override_settings(TIPS_STATS_ENABLED=True, TIPS_STATS_ALLOW_LOCAL=False)
class VisitEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_private_ip_is_ignored(self):
        with patch('analytics.views.connection') as connection_mock:
            response = self.client.post('/tips_api/visit/', REMOTE_ADDR='127.0.0.1')
        self.assertEqual(response.status_code, 204)
        connection_mock.cursor.assert_not_called()

    def test_bot_is_ignored(self):
        with patch('analytics.views.connection') as connection_mock:
            response = self.client.post(
                '/tips_api/visit/',
                REMOTE_ADDR='8.8.8.8',
                HTTP_USER_AGENT='Googlebot/2.1',
            )
        self.assertEqual(response.status_code, 204)
        connection_mock.cursor.assert_not_called()
