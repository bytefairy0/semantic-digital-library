#!/usr/bin/env bash
# Downloads the Goodreads-books CSV from Kaggle into data/raw/.
# Needs Kaggle credentials (~/.kaggle/kaggle.json or ~/.kaggle/credentials.json).
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/kaggle datasets download -d jealousleopard/goodreadsbooks -p data/raw --unzip
ls -lh data/raw
