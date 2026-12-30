#!/bin/sh
# Kindle Desk, device side. Charger in: keep awake, pause the reading UI, show pages/N.png. Charger out: normal Kindle again.
# Based on kindle-gadget (MIT, cyancity and contributors). Touches only /mnt/us; nothing on the root filesystem.
DIR=${DESK_DIR:-/mnt/us/kindle-desk}
SYS=${DESK_SYS:-/sys/class/power_supply}
INPUT=${DESK_INPUT:-/proc/bus/input/devices}
DEV=${DESK_DEV:-/dev/input}
POLL=${DESK_POLL:-5}
REASSERT=600            # redraw at least this often (seconds)
ROTATE=0                # turn the page by itself every N seconds, 0 = never
WIDTH=1264              # screen width, used to split taps into left / right
LOG=$DIR/desk.log
[ -f "$DIR/desk.conf" ] && . "$DIR/desk.conf"
for FBINK in ${DESK_FBINK:-} /mnt/us/libkh/bin/fbink /mnt/us/koreader/fbink; do [ -x "$FBINK" ] && break; done

mkdir -p "$DIR/pages"; cd "$DIR" || exit 1

log() {
  echo "$(date '+%F %T') $*" >> "$LOG"
  [ "$(wc -c < "$LOG")" -gt 65536 ] && tail -c 16384 "$LOG" > "$LOG.t" && mv -f "$LOG.t" "$LOG"
}
charging() { cat "$SYS"/*/online 2>/dev/null | grep -q '^1'; }

ui_running() { initctl status framework 2>/dev/null | grep -q "start/running"; }
ui_pause()   { initctl stop lab126_gui >/dev/null 2>&1; initctl stop framework >/dev/null 2>&1; sleep 2; }
ui_resume()  { initctl start framework >/dev/null 2>&1; initctl start lab126_gui >/dev/null 2>&1; }
awake()      { lipc-set-prop -i com.lab126.powerd preventScreenSaver "$1" >/dev/null 2>&1; }
# Amazon's metrics client spins at ~100% CPU while the UI is paused: freeze it, thaw it afterwards
metrics()    { for p in $(pidof minerva_service); do kill -"$1" "$p" 2>/dev/null; done; }

light_off() {
  cur=$(lipc-get-prop com.lab126.powerd flIntensity 2>/dev/null)
  [ -n "$cur" ] && [ "$cur" != 0 ] || return 0
  [ -f light.saved ] || echo "$cur" > light.saved
  lipc-set-prop -i com.lab126.powerd flIntensity 0 >/dev/null 2>&1
}
light_restore() {
  [ -f light.saved ] || return 0
  lipc-set-prop -i com.lab126.powerd flIntensity "$(cat light.saved)" >/dev/null 2>&1 && rm -f light.saved
}

png() { p="$DIR/pages/$(cat page 2>/dev/null || echo 0).png"; [ -f "$p" ] || p="$DIR/pages/0.png"; echo "$p"; }
draw() {
  f=$(png); [ -f "$f" ] || return 1
  h=$(md5sum "$f" | cut -d' ' -f1)
  "$FBINK" -q -W GC16 -f -g "file=$f" && echo "$h" > .last
}
step() {
  n=$(ls pages/[0-9]*.png 2>/dev/null | wc -l); [ "$n" -gt 0 ] || return
  echo $(( ($(cat page 2>/dev/null || echo 0) + $1 + n) % n )) > page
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
  log "input: keys=${k:-none} touch=${t:-none}"
}
input_off() { for p in $KPID $TPID; do kill -9 -"$p" 2>/dev/null; done; KPID=; TPID=; }

leave() { input_off; awake 0; metrics CONT; ui_running || ui_resume; light_restore; }
trap 'input_off; exit 0' TERM INT

log "start pid=$$ fbink=$FBINK"
charging || { metrics CONT; light_restore; }        # clean up after a crash while docked
docked=0; since=0; turn=0; echo none > .last
while :; do
  if charging && [ ! -f off ] && [ -f "$(png)" ]; then
    [ $docked = 0 ] && { docked=1; since=0; turn=0; echo none > .last; log "charger in"; }
    ui_running && { ui_pause; echo none > .last; }
    input_on; awake 1; light_off; metrics STOP
    [ "$ROTATE" -gt 0 ] && [ $turn -ge "$ROTATE" ] && { turn=0; step 1; }
    h=$(md5sum "$(png)" | cut -d' ' -f1)
    if [ "$h" != "$(cat .last 2>/dev/null)" ] || [ $since -ge $REASSERT ]; then
      if draw; then since=0; log "draw page $(cat page 2>/dev/null || echo 0)"; else log "draw failed"; fi
    fi
    since=$((since + POLL)); turn=$((turn + POLL))
  elif [ $docked = 1 ]; then
    docked=0; leave; log "charger out"
  fi
  sleep "$POLL"
done
