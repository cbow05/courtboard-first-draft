import importlib.util, os, sys, unittest
from unittest.mock import patch, MagicMock
os.environ.update(SECRET_KEY='test-key-for-local-checks-only', ADMIN_USERNAME='colin')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server
from django.contrib.auth.hashers import make_password
from django.test import Client
os.environ['ADMIN_PASSWORD_HASH'] = make_password('test-organizer-password')

class BackendChecks(unittest.TestCase):
 def setUp(self):
  server.organizer_password_hash.cache_clear()
  self.client=Client(enforce_csrf_checks=True, HTTP_ORIGIN='https://testserver')
 def tearDown(self): server.organizer_password_hash.cache_clear()
 def token(self):
  self.client.get('/login/', secure=True)
  return self.client.cookies['csrftoken'].value
 def test_private_workspace(self):
  self.assertEqual(self.client.get('/', secure=True).status_code,302)
  self.assertEqual(self.client.get('/api/workspace/', secure=True).status_code,401)
 def test_csrf_required(self):
  self.assertEqual(self.client.post('/login/',{'username':'colin','password':'test-organizer-password'},secure=True).status_code,403)
 def test_login_logout_and_private_dashboard(self):
  csrf=self.token()
  with patch('server.connect') as connect:
   connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value=(1,)
   self.assertEqual(self.client.post('/login/',{'username':'colin','password':'incorrect','csrfmiddlewaretoken':csrf},secure=True).status_code,400)
   response=self.client.post('/login/',{'username':'colin','password':'test-organizer-password','csrfmiddlewaretoken':csrf},secure=True)
  self.assertEqual(response.status_code,302)
  self.assertIn(b'data-hosted="true"', self.client.get('/',secure=True).content)
  self.assertIn(b'Administrator',self.client.get('/',secure=True).content)
  csrf=self.client.cookies['csrftoken'].value
  self.assertEqual(self.client.post('/logout/',{'csrfmiddlewaretoken':csrf},secure=True).status_code,302)
  self.assertEqual(self.client.get('/api/workspace/',secure=True).status_code,401)
 def test_state_validation(self):
  self.assertTrue(server.valid_state({'leagues':[],'selected':None}))
  self.assertFalse(server.valid_state({'leagues':[],'selected':'missing'}))
  self.assertFalse(server.valid_state({'leagues':'bad','selected':None}))
 def test_write_requires_auth_and_csrf(self):
  self.assertEqual(self.client.put('/api/workspace/',data='{}',content_type='application/json',secure=True).status_code,403)
 def test_static_no_path_traversal(self):
  self.assertEqual(self.client.get('/style.css',secure=True).status_code,200)
  self.assertEqual(self.client.get('/server.py',secure=True).status_code,404)
 def test_shared_throttle(self):
  csrf=self.token()
  with patch('server.connect') as connect:
   connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value=(101,)
   response=self.client.post('/login/',{'username':'colin','password':'test-organizer-password','csrfmiddlewaretoken':csrf},secure=True)
  self.assertEqual(response.status_code,429)
 def test_normal_password_configuration(self):
  with patch.dict(os.environ, {'SECRET_KEY':'test-key', 'ADMIN_USERNAME':'colin', 'ADMIN_PASSWORD':'test-organizer-password'}, clear=True):
   csrf=self.token()
   with patch('server.connect') as connect:
    connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value=(1,)
    bad=self.client.post('/login/',{'username':'colin','password':'incorrect','csrfmiddlewaretoken':csrf},secure=True)
    self.assertEqual(bad.status_code,400)
    good=self.client.post('/login/',{'username':'colin','password':'test-organizer-password','csrfmiddlewaretoken':csrf},secure=True)
   self.assertEqual(good.status_code,302)
 def test_password_hash_takes_precedence(self):
  with patch.dict(os.environ, {'ADMIN_PASSWORD':'different-password'}):
   encoded=server.organizer_password_hash()
   self.assertTrue(server.check_password('test-organizer-password',encoded))
   self.assertFalse(server.check_password('different-password',encoded))
 def test_missing_password_configuration_fails_closed(self):
  with patch.dict(os.environ, {}, clear=True):
   with self.assertRaises(server.ImproperlyConfigured): server.organizer_password_hash()

if __name__ == '__main__':
 unittest.main()
