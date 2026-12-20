"""Locate QGIS' real Python and install the optional OpenAI SDK safely."""

import importlib.util
import site
import subprocess
import sys
from pathlib import Path

PACKAGE_SPEC = "openai>=1.0"


def openai_available():
    ensure_user_site_on_path()
    try:
        return importlib.util.find_spec("openai") is not None
    except (ImportError, AttributeError, ValueError):
        return False


def ensure_user_site_on_path():
    """Make ``pip --user`` installs visible in embedded QGIS Python."""
    try:
        user_site = site.getusersitepackages()
    except AttributeError:
        return
    if user_site and user_site not in sys.path:
        # Append so QGIS-bundled packages keep priority over user packages.
        sys.path.append(user_site)
    importlib.invalidate_caches()


def python_executable():
    """Return python.exe, never qgis-bin.exe.

    In embedded QGIS, ``sys.executable`` can point to the QGIS launcher. Running
    it with ``-m pip`` opens another QGIS instead of installing a package.
    """
    candidates = []
    executable = Path(sys.executable)
    if executable.stem.lower().startswith("python"):
        candidates.append(executable)
    for prefix in (sys.exec_prefix, sys.base_prefix, sys.prefix):
        if prefix:
            root = Path(prefix)
            candidates.extend((root / "python.exe", root / "bin" / "python3", root / "bin" / "python"))
    if executable.name.lower().startswith("qgis"):
        qgis_root = executable.parent.parent
        candidates.extend(sorted(qgis_root.glob("apps/Python*/python.exe"), reverse=True))
    seen = set()
    for candidate in candidates:
        candidate = candidate.resolve()
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate.is_file() and candidate.stem.lower().startswith("python"):
            return candidate
    return None


def install_command():
    executable = python_executable()
    if executable is None:
        return None
    return [str(executable), "-m", "pip", "install", "--user", PACKAGE_SPEC]


def manual_install_command():
    command = install_command()
    if command is None:
        return f'python -m pip install --user "{PACKAGE_SPEC}"'
    return subprocess.list2cmdline(command)


def install_openai():
    """Install the SDK in the QGIS user environment. Safe to call in a worker."""
    if openai_available():
        return "openai ya está instalado."
    command = install_command()
    if command is None:
        raise RuntimeError(
            "No encontré el python.exe de QGIS. Abre la Consola de Python de QGIS y ejecuta:\n"
            + manual_install_command()
        )
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300,
            creationflags=creation_flags,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("No se pudo ejecutar pip: " + str(exc)) from exc
    ensure_user_site_on_path()
    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "").strip().splitlines()[-8:]
        raise RuntimeError("pip no pudo instalar openai.\n" + "\n".join(details))
    if not openai_available():
        raise RuntimeError("openai se instaló, pero QGIS aún no lo detecta. Reinicia QGIS y vuelve a probar.")
    return "openai instalado correctamente."
