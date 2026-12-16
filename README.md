# Courtboard: First Draft

A simplified working prototype for a fixed-partner pickleball doubles league manager.

## Open the app

Unzip the folder, then open `index.html` in a browser. Keep `app.js` and `style.css` in the same folder. No installation or login is required.

Click **Add sample league** to try a four-team league, or create a league and add your own teams.

If your browser restricts storage for local files, run `python3 -m http.server 8001` from this folder and open http://localhost:8001. Data stays in the browser and address where it was entered.

## Implemented

- Create leagues with a name, location, skill level, division, and start date.
- Add fixed doubles teams with two player names.
- Generate one round robin, with one match for each pair of teams.
- Save and correct scores, with automatic standings.
- Keep prototype data in browser local storage.

## Current simplifications

Matches are listed sequentially on a single court. The league start date is informational; the draft does not assign individual match dates or start times. Rosters lock after scheduling. Scores accept unequal whole numbers from 0 to 99 without enforcing a specific pickleball scoring format. Standings use wins and then total points, with alphabetical ordering for equal records.

## Ideas for the next version

- Weekly sessions, game times, and multiple courts.
- Organizer accounts and shared player/spectator access.
- Editing teams and league details.
- Configurable standings and playoff brackets.
- A shared database and online deployment.

This is a separate reduced-scope prototype of Courtboard. It uses plain HTML, CSS, and JavaScript; the full application uses Django. This folder does not connect to the full app or its database.
