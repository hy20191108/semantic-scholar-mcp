# Dashboard

The dashboard is a web page that shows how often each tool was called, how many calls failed,
how long they took, and the log of the server. It is off unless you turn it on:

```json
"env": { "DASHBOARD__ENABLED": "true" }
```

The server then opens `http://127.0.0.1:25000/dashboard/` in your browser. If the port is
taken, it uses the next free one and writes the address to its log.

| Variable | Default | Meaning |
| --- | --- | --- |
| `DASHBOARD__ENABLED` | `false` | Start the dashboard with the server |
| `DASHBOARD__OPEN_ON_LAUNCH` | `true` | Open it in the browser |
| `DASHBOARD__HOST` | `127.0.0.1` | Address to listen on |
| `DASHBOARD__PORT` | `25000` | First port to try |
| `DASHBOARD__MAX_LOG_MESSAGES` | `1000` | Log messages to keep |

The dashboard has no password, and its log holds what you searched for. With
`DASHBOARD__HOST=0.0.0.0` everyone who can reach your machine can read it.

Nothing records cache hits, search queries, opened papers and PDF conversions yet, so these
panels stay at zero.
