#!/bin/sh
# Opens the key-only SSH door and starts Kindle Desk. Safe to run again at any time; must return quickly.
B=/mnt/us/kindle-desk
{
  date
  iptables -C INPUT -p tcp --dport 2222 -j ACCEPT 2>/dev/null || iptables -I INPUT 1 -p tcp --dport 2222 -j ACCEPT
  chmod 2700 /tmp/root 2>/dev/null          # dropbear refuses keys while root's home is group-writable
  AK=/mnt/us/koreader/settings/SSH/authorized_keys
  mkdir -p "${AK%/*}"; touch "$AK"
  [ -f $B/key.pub ] && { grep -qxF "$(cat $B/key.pub)" "$AK" || cat $B/key.pub >> "$AK"; }
  chmod 600 "$AK"
  for DB in /mnt/us/koreader/dropbear /mnt/us/kmc/kpm/packages/koreader/koreader/dropbear; do [ -f "$DB" ] && break; done
  if [ -f "$DB" ]; then
    netstat -ltn | grep -q ':2222 ' || ( cd /mnt/us/koreader && "$DB" -R -s -p 2222 )   # -s: keys only, no passwords
  else echo "KOReader missing"; fi
  [ -f $B/desk.sh ] && setsid sh $B/desk.sh >/dev/null 2>&1 &
} > $B/boot.log 2>&1
exit 0
