"""Read the per-project build.conf.

The scripts run with CWD set to the project folder (the prelude cd's there), so
`build.conf` is simply in the current directory. Keeping this in one place means a
new setting is read the same way by the shell builds and the python builders.

    from aivconf import conf
    ep = conf("episode")
    cap = float(conf("cap", 3.5))
"""
import os


def conf(key, default=""):
    """Value of `key=` in ./build.conf, or default. Blank lines and # are ignored."""
    try:
        with open("build.conf") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return v.strip()
    except FileNotFoundError:
        pass
    return default
