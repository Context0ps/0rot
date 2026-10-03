#!/usr/bin/env bash
set -euo pipefail

echo "Initializing local Python-only 0(rot) infrastructure structure..."

mkdir -p core tests examples .github/workflows

if [ ! -d .git ]; then
    git init
fi

# Keep this block identical to .gitignore in the repo root.
cat << 'EOF' > .gitignore
# Local runtime / harness state
.zerorot/
sessions/
*.db
*.db-wal
*.db-shm
*.db-journal
active_scratchpad.json
active_scratchpad.lock
compiled_ontology.json
ontology.compile.lock
harness_audit.jsonl
knowledge_vault/
test_ci_knowledge_vault/

# Secrets and local env
.env
.env.*
!.env.example
*.pem
*.key
*.p12
secrets.json
credentials.json
.direnv/

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
.venv/
venv/
env/
*.egg
*.egg-info/
.eggs/
dist/
build/
pip-wheel-metadata/
*.whl

# Test / type / lint caches
.pytest_cache/
.mypy_cache/
.ruff_cache/
.hypothesis/
.tox/
.nox/
.coverage
.coverage.*
htmlcov/
coverage.xml
.cache/

# Editors and OS
.idea/
.vscode/
*.swp
*.swo
*~
.DS_Store
Thumbs.db
desktop.ini

# Scratch notes that are not the product
/Untitled
/round robins loops in tech.md
EOF

if [ -f setup_hooks.py ]; then
    echo "Injecting local Git pre-commit sandbox barriers..."
    python3 setup_hooks.py
fi

echo "Gitignore written. Review git status before you add or push."
