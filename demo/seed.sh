#!/bin/sh
# Fills the running old n8n with 5 workflows and 3 credentials. All values are made up.
set -eu
n8n import:credentials --input=/repo/demo/credentials.json
n8n import:workflow --separate --input=/repo/demo/workflows
for f in /repo/demo/workflows/*.json; do
  n8n publish:workflow --id="$(basename "$f" .json)"
done
