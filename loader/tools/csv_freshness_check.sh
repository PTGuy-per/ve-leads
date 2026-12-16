#!/bin/bash
# Once-a-day check (7 days) of when the weekly source CSV is regenerated.
# Downloads one small region file, keeps it (data/csv-check/files/) and records its "Data as of" stamp.
# Started by launchd (~/Library/LaunchAgents/com.veleads.csvcheck.plist). After 7 runs it removes only
# its schedule; the log and downloaded files stay.
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/data/csv-check"; LOG="$OUT/log.tsv"; mkdir -p "$OUT"
URL="https://oeaaa.faa.gov/oeaaa/oe3a-external-api/downloadArchives.do?fname=Part77ANE$(date +%Y)List.gzip"
mkdir -p "$OUT/files"; TMP="$OUT/files/ANE-$(date +%Y-%m-%d_%H%M).csv"
[ -f "$LOG" ] || printf "checked_at\thttp\tbytes\tdata_as_of\tlast_entered\n" > "$LOG"
read -r CODE BYTES < <(curl -s -m 180 -A "VE-Leads/1.0" -o "$TMP" -w "%{http_code} %{size_download}" "$URL")
ASOF="$(grep -a -o 'Data as of .*' "$TMP" | tail -1 | sed 's/Data as of //')"
LAST="$(cut -d, -f5 "$TMP" | grep -E '^20[0-9]{2}-[0-9]{2}-[0-9]{2}$' | sort | tail -1)"
printf "%s\t%s\t%s\t%s\t%s\n" "$(date '+%Y-%m-%d %H:%M')" "$CODE" "$BYTES" "$ASOF" "$LAST" >> "$LOG"
RUNS=$(( $(wc -l < "$LOG") - 1 ))
if [ "$RUNS" -ge 7 ]; then
  launchctl bootout "gui/$(id -u)/com.veleads.csvcheck" 2>/dev/null
  rm -f "$HOME/Library/LaunchAgents/com.veleads.csvcheck.plist"
fi
