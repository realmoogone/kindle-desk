#!/bin/sh
# Kindle Desk, device side: the lock screen shows pages/N.png. The reading UI keeps running; the power button goes back to it.
# Charger in : lock, stay awake, redraw whenever a new page arrives, page-turn keys switch pages.
# On battery : draw, sleep, wake up every WAKE seconds (not at night) so the computer can send fresh pages, sleep again.
# Based on kindle-gadget (MIT, cyancity and contributors). Touches only its own folder; nothing on the root filesystem.
DIR=${DESK_DIR:-$(cd "$(dirname "$0")" && pwd)}
SYS=${DESK_SYS:-/sys/class/power_supply}
INPUT=${DESK_INPUT:-/proc/bus/input/devices}
DEV=${DESK_DEV:-/dev/input}
FB=${DESK_FB:-/dev/fb0}
POLL=${DESK_POLL:-5}
BATTERY=1               # 1 = also show the page when not charging, 0 = only on the charger
WAKE=3600               # on battery: seconds between updates, 0 = never wake up
NIGHT_FROM=23           # on battery: no updates from this hour ...
NIGHT_TO=7              # ... until this hour
WAIT=100                # after waking up: seconds to wait for new pages
ROTATE=0                # turn the page by itself every N seconds while charging, 0 = never
WIDTH=1264              # screen width, used to split taps into left / right
LOG=$DIR/desk.log
[ -f "$DIR/desk.conf" ] && . "$DIR/desk.conf"
for FBINK in ${DESK_FBINK:-} /mnt/us/libkh/bin/fbink /mnt/us/koreader/fbink; do [ -x "$FBINK" ] && break; done

mkdir -p "$DIR/pages"; cd "$DIR" || exit 1

log() {
  echo "$(date '+%F %T') $*" >> "$LOG"
  [ "$(wc -c < "$LOG")" -gt 65536 ] && tail -c 16384 "$LOG" > "$LOG.t" && mv -f "$LOG.t" "$LOG"
  return 0
}
get() { lipc-get-prop com.lab126.powerd "$1" 2>/dev/null; }
put() { lipc-set-prop -i com.lab126.powerd "$1" "$2" >/dev/null 2>&1; }
locked() { case $(get state) in screenSaver | readyToSuspend) return 0 ;; esac; return 1; }
online() {              # after a sleep nothing reconnects by itself: ask for it
  [ "$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)" = CONNECTED ] && return
  [ $((now - asked)) -ge 15 ] && { asked=$now; lipc-set-prop com.lab126.cmd ensureConnection wifi >/dev/null 2>&1; }
}
level() { cat "$SYS"/*/capacity 2>/dev/null | head -n 1; }

# "online" drops to 0 as soon as the battery is full, with the cable still in. "pluggedin" does not; models without it
# count as plugged in until the battery reports Discharging.
plugged() {
  grep -qs Discharging "$SYS"/*/status && return 1
  if cat "$SYS"/*/pluggedin 2>/dev/null | grep -q .; then cat "$SYS"/*/pluggedin | grep -q '^1'; return; fi
  cat "$SYS"/*/online 2>/dev/null | grep -q '^1' && return 0
  [ "$power" = 1 ] && grep -qs Full "$SYS"/*/status
}

screen() { dd if="$FB" bs=4096 count=512 2>/dev/null | md5sum | cut -d' ' -f1; }   # fingerprint of what is on the display
png() { p="$DIR/pages/$(cat page 2>/dev/null || echo 0).png"; [ -f "$p" ] || p="$DIR/pages/0.png"; echo "$p"; }
draw() {
  f=$(png); [ -f "$f" ] || return 1
  h=$(md5sum "$f" | cut -d' ' -f1)
  "$FBINK" -q -W GC16 -f -g "file=$f" && echo "$h" > .last && screen > .screen
}
step() {
  n=$(ls pages/[0-9]*.png 2>/dev/null | wc -l); [ "$n" -gt 0 ] || return
  echo $(( ($(cat page 2>/dev/null || echo 0) + $1 + n) % n )) > page
  date +%s > turned      # keeps the Kindle awake for a while, see readyToSuspend
  draw
}

