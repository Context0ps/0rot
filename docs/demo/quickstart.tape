# Reproducible 0(rot) quickstart demo (no model calls).
# From a checkout:
#   vhs docs/demo/quickstart.tape
# Requires: vhs, ttyd, chrome/chromium, and ffmpeg.

Output docs/demo/quickstart.gif

Set Shell bash
Set FontSize 16
Set Width 1200
Set Height 720
Set TypingSpeed 40ms
Set PlaybackSpeed 1.0
Set Theme "Catppuccin Mocha"
Set Padding 16

Hide
Type `REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"`
Enter
Type `cd "$REPO_ROOT"`
Enter
Type `python3 -m venv /tmp/zerorot-demo-venv`
Enter
Sleep 1s
Type `/tmp/zerorot-demo-venv/bin/python -m pip -q install -U pip setuptools wheel`
Enter
Sleep 2s
Type `/tmp/zerorot-demo-venv/bin/python -m pip -q install -e .`
Enter
Sleep 3s
Type `export PATH="/tmp/zerorot-demo-venv/bin:$PATH"`
Enter
Type `export ZEROROT_DEMO_DIR="$(mktemp -d)"`
Enter
Type `clear`
Enter
Show

Type `# 0(rot) quickstart — bounded prompts, local SQLite ledger, no model calls`
Enter
Sleep 700ms

Type `python docs/demo/quickstart_demo.py`
Enter
Sleep 4000ms

Type `# old transcript dropped; prefs.theme pulled from ledger; receipts stay flat`
Enter
Sleep 2500ms
