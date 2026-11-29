#!/bin/zsh
# Capture node state during a trial boot (or on official firmware as a baseline).
#
#   scripts/trial-capture.sh <user@node> <outdir> [minutes=240]
#
# Every 5 min: append the node's syslog delta and a one-line health summary.
# At uptimes ~2/5/10/30/60/120/240 min: full snapshot (nvram, processes,
# interfaces, Wi-Fi links, client counts, Wi-Fi configs).
# Output contains passwords (nvram, Wi-Fi configs): put <outdir> under backup/
# (gitignored); files are written mode 600.
set -u
TARGET=$1; OUT=$2; MINUTES=${3:-240}
PORT=${PORT:-2022}; KEY=${KEY:-$HOME/.ssh/bluecave_rsa}
mkdir -p "$OUT"; chmod 700 "$OUT"; umask 077
BASE=(-p $PORT -i $KEY -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null
      -o ConnectTimeout=10 -o BatchMode=yes -o LogLevel=ERROR)
LEGACY=(-o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa)
# Our firmware (new dropbear) or official (needs the legacy ssh-rsa options)
node() { ssh "${BASE[@]}" "$TARGET" "$@" 2>/dev/null || ssh "${BASE[@]}" "${LEGACY[@]}" "$TARGET" "$@" 2>/dev/null; }

SUMMARY='up=$(cut -d. -f1 /proc/uptime); echo "up=${up}s fw=$(nvram get extendno) bank=$(sed -n "s/.*rootfsname=\([^ ]*\).*/\1/p" /proc/cmdline) wlc=$(nvram get wlc0_state)/$(nvram get wlc1_state) bh24=$(iw dev wlan1 link 2>/dev/null | awk "/signal/{print \$2}") bh5=$(iw dev wlan3 link 2>/dev/null | awk "/signal/{print \$2}") eth1=$(cat /sys/class/net/eth1/carrier 2>/dev/null) eth0_1=$(cat /sys/class/net/eth0_1/carrier 2>/dev/null) clients=$(iw dev wlan0 station dump 2>/dev/null | grep -c Station)/$(iw dev wlan2 station dump 2>/dev/null | grep -c Station) free=$(free | awk "/Mem/{print \$4}")k load=$(cut -d" " -f1 /proc/loadavg) segv=$(dmesg | grep -ciE "segfault|oops")"'
SNAP='uptime; echo; nvram show 2>/dev/null | sort; echo "=== ps"; ps w; echo "=== net"; brctl show; for n in /sys/class/net/*; do echo "$(basename $n) carrier=$(cat $n/carrier 2>/dev/null) oper=$(cat $n/operstate 2>/dev/null)"; done; for i in wlan0 wlan1 wlan2 wlan3; do echo "=== $i"; iw dev $i info; iw dev $i link; iw dev $i station dump | grep -E "^Station|signal:"; done'

done_marks=""
lines=0
end=$(( $(date +%s) + MINUTES * 60 ))
while [ $(date +%s) -lt $end ]; do
  s=$(node "$SUMMARY")
  if [ -z "$s" ]; then echo "$(date '+%F %T') no answer" >> "$OUT/summary.log"; sleep 60; continue; fi
  echo "$(date '+%F %T') $s" >> "$OUT/summary.log"
  # syslog delta (the node keeps only ~2 rotated files on /jffs)
  n=$(node 'wc -l < /jffs/syslog.log')
  if [ -n "$n" ]; then
    if [ "$n" -lt "$lines" ]; then lines=0; echo "--- syslog rotated/restarted $(date '+%F %T')" >> "$OUT/syslog.log"; fi
    node "tail -n +$((lines + 1)) /jffs/syslog.log" >> "$OUT/syslog.log"; lines=$n
  fi
  up=$(echo "$s" | sed -n 's/^up=\([0-9]*\)s.*/\1/p'); up=${up:-0}
  for m in 2 5 10 30 60 120 240; do
    if [ $up -ge $((m * 60)) ] && [[ " $done_marks " != *" $m "* ]]; then
      node "$SNAP" > "$OUT/snap-${m}min.txt"; done_marks="$done_marks $m"
      node 'cd /opt/lantiq/wave/confs && tar cf - .' > "$OUT/wave-confs-${m}min.tar"
    fi
  done
  sleep 300
done
echo "$(date '+%F %T') capture end" >> "$OUT/summary.log"
