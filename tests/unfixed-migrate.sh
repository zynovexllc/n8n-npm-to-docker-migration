#!/bin/sh
# The official export and import, and nothing else. Both report success. Kept so that the tests can prove
# that they catch what is wrong afterwards. Do not use it for a real move; use migrate/migrate.sh.
set -eu
mkdir "$WORK/export"
cp -r "$SOURCE_DIR" "$WORK/.n8n"
chmod -R u+rwX "$WORK/.n8n"
export N8N_USER_FOLDER="$WORK"
DB_TYPE=sqlite n8n export:entities --outputDir="$WORK/export" --includeExecutionHistoryDataTables=true
n8n import:entities --inputDir="$WORK/export" --truncateTables=true
echo "migration finished"
