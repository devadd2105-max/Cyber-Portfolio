# Cyber-Portfolio

Balamurugan **Devadarshan**'s security portfolio: projects, CTF write-ups, achievements and reflections, shown as a working Python terminal.

Live site: https://devadd2105-max.github.io/Cyber-Portfolio/

## Using the site

Type a Python call at the `>>>` prompt, or click anything underlined.

| Command | What it shows |
| --- | --- |
| `help()` | every command |
| `about()` | who I am |
| `projects()` / `project("wire-watch")` | all projects, or one in detail |
| `writeups()` / `read("slug")` | CTF write-ups |
| `achievements()` / `certs()` | competitions, programmes, certifications |
| `reflections()` | what I learned |
| `search("ssh")` | search everything |

It also runs real Python arithmetic (`2**64`, `len("Devadarshan")`, `x = 7`). There is no `eval`: the expressions go through a small interpreter in `assets/pyexpr.js`.

Links like `#projects`, `#project-wire-watch` and `#read-<slug>` open a section directly.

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

Run `python3 tools/build.py` after any change. It writes `assets/data.js` and the plain-text version inside `index.html` for visitors without JavaScript.

## Tests

```
node --test tests/*.test.js
python3 -m unittest discover -s tests
```

Plain HTML, CSS and JavaScript. No framework, no web fonts, no tracking.
