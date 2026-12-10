# kiln design

## Targets

A target has a name, an `action` (one of the functions in `kiln/actions.py`),
`params` (a JSON object passed to the action), `inputs` (files, relative to the
project root), `outputs` (files it writes) and `deps` (names of targets that
must be up to date before it runs). An input may be an output of one of the
target's deps; that is how targets are chained.

## Build order

`Builder.build(goal)` returns the names of the targets it ran, in the order it
ran them. The order is depth-first: before a target, each of its `deps` is
brought up to date **in the order they are listed in `deps`**, and so on
recursively. Each target is visited at most once per build. A cycle raises
`CycleError` before anything runs.

## When a target runs

A target's **fingerprint** combines its action name, its `params`, and for each
input, in the listed order, the input's path and the digest of its current
contents. The fingerprint does **not** include the fingerprints of the
target's deps, nor whether they ran.

A target runs when it has no record in the cache, when its record differs
from its fingerprint, or when any of its outputs is missing. Otherwise it is
skipped.

The fingerprint is computed when the build reaches the target, after all of
its deps are up to date, so it sees the files its deps have just written.
This gives **early cutoff**: if a dep runs again but writes byte-for-byte the
same output as before, the targets that read that output are skipped.

An input that does not exist when the build reaches its target raises
`MissingInputError`.

## The cache and failures

Records live in `.kiln/cache.json`, mapping target name to fingerprint.

- As soon as a target runs successfully its record is updated **and the cache
  file is written**, so the work survives a later failure or a crash.
- When a target's action raises, the build stops with `BuildError` (its
  `target` attribute names the target, `__cause__` is the original error).
  The failed target's record is **removed** and the cache file written, so it
  runs again next time even if its inputs go back to what they were before
  (its action may have left a half-written output behind). Targets after it
  do not run.

## Hashing

Hashing is the slow part of a no-op build, so:

- within one `build()` call each file is hashed **at most once**, except that
  a file written by a target that ran in this build is hashed again the next
  time it is needed;
- nothing is remembered between `build()` calls. A `Builder` is reused across
  builds by `kiln watch`, and files can change between builds.

`Builder.stats["hashed"]` is the number of files hashed by the most recent
`build()` call, and `Builder.stats["ran"]` the number of targets it ran.
