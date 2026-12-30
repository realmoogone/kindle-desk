#!/bin/sh
# Name: Kindle Desk
# Shown in the library as a book. Opening it once connects the Kindle to the computer.
B=/mnt/us/kindle-desk
mkdir -p $B
printf '%s\n' '@PUBKEY@' > $B/key.pub
[ -f $B/boot.sh ] || cat > $B/boot.sh <<'BOOT'
@BOOT@
BOOT
sh $B/boot.sh
# stay awake for 30 minutes so the computer can finish the setup
setsid sh -c 'i=0; while [ $i -lt 30 ]; do lipc-set-prop -i com.lab126.powerd preventScreenSaver 1; sleep 60; i=$((i+1)); done; lipc-set-prop -i com.lab126.powerd preventScreenSaver 0' >/dev/null 2>&1 &
grep -q "KOReader missing" $B/boot.log && echo "Install KOReader first, then open me again"
echo "IP: $(ifconfig wlan0 2>/dev/null | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p')"
