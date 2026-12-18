"""Exercise the module exactly as kiwi-proxy will: load module/provider.py by file
path, against a sibling kiwi-proxy checkout (or KIWI_PROXY_SRC). If kiwi-proxy is not
present the whole module is skipped, so the tests stay runnable in CI without it.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _find_kiwi_proxy_src() -> Path | None:
    env = os.environ.get("KIWI_PROXY_SRC")
    if env:
        # Named explicitly (CI does): that one or an error, never a skip, so a
        # wrong path cannot turn the whole suite into "0 tests, all green".
        if not (Path(env) / "kiwi_proxy" / "providers" / "base.py").exists():
            raise pytest.UsageError(f"KIWI_PROXY_SRC={env} holds no kiwi_proxy package")
        return Path(env)
    for c in (REPO.parent / "kiwi-proxy" / "src", Path.home() / "kiwi-proxy" / "src"):
        if (c / "kiwi_proxy" / "providers" / "base.py").exists():
            return c
    return None


_src = _find_kiwi_proxy_src()
if _src and str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

pytest.importorskip(
    "kiwi_proxy.providers.base",
    reason="kiwi-proxy not found; clone it beside this repo or set KIWI_PROXY_SRC",
)


def _load_module():
    path = REPO / "module" / "provider.py"
    spec = importlib.util.spec_from_file_location("kiwi_plugin_under_test", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def module():
    return _load_module()


@pytest.fixture
def provider(module):
    return module.PROVIDER


@pytest.fixture
def manifest(module):
    return module.MANIFEST


@pytest.fixture
def ctx(manifest, tmp_path):
    from kiwi_proxy.providers.base import ProviderContext

    return ProviderContext(
        name=manifest.name,
        module_dir=REPO / "module",
        state_dir=tmp_path,
        network="kf-providers",
        image=manifest.image or f"kiwi-proxy/{manifest.name}:latest",
        socks_port=manifest.socks_port,
    )


# ------------------------------------------------------------ no real podman
class UnexpectedPodman(AssertionError):
    pass


class _NoPodman:
    """Stands in for the subprocess module inside kiwi_proxy.podman: a unit test
    that reaches the real podman fails here on every machine, instead of
    building images where podman works and failing where it does not."""

    def __getattr__(self, name):
        import subprocess

        return getattr(subprocess, name)

    @staticmethod
    def run(args, *a, **kw):
        import subprocess

        if args and str(args[0]).rsplit("/", 1)[-1] == "podman":
            raise UnexpectedPodman(f"a unit test ran podman: {' '.join(map(str, args))}")
        return subprocess.run(args, *a, **kw)


@pytest.fixture(autouse=True)
def _no_podman(monkeypatch):
    from kiwi_proxy import podman

    monkeypatch.setattr(podman, "subprocess", _NoPodman())


@pytest.fixture
def no_secrets(monkeypatch):
    """No podman secrets on this machine (the node spec asks whether the
    wallet's passphrase secret exists)."""
    from kiwi_proxy import podman

    monkeypatch.setattr(podman, "secret_exists", lambda name: False)
