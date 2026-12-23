# Image sources

- `card.html`: the README hero and GitHub social preview, 1280x640. Output: `assets/social-preview.png`.
- `icon.html`: the plugin icon, 1024x1024. Output: `plugins/draftglider/.claude-plugin/icon.png`.
- `mascot.svg`: the DraftGlider mascot, used by both.

Render with any Chromium browser in headless mode, from this folder. On Windows with Edge:

```powershell
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
& $edge --headless --disable-gpu --hide-scrollbars --virtual-time-budget=5000 --window-size=1280,640 --screenshot="$PWD\..\social-preview.png" "file:///$PWD/card.html"
& $edge --headless --disable-gpu --hide-scrollbars --virtual-time-budget=5000 --window-size=1024,1024 --screenshot="$PWD\..\..\plugins\draftglider\.claude-plugin\icon.png" "file:///$PWD/icon.html"
```

With Chrome or Chromium elsewhere, use the same flags.
