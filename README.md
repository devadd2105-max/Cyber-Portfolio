# Cyber-Portfolio

Balamurugan **Devadarshan**'s security portfolio, built around Defence-Hub: projects, CTF write-ups, achievements and reflections, laid out as a bento grid of terminal windows in the navy, royal blue and yellow theme of my project pages.

Live site: https://devadd2105-max.github.io/Cyber-Portfolio/

## Using the site

Scroll or click as on any site. The small `>>>` window in the top right is a working Python prompt that can also move around the site:

| Command | What it shows |
| --- | --- |
| `help()` | every command |
| `whoami()` | who I am |
| `projects()` / `project("wire-watch")` | all projects, or one in detail |
| `writeups()` / `read("slug")` | CTF write-ups |
| `achievements()` / `certs()` | competitions, programmes, certifications |
| `go("certs")` | jump to a section |
| `reflections()` | what I learned |
| `search("ssh")` | search everything |

It also runs real Python arithmetic (`2**64`, `len("Devadarshan")`, `x = 7`). There is no `eval`: the expressions go through a small interpreter in `assets/pyexpr.js`.

Links like `#projects`, `#project-wire-watch`, `#read-<slug>` and `#reflection-<slug>` open a section or a detail window directly.

## Adding a CTF write-up

1. Copy `writeups/_template.md` to `writeups/<event>-<challenge>.md`.
2. Fill in the front matter and the sections, in your own words.
3. Change `draft: true` to `draft: false` when it is ready.
4. Run `python3 tools/build.py`, then commit both the write-up and `assets/data.js`.

Reflections work the same way, from `reflections/_template.md`.

Files that start with `_` are templates and are never published. Drafts are left out unless you build with `--drafts`.

## Editing everything else

- `content/profile.json`: about, achievements, certifications, skills, links
- `content/projects.json`: projects

Run `python3 tools/build.py` after any change. It writes `assets/data.js` and the page itself inside `index.html`, so everything reads without JavaScript.

The look comes from `assets/console.css`, a security-console theme.

## Tests

```
node --test tests/*.test.js
python3 -m unittest discover -s tests
```

Plain HTML, CSS and JavaScript. No framework, no tracking. The only outside file is the Manrope font from Google Fonts.

## New incidents

`tools/watch.py` is scheduled every five minutes (`.github/workflows/incidents.yml`), but GitHub starts scheduled runs late, so far about four hours apart. It reads the feeds of Singapore news outlets, Google News and ransomware.live, scores new rows with the rules on the spreadsheet's "Scoring and notes" sheet, and publishes them straight to the site. Automatic rows are marked "Added automatically, not checked". To remove a wrong one, delete its row and add the name to `content/watch-ignore.txt`.