# input event: 16 bytes = sec usec type code value
event() { dd bs=16 count=1 <&3 2>/dev/null | hexdump -v -e '1/4 "%u " 1/4 "%u " 1/2 "%u " 1/2 "%u " 1/4 "%d"'; }
buttons() {             # page-turn keys: 109 next, 104 previous
  exec 3<"$1" || return
  while :; do
    set -- $(event); [ $# -eq 5 ] || { sleep 2; continue; }
    [ "$3" = 1 ] && [ "$5" = 1 ] || continue
    case $4 in 109) step 1 ;; 104) step -1 ;; esac
  done
}
touch_loop() {          # tap: left third = previous, the rest = next
  while :; do
    exec 3<"$1" || return
    x=$WIDTH; down=0
    while :; do
      set -- "$1" $(event); [ $# -eq 6 ] || { sleep 2; break; }
      if [ "$4" = 3 ]; then
        [ "$5" = 53 ] && x=$6
        [ "$5" = 57 ] && [ "$6" != -1 ] && down=1
      elif [ "$4" = 1 ] && [ "$5" = 330 ] && [ "$6" = 1 ]; then down=1
      elif [ "$4" = 0 ] && [ "$down" = 1 ]; then
        if [ "$x" -lt $((WIDTH / 3)) ]; then step -1; else step 1; fi
        break
      fi
    done
    exec 3<&-; sleep 1   # reopening drops the rest of this gesture
  done
}
# Readers run as `desk.sh input keys|touch <device>` in their own process group: a blocked read ignores TERM sent to the
# shell alone, and an orphan would keep eating events and holding the lock.
case ${1:-} in input) [ "$2" = keys ] && buttons "$3" || touch_loop "$3"; exit ;; esac

