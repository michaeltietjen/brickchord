# Brickchord library setup.
#
# KNULLI (TrimUI Brick) build: _vendor/ holds one unpacked NumPy, for the Python 3.12
# of the public KNULLI, and pygame comes from the system. Newer KNULLI builds (the
# Brick Pro's) have Python 3.14, which can't load it: for those, _vendor/wheels/ holds
# NumPy for the later versions, and the right one is unpacked on first launch.
#
# R36Max / ArkOS-family build: _vendor/wheels/ holds NumPy and pygame wheels for
# several Python versions (aarch64). On first launch the pair matching this
# device's Python is unpacked into _vendor/cpXY/ and reused after that. The
# bundled pygame is only used when the system doesn't have one, because the
# firmware's own pygame/SDL is built for its screen.
# The bundled pygame's SDL knows X11 and Wayland only, not the KMS/DRM screen of
# a handheld: main.visible_display() switches it to the firmware's SDL when needed.
import os
import re
import sys
import zipfile

APP = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(APP, "_vendor")
# The R36 family zip holds all three apps; their libraries sit once, next to them.
_SHARED = os.path.join(os.path.dirname(APP), "brick_vendor")
if not os.path.isdir(VENDOR) and os.path.isdir(_SHARED):
    VENDOR = _SHARED


def _log(*a):
    print("vendor:", *a, flush=True)


def _unpack(whl, dest):
    tmp = dest + ".part"
    if os.path.isdir(tmp):
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(whl) as z:
        for m in z.namelist():
            # skip test suites, docs and examples: not needed to run
            if "/tests/" in m or m.startswith(("pygame/examples/", "pygame/docs/")):
                continue
            z.extract(m, tmp)
    os.replace(tmp, dest)


def _unpacked_fits():
    """Is the unpacked NumPy in _vendor/ built for the Python that is running?"""
    have = []
    for d in ("core", "_core"):
        p = os.path.join(VENDOR, "numpy", d)
        if os.path.isdir(p):
            have += [m.group(1) for m in (re.match(r"_multiarray_umath\.cpython-(\d+)", f) for f in os.listdir(p)) if m]
    return not have or "%d%d" % sys.version_info[:2] in have


def setup(need_pygame=True):
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    if os.path.isdir(os.path.join(VENDOR, "numpy")) and _unpacked_fits():   # KNULLI layout
        sys.path.insert(0, VENDOR)
        return
    wheels = os.path.join(VENDOR, "wheels")
    if not os.path.isdir(wheels):
        return                                                 # system libraries only
    tag = "cp%d%d" % sys.version_info[:2]
    have = os.listdir(wheels)
    base = os.path.join(VENDOR, tag)
    if not any(("-%s-" % tag) in w for w in have):
        # nothing here was built for this Python: say which versions are, and make no empty folder
        tags = sorted({m.group(1) for m in (re.search(r"-cp3(\d+)-", w) for w in have) if m}, key=int)
        _log("this download has no libraries for Python %d.%d (it has them for %s)."
             % (sys.version_info[0], sys.version_info[1], ", ".join("3." + t for t in tags) or "none"))
        _log("get the latest release, or report your firmware and this line.")
        return
    os.makedirs(base, exist_ok=True)
    for lib in ("numpy", "pygame"):
        if lib == "pygame":
            if not need_pygame:
                continue
            try:
                import pygame  # noqa: F401  (system pygame wins)
                _log("using system pygame", pygame.version.ver)
                continue
            except Exception:
                pass
        dest = os.path.join(base, lib)
        if not os.path.isdir(dest):
            whl = [w for w in have if w.startswith(lib + "-") and ("-%s-" % tag) in w]
            if not whl:
                _log("no bundled %s for Python %d.%d" % ((lib,) + sys.version_info[:2]))
                continue
            _log("first run: unpacking", whl[0])
            _unpack(os.path.join(wheels, whl[0]), dest)
        sys.path.insert(0, dest)
        _log("using bundled", lib, "for", tag)
