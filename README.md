# Network Uptime Monitor

Lightweight connectivity monitoring with timestamped logs, heartbeat and a watchdog that restarts the monitor when needed.

## Running locally

```sh
python internet_monitor_v1.py
```

Requires Windows/Python and psutil. Configure the ping target and local paths; review watchdog process settings before use.

## Security

Configure placeholders locally; never commit secrets, generated reports or customer files. This source snapshot has undergone static review; integration and production tests have not been run.
