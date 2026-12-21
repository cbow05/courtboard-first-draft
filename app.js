/* Courtboard prototype with an authenticated shared workspace when hosted. */
'use strict';

function makeSchedule(teams) {
  const matches = [];
  for (let a = 0; a < teams.length; a++) {
    for (let b = a + 1; b < teams.length; b++) {
      matches.push({a: teams[a].id, b: teams[b].id, scoreA: null, scoreB: null});
    }
  }
  return matches;
}

function standings(league) {
  const rows = league.teams.map(team => ({...team, played: 0, wins: 0, losses: 0, points: 0}));
  const byId = new Map(rows.map(row => [row.id, row]));
  for (const match of league.matches) {
    if (match.scoreA === null || match.scoreB === null) continue;
    const a = byId.get(match.a), b = byId.get(match.b);
    a.played++; b.played++;
    a.points += match.scoreA; b.points += match.scoreB;
    if (match.scoreA > match.scoreB) { a.wins++; b.losses++; }
    else { b.wins++; a.losses++; }
  }
  return rows.sort((a, b) => b.wins - a.wins || b.points - a.points || a.name.localeCompare(b.name));
}

function validScore(a, b) {
  return Number.isInteger(a) && Number.isInteger(b) && a >= 0 && b >= 0 && a <= 99 && b <= 99 && a !== b;
}

if (typeof module !== 'undefined') module.exports = {makeSchedule, standings, validScore};

