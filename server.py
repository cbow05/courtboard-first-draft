"""Small, authenticated backend for the independently deployed Courtboard draft."""
import json
import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

import django
import psycopg
from django.conf import settings

ROOT = Path(__file__).resolve().parent
settings.configure(
    SECRET_KEY=os.environ['SECRET_KEY'], DEBUG=False,
    ALLOWED_HOSTS=os.environ.get('ALLOWED_HOSTS', 'courtboard-colin-bowers.onrender.com,localhost,127.0.0.1,testserver').split(','),
    ROOT_URLCONF=__name__,
    MIDDLEWARE=['django.middleware.security.SecurityMiddleware',
                'django.contrib.sessions.middleware.SessionMiddleware',
                'django.middleware.csrf.CsrfViewMiddleware',
                'django.middleware.clickjacking.XFrameOptionsMiddleware'],
    INSTALLED_APPS=[], SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies',
    SESSION_COOKIE_NAME='courtboard_draft_session', SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_AGE=28800,
    CSRF_COOKIE_SECURE=True, SECURE_CONTENT_TYPE_NOSNIFF=True,
    SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'),
    DATA_UPLOAD_MAX_MEMORY_SIZE=1048576,
    TEMPLATES=[{'BACKEND': 'django.template.backends.django.DjangoTemplates'}],
)
django.setup()

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import redirect
from django.template import engines
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from psycopg.types.json import Jsonb


def connect():
    return psycopg.connect(os.environ['DATABASE_URL'], sslmode='require', prepare_threshold=None, connect_timeout=10)


