import importlib.util, os, sys, unittest
from unittest.mock import patch, MagicMock
os.environ.update(SECRET_KEY='test-key-for-local-checks-only', ADMIN_USERNAME='colin')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server
from django.contrib.auth.hashers import make_password
from django.test import Client
os.environ['ADMIN_PASSWORD_HASH'] = make_password('test-organizer-password')

class BackendChecks(unittest.TestCase):
 def setUp(self): self.client=Client(enforce_csrf_checks=True, HTTP_ORIGIN='https://testserver')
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

if __name__ == '__main__':
 unittest.main()
