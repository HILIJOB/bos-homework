#!/bin/bash
set -e
stty -F /dev/ttyS0 115200 -echo -opost 2>/dev/null || true
exec > /dev/ttyS0 2>&1
printf '\n=== DZ2 PARTIAL ROLLBACK POSTBOOT START ===\n'
date --iso-8601=seconds
hostname
printf 'Before boot ID: '; cat /root/hw2/review/before-rollback-boot-id
printf 'Current boot ID: '; cat /proc/sys/kernel/random/boot_id
sha256sum -c /root/hw2/review/control-before.sha256
sleep 2
python3 /root/hw2/control.py detect
python3 /root/hw2/review/mount_audit.py A-after-reboot
printf '\n=== DZ2 A MEASUREMENT JSON START ===\n'
cat /root/hw2/review/A-after-reboot.json
printf '\n=== DZ2 A MEASUREMENT JSON END ===\n'
python3 /root/hw2/control.py restore
python3 /root/hw2/review/mount_audit.py B-restored
printf '\n=== DZ2 B MEASUREMENT JSON START ===\n'
cat /root/hw2/review/B-restored.json
printf '\n=== DZ2 B MEASUREMENT JSON END ===\n'
sha256sum -c /root/hw2/review/control-before.sha256
printf '\n=== DZ2 PARTIAL ROLLBACK POSTBOOT PASS ===\n'