def initialize():
    # Deliberately independent of the full application's Django tables.
    with connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS courtboard_draft_workspace (id integer PRIMARY KEY CHECK (id=1), revision integer NOT NULL DEFAULT 0, data jsonb NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS courtboard_draft_login_limit (id integer PRIMARY KEY CHECK (id=1), window_start timestamptz NOT NULL DEFAULT now(), attempts integer NOT NULL DEFAULT 0)')
        db.execute('ALTER TABLE courtboard_draft_workspace ENABLE ROW LEVEL SECURITY')
        db.execute('ALTER TABLE courtboard_draft_login_limit ENABLE ROW LEVEL SECURITY')
        teams = [dict(id=str(i), name=name, one=one, two=two) for i, (name, one, two) in enumerate([
            ('Kitchen Crew', 'Alex', 'Jordan'), ('Dink Squad', 'Taylor', 'Morgan'),
            ('Court Jesters', 'Casey', 'Sam'), ('Net Results', 'Jamie', 'Riley')])]
        matches = [dict(a=a['id'], b=b['id'], scoreA=None, scoreB=None) for i,a in enumerate(teams) for b in teams[i+1:]]
        matches[0].update(scoreA=11, scoreB=7)
        sample = dict(id='sample', sample=True, name='Tuesday Night Doubles', location='Community courts', level='Intermediate', division='Mixed doubles', date='2027-01-12', teams=teams, matches=matches)
        db.execute('INSERT INTO courtboard_draft_workspace (id,data) VALUES (1,%s) ON CONFLICT DO NOTHING', (Jsonb({'leagues': [sample], 'selected': 'sample'}),))
        db.execute('INSERT INTO courtboard_draft_login_limit (id) VALUES (1) ON CONFLICT DO NOTHING')


def authenticated(request):
    return request.session.get('organizer') == os.environ.get('ADMIN_USERNAME', 'colin')


@lru_cache(maxsize=1)
def organizer_password_hash():
    encoded = os.environ.get('ADMIN_PASSWORD_HASH')
    if encoded:
        return encoded
    password = os.environ.get('ADMIN_PASSWORD')
    if not password:
        raise ImproperlyConfigured('Set ADMIN_PASSWORD or ADMIN_PASSWORD_HASH in the service environment.')
    return make_password(password)


LOGIN = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Courtboard | Sign in</title><link rel="stylesheet" href="/style.css"></head><body><header><div class="container header-row"><a class="brand" href="/">Courtboard</a><span>Colin Bowers · League manager</span></div></header><main class="container" style="max-width:480px;padding-top:48px"><section class="panel"><h1>Organizer sign in</h1><p>Manage leagues, teams, schedules, and results.</p>{% if error %}<p role="alert">{{ error }}</p>{% endif %}<form method="post"><input type="hidden" name="csrfmiddlewaretoken" value="{{ csrf }}"><label>Username<input name="username" autocomplete="username" required maxlength="80"></label><label>Password<input name="password" type="password" autocomplete="current-password" required maxlength="256"></label><button>Sign in</button></form></section></main></body></html>'''


@never_cache
@require_http_methods(['GET', 'POST'])
def login(request):
    if authenticated(request):
        return redirect('/')
    error = ''
    status = 200
    if request.method == 'POST':
        with connect() as db:
            # Shared across workers and restarts. No user-supplied IP trust needed.
            attempts = db.execute("UPDATE courtboard_draft_login_limit SET attempts=CASE WHEN window_start < now()-interval '15 minutes' THEN 1 ELSE attempts+1 END, window_start=CASE WHEN window_start < now()-interval '15 minutes' THEN now() ELSE window_start END WHERE id=1 RETURNING attempts").fetchone()[0]
        if attempts > 100:
            error, status = 'Too many sign-in attempts. Try again in 15 minutes.', 429
        else:
            correct = check_password(request.POST.get('password', ''), organizer_password_hash())
            if correct and request.POST.get('username') == os.environ.get('ADMIN_USERNAME', 'colin'):
                request.session.flush()
                request.session['organizer'] = os.environ.get('ADMIN_USERNAME', 'colin')
                rotate_token(request)
                return redirect('/')
            error, status = 'Username or password is incorrect.', 400
    page = engines['django'].from_string(LOGIN).render({'csrf': get_token(request), 'error': error})
    response = HttpResponse(page, status=status)
    if status == 429:
        response['Retry-After'] = '900'
    return response


@require_http_methods(['POST'])
def logout(request):
    request.session.flush()
    return redirect('/login/')


@never_cache
def index(request):
    if not authenticated(request):
        return redirect('/login/')
    content = (ROOT / 'index.html').read_text().replace('<body>', '<body data-hosted="true">').replace('<!--ACCOUNT-->', '<div class="account"><span>Colin Bowers · Administrator</span><form method="post" action="/logout/"><input type="hidden" name="csrfmiddlewaretoken" value="' + get_token(request) + '"><button>Sign out</button></form></div>')
    return HttpResponse(content)


def valid_state(data):
    if not isinstance(data, dict) or set(data) != {'leagues', 'selected'}:
        return False
    leagues = data['leagues']
    if not isinstance(leagues, list) or len(leagues) > 100:
        return False
    def text(value, maximum=100):
        return isinstance(value, str) and 0 < len(value.strip()) <= maximum
    ids = set()
    for league in leagues:
        if not isinstance(league, dict) or not all(text(league.get(k)) for k in ['id', 'name', 'level', 'division', 'date']):
            return False
        if league['id'] in ids or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', league['date']):
            return False
        try:
            date.fromisoformat(league['date'])
        except ValueError:
            return False
        ids.add(league['id'])
        if not isinstance(league.get('location'), str) or len(league['location']) > 100:
            return False
        teams, matches = league.get('teams'), league.get('matches')
        if not isinstance(teams, list) or len(teams) > 50 or not isinstance(matches, list) or len(matches) > 1225:
            return False
        team_ids, names = set(), set()
        for team in teams:
            if not isinstance(team, dict) or not all(text(team.get(k), 80) for k in ['id', 'name', 'one', 'two']):
                return False
            if team['id'] in team_ids or team['name'].casefold() in names:
                return False
            team_ids.add(team['id']); names.add(team['name'].casefold())
        pairs = set()
        for match in matches:
            if not isinstance(match, dict) or match.get('a') not in team_ids or match.get('b') not in team_ids or match['a'] == match['b']:
                return False
            pair = tuple(sorted([match['a'], match['b']]))
            if pair in pairs:
                return False
            pairs.add(pair)
            a, b = match.get('scoreA'), match.get('scoreB')
            if (a, b) != (None, None) and not (type(a) is int and type(b) is int and 0 <= a <= 99 and 0 <= b <= 99 and a != b):
                return False
        if matches and len(matches) != len(teams) * (len(teams)-1)//2:
            return False
    return data['selected'] is None or data['selected'] in ids


@never_cache
@require_http_methods(['GET', 'PUT'])
def workspace(request):
    if not authenticated(request):
        return JsonResponse({'error': 'Please sign in again.'}, status=401)
    if request.method == 'GET':
        with connect() as db:
            revision, data = db.execute('SELECT revision,data FROM courtboard_draft_workspace WHERE id=1').fetchone()
        return JsonResponse({'revision': revision, 'state': data})
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict) or type(payload.get('revision')) is not int or not valid_state(payload.get('state')):
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return JsonResponse({'error': 'Invalid league data.'}, status=400)
    with connect() as db:
        row = db.execute('UPDATE courtboard_draft_workspace SET data=%s,revision=revision+1 WHERE id=1 AND revision=%s RETURNING revision', (Jsonb(payload['state']), payload['revision'])).fetchone()
    if row is None:
        return JsonResponse({'error': 'Another session changed this workspace. Reload to see its changes.'}, status=409)
    return JsonResponse({'revision': row[0]})


def asset(request, name):
    types = {'app.js': 'application/javascript', 'style.css': 'text/css'}
    if name not in types:
        return HttpResponse(status=404)
    return HttpResponse((ROOT/name).read_bytes(), content_type=types[name])


urlpatterns = [path('', index), path('index.html', index), path('login/', login), path('logout/', logout), path('api/workspace/', workspace), path('app.js', lambda r: asset(r, 'app.js')), path('style.css', lambda r: asset(r, 'style.css')), path('health/', lambda r: HttpResponse('ok'))]
application = get_wsgi_application()

if __name__ == '__main__':
    initialize()
