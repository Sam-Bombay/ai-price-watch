#!/bin/bash
# Read this on YOUR OWN FortiManager / FortiGate. It changes nothing.
# Prints the build string and whether the admin GUI answers from the internet.
# It does not confirm or deny CVE-2026-147577 — compare the build yourself.
set -uo pipefail
HOST="${1:-}"
[ -z "$HOST" ] && { echo "usage: ./check.sh fortimanager.example.com"; exit 1; }
PORT="${2:-443}"

echo "target: $HOST:$PORT"
echo
echo "1. does the admin GUI answer, and what does it say it is?"
curl -sS -m 10 -o /dev/null -D - "https://$HOST:$PORT/" 2>&1 \
  | grep -iE '^HTTP/|^server:|^set-cookie:|^location:' || echo "  no answer (filtered, patched path, or not exposed)"

echo
echo "2. build string the GUI publishes (pre-auth pages that usually carry it):"
for p in /p/login/ /login /; do
  body=$(curl -sSk -m 10 "https://$HOST:$PORT$p" 2>/dev/null | head -c 200000)
  v=$(printf '%s' "$body" | grep -oiE 'v[0-9]+\.[0-9]+\.[0-9]+[^"'"'"' <]*|build[0-9]{3,}' | sort -u | head -5)
  [ -n "$v" ] && { echo "  $p"; printf '%s\n' "$v" | sed 's/^/    /'; }
done

echo
echo "3. is it reachable from the public internet at all? run from OUTSIDE your network:"
echo "   curl -sS -m 8 -o /dev/null -w '%{http_code}\\n' https://$HOST:$PORT/p/login/"
echo "   200/302 from outside = the management interface is internet-facing."
echo
echo "compare the build above against the affected products list in FG-IR-26-290."
echo "if you cannot patch today, the only control you own is reachability: take the"
echo "admin GUI off the public internet and reach it through your VPN."
