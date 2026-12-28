#!/usr/bin/env python3
# v6: keep OpenONU's own WOE stall watchdog active; the SER path now re-arms
# the TX engine, so the 60s triple-SER fallback should no longer trigger.
import sys
print("v6: tune_watchdog.py no-op")
sys.exit(0)
