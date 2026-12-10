# snap

`snap` takes content-addressed snapshots of a project directory: it lists the
files to keep, hashes them into a manifest, and packs them into a tarball.

```sh
python -m snapkit.cli list PATH          # files that would be snapshotted
python -m snapkit.cli manifest PATH      # path, size and sha256 of each
python -m snapkit.cli pack PATH OUT.tar  # write the archive
```

## Choosing files

Files are left out according to `PATH/.snapignore` and the optional
`extra_ignore` list in `PATH/snap.toml`. The format of both is defined in
[docs/IGNORE_FORMAT.md](docs/IGNORE_FORMAT.md). `.snapignore` and `snap.toml`
themselves are always included.

```toml
# snap.toml
extra_ignore = ["*.bak", "!important.bak"]
```

## Layout

- `snapkit/ignore.py`: parses ignore patterns and answers "is this path
  excluded?"
- `snapkit/config.py`: reads `snap.toml` and builds the rules for a root
- `snapkit/walker.py`: walks a root and returns the files to snapshot
- `snapkit/manifest.py`, `snapkit/archive.py`: hashing and packing
- `snapkit/cli.py`: the command line
