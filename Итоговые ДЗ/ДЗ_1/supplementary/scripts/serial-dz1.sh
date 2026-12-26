#!/bin/bash
set -u
stty -F /dev/ttyS0 115200 -echo -opost 2>/dev/null || true
exec > /dev/ttyS0 2>&1
printf '\n=== DZ1 FINAL B POSTBOOT START ===\n'
date --iso-8601=seconds
hostname
printf 'Before boot ID: '; cat /root/hw1/review/before-final-B-boot-id
printf 'Current boot ID: '; cat /proc/sys/kernel/random/boot_id
sha256sum /usr/local/libexec/hw1-control
cat /etc/security/hw1-faillock.conf
python3 /root/hw1/reboot.py B
rc=$?
printf 'Test exit code: %s\n' "$rc"
if [ "$rc" -eq 0 ]; then
  cat /root/hw1/reboot-B.json
  printf '\n=== DZ1 FINAL B POSTBOOT PASS ===\n'
else
  printf '\n=== DZ1 FINAL B POSTBOOT FAIL ===\n'
fi
exit "$rc"
