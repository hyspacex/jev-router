# roombook

Allocates meeting rooms for a building from a CSV export of the booking
system, and reports on the result.

```sh
python -m roombook.cli rooms.csv meetings.csv            # text report
python -m roombook.cli rooms.csv meetings.csv --json     # machine-readable
python tools/gen_quarter.py --rooms 40000 --meetings 100000 out/   # synthetic data
```

## Inputs

`rooms.csv` has `number,capacity`. Room numbers are unique integers, but the
export is not sorted and the numbers are not contiguous (floors skip ranges).

`meetings.csv` has `id,start,end,size`. Times are integer minutes from the
start of the quarter. A meeting occupies the half-open interval `[start, end)`,
so a meeting that ends at 600 and one that starts at 600 do not overlap.
`end > start` and `size >= 1` are checked on load.

## Allocation

The rules live in the docstring of `roombook.allocate.assign_rooms`; the
facilities team relies on them (the "lowest-numbered room" rule keeps
bookings on the lower floors, which are cheaper to heat), so they must not
change.

## Scale

A quarter for the whole campus is about 100,000 meetings over 40,000 rooms.
The text report also prints the number of overlapping meeting pairs and the
peak number of meetings running at once.
