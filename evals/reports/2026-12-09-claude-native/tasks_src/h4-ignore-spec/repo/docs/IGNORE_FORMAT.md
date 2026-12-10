# The `.snapignore` format

A `.snapignore` file in the root of a snapshot tells `snap` which files to
leave out. The format is deliberately close to `.gitignore`, but this document
is the definition: where it differs from git, this document wins.

Paths are always relative to the snapshot root, use `/` as the separator, and
never start with `/` or `./`. The root itself is never matched.

## Lines

1. A blank line matches nothing. A line whose first character is `#` is a
   comment. Put a backslash in front of a first `#` to match a name that
   starts with `#`: `\#notes` matches the file `#notes`.
2. Trailing spaces are removed, unless the last one is escaped with a
   backslash: `name\ ` matches `name ` (one trailing space). Leading spaces
   are kept and are part of the pattern. Lines may end in `\n` or `\r\n`; the
   `\r` is not part of the pattern.
3. A leading `!` negates the pattern: a path it matches is included again
   (see "Which pattern wins" and "Excluded directories"). `\!` at the start
   matches a literal `!`.
4. A backslash makes the next character literal everywhere in the pattern:
   `\*`, `\?`, `\[`, `\\`. A backslash at the very end of the line is ignored.

## What a pattern matches

5. A trailing `/` makes the pattern match **directories only**. The slash is
   then removed before the rules below are applied. `build/` matches the
   directory `build` (anywhere, see rule 6) but not a file named `build`.
6. If the pattern, after rule 5, contains a `/` at the beginning or in the
   middle, it is **anchored**: it is matched against the whole path from the
   root (a leading `/` is dropped first). Otherwise it is matched against the
   **last component** of the path, at any depth.
   - `*.log` matches `a.log`, `x/a.log` and `x/y/a.log`.
   - `/todo.txt` matches `todo.txt` but not `docs/todo.txt`.
   - `docs/*.md` matches `docs/a.md` but not `docs/x/a.md` and not
     `x/docs/a.md`.
7. Wildcards:
   - `*` matches any run of characters except `/`, including an empty one.
   - `?` matches exactly one character except `/`.
   - `[abc]`, `[a-z]` and `[!abc]` match one character from (or not from) the
     set, never `/`. A `]` right after `[` or `[!` is part of the set. A `[`
     with no closing `]` is a literal `[`.
8. Two consecutive asterisks have a special meaning only as a whole path
   component:
   - A leading `**/` matches in all directories: `**/cache` is the same as
     `cache`, and `**/cache/x` matches `cache/x` and `a/b/cache/x`. A pattern
     starting with `**/` is anchored (rule 6) apart from that prefix.
   - A trailing `/**` matches everything inside: `logs/**` matches
     `logs/a` and `logs/a/b`, but not `logs` itself.
   - `/**/` matches zero or more directories: `a/**/b` matches `a/b`,
     `a/x/b` and `a/x/y/b`.
   - Anywhere else, `**` is the same as `*`.
9. Matching is case sensitive.

## Which pattern wins

10. Patterns are read in order, and for a given path the **last** pattern that
    matches it decides: a plain pattern excludes it, a `!` pattern includes
    it. A path that no pattern matches is included.
11. When a snapshot has a `.snapignore` and also `extra_ignore` lines in
    `snap.toml`, the `extra_ignore` lines come after the file's lines, so they
    win.

## Excluded directories

12. A path is excluded if it is excluded by rule 10, **or if any of the
    directories it is inside is excluded**. Once a directory is excluded,
    nothing below it can be included again, whatever later `!` patterns say;
    `snap` does not even list the directory's contents.

    ```
    build/
    !build/keep.txt      # has no effect: build/ is excluded
    ```

    To keep one file from a directory, exclude the directory's contents rather
    than the directory itself:

    ```
    build/*
    !build/keep.txt      # build/keep.txt is included
    ```

    Here `build` itself is not matched by `build/*`, so it stays included and
    rule 10 applies to each entry inside it. Note that `build/*` only matches
    entries directly inside `build`; `build/sub/x.o` is excluded because its
    directory `build/sub` is.

## Examples

| patterns                     | path              | dir? | excluded |
| ---------------------------- | ----------------- | ---- | -------- |
| `*.pyc`                      | `a/b/c.pyc`       | no   | yes      |
| `tmp/`                       | `src/tmp`         | yes  | yes      |
| `tmp/`                       | `src/tmp`         | no   | no       |
| `tmp/`                       | `src/tmp/x.txt`   | no   | yes      |
| `/out`                       | `lib/out`         | yes  | no       |
| `*.log`, `!keep.log`         | `x/keep.log`      | no   | no       |
| `!keep.log`, `*.log`         | `x/keep.log`      | no   | yes      |
| `logs/`, `!logs/a.txt`       | `logs/a.txt`      | no   | yes      |
| `a/**/z`                     | `a/z`             | no   | yes      |
| `\#x`                        | `#x`              | no   | yes      |
| `f\*`                        | `fa`              | no   | no       |