if (typeof document !== 'undefined') (async function () {
  const hosted = document.body.dataset.hosted === 'true';
  let revision = 0;
  let saving = false;
  const storageKey = 'courtboard-first-draft-v1';
  let state = {leagues: [], selected: null};
  let storageWarning = '';
  try {
    const response = hosted ? await fetch('/api/workspace/') : null;
    if (response && !response.ok) throw new Error('Workspace could not be loaded.');
    const payload = response ? await response.json() : null;
    const saved = hosted ? payload.state : JSON.parse(localStorage.getItem(storageKey));
    if (hosted) revision = payload.revision;
    if (saved && Array.isArray(saved.leagues) && saved.leagues.every(l => Array.isArray(l.teams) && Array.isArray(l.matches))) state = saved;
  } catch (_) {
    if (hosted) { document.querySelector('main').innerHTML = '<section class="panel"><h1>Workspace unavailable</h1><p>Reload this page to try again. Your saved leagues have not been changed.</p></section>'; return; }
    storageWarning = 'Saved data could not be loaded. You can still use the prototype in this tab.';
  }
  const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const id = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 9);
  const selectedLeague = () => state.leagues.find(l => l.id === state.selected);
  const notice = message => { document.getElementById('notice').textContent = message; };
  async function save() {
    if (hosted) {
      saving = true;
      document.querySelector('main').inert = true;
      try {
        const csrf = document.querySelector('[name=csrfmiddlewaretoken]').value;
        const response = await fetch('/api/workspace/', {method: 'PUT', headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf}, body: JSON.stringify({revision, state})});
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || 'Save failed.');
        revision = payload.revision;
      } catch (error) {
        document.querySelector('main').innerHTML = '<section class="panel"><h1>Changes could not be confirmed</h1><p>' + escapeHtml(error.message) + '</p><p>Reload this page before continuing. The server will show the last saved version.</p></section>';
      } finally {
        saving = false;
        document.querySelector('main').inert = false;
      }
      return;
    }
    try { localStorage.setItem(storageKey, JSON.stringify(state)); }
    catch (_) { notice('Browser storage is unavailable or full. Changes will last only while this tab stays open.'); }
  }
  function render() {
    document.getElementById('league-list').innerHTML = state.leagues.length ? state.leagues.map(l => `<button class="league-choice ${l.id === state.selected ? 'selected' : ''}" data-league="${escapeHtml(l.id)}" aria-pressed="${l.id === state.selected}">${escapeHtml(l.name)}<small>${escapeHtml(l.level)} · ${l.teams.length} teams</small></button>`).join('') : '<p class="muted">No leagues yet.</p>';
    const league = selectedLeague();
    if (!league) return;
    const e = escapeHtml;
    const lookup = new Map(league.teams.map(t => [t.id, t]));
    document.getElementById('workspace').innerHTML = `
      <section class="panel"><div class="panel-title"><h2>${e(league.name)}</h2><span class="badge">${league.teams.length} teams</span></div>
      <p class="meta">${e(league.location || 'Location TBD')} · ${e(league.level)} · ${e(league.division)}<br>Starts ${e(league.date)}</p>
      <h3>Teams</h3>
      ${league.teams.length ? `<div class="table-wrap"><table><thead><tr><th>Team</th><th>Players</th></tr></thead><tbody>${league.teams.map(t => `<tr><td>${e(t.name)}</td><td>${e(t.one)} / ${e(t.two)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">Add at least two teams to make a schedule.</p>'}
      ${league.matches.length ? '<p class="section-help">The roster is locked once the schedule is created.</p>' : `<h3>Add a doubles team</h3><form id="team-form" class="team-form"><label class="wide">Team name<input name="name" required maxlength="80"></label><label>Player one<input name="one" required maxlength="80"></label><label>Player two<input name="two" required maxlength="80"></label><button>Add team</button></form>`}
      </section>
      <section class="panel"><h2>Schedule & results</h2>
      ${league.matches.length ? `<p class="muted">One court, played in the order below. Enter final scores after each game.</p><div class="table-wrap"><table><thead><tr><th>Game</th><th>Match</th><th>Final score</th></tr></thead><tbody>${league.matches.map((m, i) => `<tr><td>${i + 1}</td><td class="match-name">${e(lookup.get(m.a).name)}<br><span class="muted">vs ${e(lookup.get(m.b).name)}</span></td><td><form class="score-form" data-match="${i}"><input name="a" type="number" min="0" max="99" step="1" required aria-label="${e(lookup.get(m.a).name)} score" value="${m.scoreA ?? ''}"><span>:</span><input name="b" type="number" min="0" max="99" step="1" required aria-label="${e(lookup.get(m.b).name)} score" value="${m.scoreB ?? ''}"><button>Save</button></form></td></tr>`).join('')}</tbody></table></div><p class="section-help">${league.matches.filter(m => m.scoreA !== null).length} of ${league.matches.length} results saved. Scores may be corrected by saving again.</p>` : `<p class="empty">No games scheduled yet.</p><button id="generate">Generate round robin</button><p class="section-help">Each pair of teams plays once. Dates and start times are not assigned in this draft.</p>`}
      </section>
      <section class="panel"><h2>Standings</h2><p class="muted">Sorted by wins, then total points. Equal records are listed alphabetically.</p>${league.teams.length ? `<div class="table-wrap"><table><thead><tr><th>Team</th><th>Played</th><th>W</th><th>L</th><th>Points</th></tr></thead><tbody>${standings(league).map(t => `<tr><td>${e(t.name)}</td><td>${t.played}</td><td>${t.wins}</td><td>${t.losses}</td><td>${t.points}</td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">Standings will appear when teams are added.</p>'}</section>`;
  }
  document.getElementById('league-form').elements.date.value = new Date().toLocaleDateString('en-CA');
  document.getElementById('league-form').addEventListener('submit', event => {
    event.preventDefault();
    if (saving) return;
    const form = event.target, data = new FormData(form), name = data.get('name').trim();
    if (!name) return notice('Enter a league name.');
    const league = {id: id(), name, location: data.get('location').trim(), level: data.get('level'), division: data.get('division'), date: data.get('date'), teams: [], matches: []};
    state.leagues.push(league); state.selected = league.id;
    notice('League created. Add your teams below.'); save(); render();
    form.elements.name.value = ''; form.elements.location.value = '';
  });
  document.getElementById('league-list').addEventListener('click', event => {
    if (saving) return;
    const button = event.target.closest('[data-league]');
    if (!button) return;
    state.selected = button.dataset.league; notice(''); save(); render();
  });
  document.getElementById('workspace').addEventListener('submit', event => {
    event.preventDefault();
    if (saving) return;
    const league = selectedLeague(), form = event.target, data = new FormData(form);
    if (form.id === 'team-form') {
      const name = data.get('name').trim(), one = data.get('one').trim(), two = data.get('two').trim();
      if (!name || !one || !two) return notice('Enter a team name and both player names.');
      if (league.teams.some(t => t.name.toLowerCase() === name.toLowerCase())) return notice('That team name is already in this league.');
      league.teams.push({id: id(), name, one, two}); notice('Team added.');
    } else if (form.matches('.score-form')) {
      const a = Number(data.get('a')), b = Number(data.get('b'));
      if (!validScore(a, b)) return notice('Enter different whole-number scores from 0 to 99. Games cannot end in a tie.');
      const match = league.matches[Number(form.dataset.match)];
      match.scoreA = a; match.scoreB = b; notice('Score saved. Standings updated.');
    } else return;
    save(); render();
  });
  document.getElementById('workspace').addEventListener('click', event => {
    if (saving) return;
    if (!event.target.closest('#generate')) return;
    const league = selectedLeague();
    if (league.teams.length < 2) return notice('Add at least two teams first.');
    league.matches = makeSchedule(league.teams);
    notice('Schedule created. All matches use court 1.'); save(); render();
  });
  document.getElementById('load-demo').addEventListener('click', () => {
    if (saving) return;
    const existing = state.leagues.find(l => l.sample);
    if (existing) { state.selected = existing.id; notice('Opened your existing sample league.'); save(); render(); return; }
    const league = {id: id(), sample: true, name: 'Tuesday Night Doubles', location: 'Community courts', level: 'Intermediate', division: 'Mixed doubles', date: '2027-01-12', teams: [
      {id: id(), name: 'Kitchen Crew', one: 'Alex', two: 'Jordan'},
      {id: id(), name: 'Dink Squad', one: 'Taylor', two: 'Morgan'},
      {id: id(), name: 'Court Jesters', one: 'Casey', two: 'Sam'},
      {id: id(), name: 'Net Results', one: 'Jamie', two: 'Riley'}
    ], matches: []};
    league.matches = makeSchedule(league.teams);
    league.matches[0].scoreA = 11; league.matches[0].scoreB = 7;
    state.leagues.push(league); state.selected = league.id;
    notice('Sample league added with four teams and one recorded result.'); save(); render();
  });
  render();
  if (storageWarning) notice(storageWarning);
})();
