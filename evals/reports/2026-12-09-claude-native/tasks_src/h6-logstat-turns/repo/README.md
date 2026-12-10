# logstat

Summarises the API gateway's access logs per route.

```sh
python -m logstat.cli samples/gateway.log            # table
python -m logstat.cli samples/gateway.log --json     # JSON
python -m logstat.cli - < some.log                   # read stdin
python -m logstat.cli samples/gateway.log --top 3    # plus the 3 slowest requests
```

## Log format

One request per line:

```
2026-11-02T10:15:03+01:00 GET /api/users/42?expand=1 200 123ms
```

timestamp (ISO 8601, always with a UTC offset or `Z`), method, path (the
query string is dropped), status, duration in whole milliseconds. Lines that
do not parse are counted as `malformed` and otherwise ignored. Blank lines are
neither records nor malformed.

## Output

The JSON form (also what `logstat.api.summarize` returns) is:

```json
{
  "total": 3,
  "malformed": 0,
  "routes": {
    "GET /api/users/42": {"count": 2, "errors": 0, "error_rate": 0.0, "mean_ms": 101.5}
  }
}
```

- `routes` is keyed by `"METHOD path"`; in the JSON text the keys are sorted.
- `errors` counts responses with status 500 or above.
- `error_rate` is `errors / count`, rounded to 4 decimal places.
- All latency figures (`*_ms`) are in milliseconds, **rounded to 1 decimal
  place** with Python's `round(value, 1)`.

The table prints the same figures, one route per row, busiest route first.

## Callers

`logstat.api.summarize` is a library entry point: `dashboard/panel.py` (the
on-call dashboard) and the capacity-planning job import it, so its signature
and output must stay backward compatible.
