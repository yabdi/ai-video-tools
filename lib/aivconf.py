"""Read the per-project build.conf.

The scripts run with CWD set to the project folder (the prelude cd's there), so
`build.conf` is simply in the current directory. Keeping this in one place means a
new setting is read the same way by the shell builds and the python builders.

    from aivconf import conf
    ep = conf("episode")
    cap = float(conf("cap", 3.5))
"""
import os
import re


def conf(key, default=""):
    """Value of `key=` in ./build.conf, or default.

    Blank lines and `#` comments are ignored, and so is a trailing ` # …` on a value:
    `punch=0.85   # why` has to read as 0.85, which is how lib/common.sh's aiv_conf
    reads the same file.
    """
    try:
        with open("build.conf") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == key:
                    return re.sub(r"\s+#.*$", "", v).strip()
    except FileNotFoundError:
        pass
    return default
