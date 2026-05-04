# aruco-entry-client

Server-rendered frontend for the workshop asset tracker. Just Jinja2 templates +
static assets — Flask (in `../aruco-entry-api/`) serves them.

## Layout

```
templates/
  base.html              # shared layout (sidebar, flash messages)
  auth/
    login.html
  dashboard/
    index.html           # main dashboard (cards, charts, log table)
  assets/
    list.html            # registered assets table
    detail.html          # single asset + movement history
    form.html            # create / edit asset
static/
  css/
    style.css
  js/
    dashboard.js         # Chart.js + table / pagination / live count
```

## Notes

- The Flask app factory (`aruco-entry-api/app/__init__.py`) is configured with
  `template_folder` and `static_folder` pointing here, so URLs like
  `{{ url_for('static', filename='css/style.css') }}` resolve correctly.
- Charts use Chart.js loaded from a CDN (no build step).
- Auto-refreshes the dashboard every 5 seconds when no filter is active.
- Light/dark mode toggle is purely a CSS class swap on `<body>`.
