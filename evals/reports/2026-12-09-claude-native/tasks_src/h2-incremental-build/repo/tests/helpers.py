from pathlib import Path

from kiln.graph import Target


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def t(name, action, inputs=(), outputs=(), deps=(), **params):
    return Target(name, action, tuple(inputs), tuple(outputs), tuple(deps), params)


def chain():
    """src/a.txt -> upper -> build/a.txt -> concat (+ src/b.txt) -> dist/out.txt"""
    return {
        "shout": t("shout", "upper", ["src/a.txt"], ["build/a.txt"]),
        "bundle": t("bundle", "concat", ["build/a.txt", "src/b.txt"], ["dist/out.txt"],
                    deps=["shout"]),
    }