exec 9>"$DIR/.lock"
flock -n -x 9 || exit 0
echo $$ > "$DIR/desk.pid"
SELF=$0; case $SELF in /*) ;; *) SELF=$DIR/desk.sh ;; esac

find_dev() {            # $1 = pattern on the Name line; prints /dev/input/eventN
  awk -v pat="$1" 'tolower($0) ~ /^n: name/ {hit = tolower($0) ~ pat} hit && /^H: Handlers/ {for (i = 1; i <= NF; i++) if ($i ~ /event[0-9]+/) {sub(/.*=/, "", $i); print $i; exit}}' "$INPUT" 2>/dev/null
}
KPID=; TPID=
input_on() {
  [ -n "$KPID$TPID" ] && return
  k=$(find_dev 'gpio-keys|gpiokey'); t=$(find_dev 'touch|cyttsp|zforce|goodix|_ts|pt_mt|fts')
  [ -n "$k" ] && { setsid sh "$SELF" input keys "$DEV/$k" 9>&- & KPID=$!; }
  [ -n "$t" ] && [ "${TOUCH:-1}" = 1 ] && { setsid sh "$SELF" input touch "$DEV/$t" 9>&- & TPID=$!; }
}
input_off() { for p in $KPID $TPID; do kill -9 -"$p" 2>/dev/null; done; KPID=; TPID=; }

# Never paint over the reading UI: check the lock right before drawing, and if it was opened meanwhile let the UI redraw itself.
show() {
  locked || return 0
  draw && [ -n "$1" ] && log "$1"
  locked || { rm -f .screen; xrefresh -display :0 >/dev/null 2>&1; }
  return 0
}

# Older versions stopped the reading UI, dimmed the light and froze the metrics client: put everything back.
recover() {
  put preventScreenSaver 0
  for p in $(pidof minerva_service); do kill -CONT "$p" 2>/dev/null; done
  initctl status framework 2>/dev/null | grep -q stop/ && { initctl start framework; initctl start lab126_gui; } >/dev/null 2>&1
  for f in light.saved fl.saved; do [ -f $f ] && put flIntensity "$(cat $f)" && rm -f $f; done
}
stop() { input_off; exit 0; }
trap stop TERM INT

next_wake() {           # seconds until the next update, skipping the night
  h=$(date +%H); h=${h#0}; m=$(date +%M); m=${m#0}
  t=$WAKE; at=$(( (h * 60 + m + t / 60) / 60 % 24 ))
  if [ "$NIGHT_FROM" -gt "$NIGHT_TO" ]; then [ $at -ge "$NIGHT_FROM" ] || [ $at -lt "$NIGHT_TO" ]; else [ $at -ge "$NIGHT_FROM" ] && [ $at -lt "$NIGHT_TO" ]; fi &&
    t=$(( ((NIGHT_TO * 60 - h * 60 - m + 1440) % 1440) * 60 + 60 ))
  echo $t
}

log "start pid=$$ fbink=$FBINK"
recover
power=0; shown=0; turn=0; defer=0; waiting=0; due=0; retry=0; armed=0; quick=0; asked=0; last=$(date +%s); echo none > .last
while :; do
  now=$(date +%s); state=$(get state)
  if [ $((now - last)) -gt 60 ] && [ "$state" != active ]; then       # the loop stood still: the Kindle was asleep
    defer=0; armed=0
    if [ $power = 0 ] && [ $due -gt 0 ] && [ $now -ge $((due - 60)) ]; then
      # After a timer wake powerd holds back its "resuming" event, and Wi-Fi stays off until that event: ask for it.
      waiting=$now; due=0; retry=1; echo none > .last; put sendPendingResume 1; log "woke up (battery $(level)%)"
    fi
  fi
  last=$now
  was=$power; plugged && power=1 || power=0
  [ $was = $power ] || { log "charger $power (battery $(level)%)"; defer=0; armed=0; waiting=0; }
  if [ -f off ] || [ ! -f "$(png)" ] || { [ $power = 0 ] && [ "$BATTERY" = 0 ]; }; then
    [ $shown = 1 ] && { shown=0; input_off; }
  elif [ "$state" = active ]; then
    [ $shown = 1 ] && { shown=0; input_off; log "unlocked"; }
    if [ $was = 0 ] && [ $power = 1 ]; then      # just plugged in: lock. A computer would unmount the storage first
      sleep 12; [ -f "$(png)" ] && plugged && [ "$(get state)" = active ] && put powerButton 1
    fi
  elif [ -n "$state" ]; then
    [ $shown = 1 ] || { shown=1; turn=0; echo none > .last; input_on; }
    [ "$ROTATE" -gt 0 ] && [ $power = 1 ] && [ $turn -ge "$ROTATE" ] && { turn=0; step 1; }
    turn=$((turn + POLL))
    if [ "$(md5sum "$(png)" | cut -d' ' -f1)" != "$(cat .last)" ]; then
      show "draw page $(cat page 2>/dev/null || echo 0) (battery $(level)%)"
    elif [ "$(screen)" != "$(cat .screen 2>/dev/null)" ]; then show; fi              # something painted over the page
    [ $power = 1 ] || [ $waiting -gt 0 ] && online
    if [ $waiting -gt 0 ]; then
      if [ "$(cat pushed 2>/dev/null || echo 0)" -ge $waiting ]; then log "new pages after $((now - waiting))s"; waiting=0
      elif [ $((now - waiting)) -ge "$WAIT" ]; then waiting=0; log "no new pages"; fi
    fi
    if [ "$state" = readyToSuspend ]; then       # powerd accepts these two only in this state
      if [ $power = 1 ]; then [ $now -ge $defer ] && { put deferSuspend 120; defer=$((now + 60)); }
      elif [ $waiting -gt 0 ]; then
        if [ $retry = 1 ] && [ "$(lipc-get-prop com.lab126.wifid cmState 2>/dev/null)" != CONNECTED ]; then
          retry=0; log "Wi-Fi still off, second try"; put abortSuspend 1      # back to the lock screen, which also sends the event
        else put deferSuspend 10; fi
      elif [ $((now - $(cat turned 2>/dev/null || echo 0))) -lt 90 ]; then put deferSuspend 30    # somebody is turning pages: asleep, the keys do nothing
      elif [ "$WAKE" -gt 0 ]; then             # powerd forgets the alarm at every readyToSuspend event (each 5 s): set it every time
        # Never more than an hour at once: after that the Kindle hibernates. Alarms of less than a minute are ignored.
        [ $due -gt $now ] || due=$((now + $(next_wake)))
        t=$((due - now)); [ $t -le 3600 ] || t=3600; [ $t -ge 120 ] || t=120
        put rtcWakeup $t
        [ $armed = 1 ] || { armed=1; log "sleep, next update in $((due - now))s"; }
      fi
    else defer=0; armed=0; fi
  fi
  # returns at once on lock / unlock / plug, otherwise after the timeout
  [ "$state" = active ] && t=$((POLL * 3)) || t=$POLL
  [ $quick -gt 0 ] && { quick=$((quick - 1)); t=1; }
  a=$(date +%s); ev=$(lipc-wait-event -s $t com.lab126.powerd goingToScreenSaver,outOfScreenSaver,charging,notCharging,readyToSuspend 2>/dev/null)
  case $ev in
    outOf*) sleep 2 ;;                           # the event comes a moment before the state changes
    goingTo*) quick=6; sleep 1 ;;                # the stock cover appears 2-3 s after locking: look often until it did
  esac
  [ $(($(date +%s) - a)) -ge 1 ] || sleep 1
done
