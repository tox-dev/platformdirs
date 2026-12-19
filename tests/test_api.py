from __future__ import annotations

import builtins
import errno
import functools
import importlib
import inspect
import os
import re
import stat
import sys
from pathlib import Path
from subprocess import check_output  # ruff:ignore[suspicious-subprocess-import]  # import-cost subprocess test
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, ParamSpec

import pytest

import platformdirs
from platformdirs.macos import MacOS
from platformdirs.unix import Unix, geteuid
from platformdirs.windows import Windows

# The interpreter owns the import-hook signature; this reference is restored after each test.
_REAL_IMPORT: Final[Callable[..., ModuleType]] = builtins.__import__  # simplint: ignore[callable-ellipsis]  # hook
_Args = ParamSpec("_Args")


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from types import ModuleType
    from typing import Any

    from pytest_mock import MockerFixture


def test_import_platformdirs_skips_typing() -> None:
    code = "import sys, platformdirs; print('typing' in sys.modules)"
    # A coverage process hook imports typing in the child before platformdirs loads.
    env = {name: value for name, value in os.environ.items() if not name.startswith("COVERAGE_")}
    assert check_output([sys.executable, "-c", code], text=True, env=env).strip() == "False"


@pytest.mark.parametrize(
    ("platform", "expected"),
    [pytest.param("win32", "Windows", id="windows"), pytest.param("darwin", "MacOS", id="macos")],
)
def test_native_platform_class(platform: str, expected: str, monkeypatch: pytest.MonkeyPatch) -> None:
    try:
        with monkeypatch.context() as patch:
            patch.setattr(sys, "platform", platform)
            assert importlib.reload(platformdirs).PlatformDirs.__name__ == expected
    finally:
        importlib.reload(platformdirs)


@pytest.mark.skipif(sys.platform == "win32", reason="Unix credentials")
def test_unix_uid_patch_expires() -> None:
    code = """
from pytest import MonkeyPatch
from platformdirs import unix

with MonkeyPatch.context() as patch:
    patch.setattr("platformdirs._runtime.geteuid", lambda: -1)
    unix.geteuid()
print(unix.geteuid())
"""
    assert int(check_output([sys.executable, "-c", code], text=True)) == geteuid()


def test_package_metadata() -> None:
    assert hasattr(platformdirs, "__version__")
    assert hasattr(platformdirs, "__version_info__")


def test_method_result_is_str(func: str) -> None:
    result = getattr(platformdirs, func)()
    assert isinstance(result, str)


def test_property_result_is_str(func: str) -> None:
    result = getattr(platformdirs.PlatformDirs("MyApp", "MyCompany", version="1.0"), func)
    assert isinstance(result, str)


def test_method_result_is_path(func_path: str) -> None:
    result = getattr(platformdirs, func_path)()
    assert isinstance(result, Path)


def test_property_result_is_path(func_path: str) -> None:
    result = getattr(platformdirs.PlatformDirs("MyApp", "MyCompany", version="1.0"), func_path)
    assert isinstance(result, Path)


def test_function_interface_is_in_sync(func: str) -> None:
    function_dir = getattr(platformdirs, func)
    function_path = getattr(platformdirs, func.replace("_dir", "_path"))
    assert inspect.isfunction(function_dir)
    assert inspect.isfunction(function_path)
    function_dir_signature = inspect.Signature.from_callable(function_dir)
    function_path_signature = inspect.Signature.from_callable(function_path)
    assert function_dir_signature.parameters == function_path_signature.parameters


@pytest.mark.parametrize("func", ["user_applications_dir", "user_applications_path"])
def test_user_applications_function_boolean_options_are_keyword_only(func: str) -> None:
    # These options have not shipped yet, so they can be keyword-only without breaking any caller.
    parameters = inspect.Signature.from_callable(getattr(platformdirs, func)).parameters
    positional = [name for name, param in parameters.items() if param.kind is param.POSITIONAL_OR_KEYWORD]
    assert positional == ["appname", "appauthor", "version"]


@pytest.mark.parametrize("func", ["site_applications_dir", "site_applications_path"])
def test_site_applications_function_keeps_multipath_positional(func: str) -> None:
    # multipath has been the first positional argument since 4.9.0, so the app arguments are keyword-only.
    parameters = inspect.Signature.from_callable(getattr(platformdirs, func)).parameters
    positional = [name for name, param in parameters.items() if param.kind is param.POSITIONAL_OR_KEYWORD]
    assert positional == ["multipath", "ensure_exists"]


def test_function_matches_its_property_for_app_arguments(func: str) -> None:
    function = getattr(platformdirs, func)
    scoped = getattr(platformdirs.PlatformDirs("MyApp", "MyCompany", version="1.0"), func)
    takes_app_arguments = {"appname", "version"} <= inspect.Signature.from_callable(function).parameters.keys()
    # A function without the app arguments can only ever return the unscoped base directory, so a property that
    # is app-scoped on any platform is out of its reach. Only one direction holds: a function may have to take
    # arguments this platform ignores because another platform scopes the same property.
    if takes_app_arguments:  # simplint: ignore[conditional-in-test]  # fixture spans different signatures
        assert function(appname="MyApp", appauthor="MyCompany", version="1.0") == scoped
    else:
        assert scoped == getattr(platformdirs.PlatformDirs(), func)


def _fake_import(
    name: str,
    global_vars: Mapping[str, Any] | None = None,  # simplint: ignore[imprecise-annotation]  # import globals
    local_vars: Mapping[str, Any] | None = None,  # simplint: ignore[imprecise-annotation]  # import locals
    fromlist: Sequence[str] | None = (),
    level: int = 0,
) -> ModuleType:
    if name == "ctypes":
        msg = f"No module named {name}"
        raise ModuleNotFoundError(msg)
    return _REAL_IMPORT(name, global_vars, local_vars, fromlist, level)


def mock_import(func: Callable[_Args, None]) -> Callable[_Args, None]:
    @functools.wraps(func)
    def wrap(*args: _Args.args, **kwargs: _Args.kwargs) -> None:
        platformdirs_module_items = [item for item in sys.modules.items() if item[0].startswith("platformdirs")]
        try:
            builtins.__import__ = _fake_import  # ty: ignore[invalid-assignment]  # patched import hook
            for name, _ in platformdirs_module_items:
                del sys.modules[name]
            return func(*args, **kwargs)
        finally:
            # restore original modules
            builtins.__import__ = _REAL_IMPORT  # ty: ignore[invalid-assignment]  # restore import hook
            for name, module in platformdirs_module_items:
                sys.modules[name] = module

    return wrap


@mock_import
def test_no_ctypes(func: str) -> None:
    import platformdirs  # ruff:ignore[import-outside-top-level]  # imported under the patched import hook

    result = getattr(platformdirs.PlatformDirs("MyApp", "MyCompany", version="1.0"), func)
    assert isinstance(result, str)


def test_mypy_subclassing() -> None:
    # Ensure that PlatformDirs / AppDirs is seen as a valid superclass by mypy
    # This is a static type-checking test to ensure we work around
    # the following mypy issue: https://github.com/python/mypy/issues/10962
    class PlatformDirsSubclass(platformdirs.PlatformDirs): ...

    class AppDirsSubclass(platformdirs.AppDirs): ...

    expected = platformdirs.PlatformDirs("MyApp").user_data_dir
    assert (PlatformDirsSubclass("MyApp").user_data_dir, AppDirsSubclass("MyApp").user_data_dir) == (expected, expected)


@pytest.mark.parametrize("kind", ["config", "data", "cache", "state", "log", "runtime"])
def test_iter_dirs_yields_user_before_site(kind: str) -> None:
    # docs/howto.rst merges config in reverse of this order so the user directory wins.
    dirs = platformdirs.PlatformDirs("MyApp", "MyCompany", version="1.0")
    assert next(getattr(dirs, f"iter_{kind}_dirs")()) == getattr(dirs, f"user_{kind}_dir")


_APP_FIELDS: Final[list[pytest.ParameterSet]] = [
    pytest.param("appname", id="appname"),
    pytest.param("appauthor", id="appauthor"),
    pytest.param("version", id="version"),
]
_INVALID_APP_VALUES: Final[list[pytest.ParameterSet]] = [
    pytest.param("../evil", "must stay inside the base directory", id="parent"),
    pytest.param("nested/../../evil", "must stay inside the base directory", id="nested-parent"),
    pytest.param("..\\evil", "must stay inside the base directory", id="backslash-parent"),
    pytest.param("/evil", "must stay inside the base directory", id="rooted"),
    pytest.param("\\evil", "must stay inside the base directory", id="backslash-rooted"),
    pytest.param("//server/share/evil", "must stay inside the base directory", id="unc"),
    pytest.param(
        "C:/evil",
        "must stay inside the base directory",
        marks=pytest.mark.skipif(sys.platform != "win32", reason="drive letters only exist on Windows"),
        id="drive",
    ),
    pytest.param("a\x00b", "must not contain a null byte", id="null-byte"),
]


@pytest.mark.parametrize("field", _APP_FIELDS)
@pytest.mark.parametrize(("value", "reason"), _INVALID_APP_VALUES)
def test_invalid_app_argument_is_rejected(field: str, value: str, reason: str) -> None:
    args = {"appname": "app", "appauthor": "author", "version": "1.0"} | {field: value}
    with pytest.raises(ValueError, match=rf"^{field} {reason}, got {re.escape(repr(value))}$"):
        platformdirs.PlatformDirs(args["appname"], args["appauthor"], args["version"])


@pytest.mark.parametrize("field", _APP_FIELDS)
@pytest.mark.parametrize(("value", "reason"), _INVALID_APP_VALUES)
def test_invalid_app_argument_is_rejected_on_assignment(field: str, value: str, reason: str) -> None:
    dirs = platformdirs.PlatformDirs("app", "author", "1.0")
    with pytest.raises(ValueError, match=rf"^{field} {reason}, got {re.escape(repr(value))}$"):
        setattr(dirs, field, value)


@pytest.mark.parametrize(
    ("field", "value", "parts"),
    [
        pytest.param("appname", "other", ("author", "other", "1.0"), id="appname"),
        pytest.param("appname", None, (), id="appname-none"),
        pytest.param("appauthor", False, ("app", "1.0"), id="appauthor-false"),
        pytest.param("version", None, ("author", "app"), id="version-none"),
    ],
)
def test_app_argument_assignment_within_base_changes_the_path(
    mocker: MockerFixture, field: str, value: str | bool | None, parts: tuple[str, ...]
) -> None:
    # only Windows paths include appauthor
    mocker.patch("platformdirs.windows.get_win_folder", return_value="C:/Local", autospec=True)
    dirs = Windows("app", "author", "1.0")
    setattr(dirs, field, value)
    assert Path(dirs.user_data_dir) == Path(os.path.normpath("C:/Local"), *parts)


@pytest.mark.parametrize(
    "appname",
    [
        pytest.param("Company/App", id="nested"),
        pytest.param("..app", id="leading-dots"),
        pytest.param("app..", id="trailing-dots"),
    ],
)
def test_appname_within_base_is_accepted(appname: str) -> None:
    assert platformdirs.PlatformDirs(appname).user_data_dir.endswith(appname)


_KINDS: Final[list[pytest.ParameterSet]] = [
    pytest.param(kind, id=kind) for kind in ("config", "data", "cache", "state", "log", "runtime")
]
_POSIX_ONLY: Final[pytest.MarkDecorator] = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows ignores POSIX mode bits"
)
# Unix checks the owner of the runtime directory against geteuid, which Windows lacks.
_EXISTING_KINDS: Final[list[pytest.ParameterSet]] = [
    *(pytest.param(kind, id=kind) for kind in ("config", "data", "cache", "state", "log")),
    pytest.param("runtime", id="runtime", marks=_POSIX_ONLY),
]


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # XDG variables only take POSIX absolute paths, so drive the Unix defaults through the home directory instead.
    for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(var, raising=False)
    for var in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(var, str(tmp_path / "home"))
    # The runtime directory has no home default, and a missing XDG_RUNTIME_DIR is accepted as is. On Windows the
    # drive-less POSIX path resolves against the current drive.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XDG_RUNTIME_DIR", (tmp_path / "home" / "run").as_posix().removeprefix(tmp_path.drive))
    return tmp_path / "home"


@pytest.fixture
def user_dirs(home: Path) -> dict[str, Path]:
    return {
        "config": home / ".config" / "app",
        "data": home / ".local" / "share" / "app",
        "cache": home / ".cache" / "app",
        "state": home / ".local" / "state" / "app",
        "log": home / ".local" / "state" / "app" / "log",
        "runtime": Path(os.environ["XDG_RUNTIME_DIR"], "app"),
    }


@pytest.mark.parametrize("kind", _EXISTING_KINDS)
def test_place_file_returns_path_under_user_dir(user_dirs: dict[str, Path], kind: str) -> None:
    assert _place(kind)("sub/app.toml") == user_dirs[kind] / "sub" / "app.toml"


def _place(kind: str, *, ensure_exists: bool = False) -> Callable[[str | Path], Path]:
    return getattr(Unix(appname="app", ensure_exists=ensure_exists), f"place_{kind}_file")


@pytest.mark.parametrize("kind", _EXISTING_KINDS)
def test_place_file_creates_parent_directories(user_dirs: dict[str, Path], kind: str) -> None:
    _place(kind)("sub/deeper/app.toml")
    assert (user_dirs[kind] / "sub" / "deeper").is_dir()


@pytest.mark.parametrize("kind", _EXISTING_KINDS)
@pytest.mark.usefixtures("user_dirs")
def test_place_file_does_not_create_the_file(kind: str) -> None:
    assert not _place(kind)("app.toml").exists()


def test_place_runtime_file_outside_unix(user_dirs: dict[str, Path]) -> None:
    assert MacOS(appname="app").place_runtime_file("app.sock") == user_dirs["runtime"] / "app.sock"


@pytest.mark.usefixtures("home")
def test_place_file_accepts_path_like() -> None:
    assert _place("config")(Path("sub", "app.toml")).parent.is_dir()


@_POSIX_ONLY
@pytest.mark.parametrize("ensure_exists", [pytest.param(False, id="lookup"), pytest.param(True, id="ensure-exists")])
@pytest.mark.parametrize("kind", _KINDS)
def test_place_file_creates_directories_private(
    home: Path, user_dirs: dict[str, Path], kind: str, ensure_exists: bool
) -> None:
    _place(kind, ensure_exists=ensure_exists)("sub/app.toml")
    sub = user_dirs[kind] / "sub"
    created = [path for path in (sub, *sub.parents) if path.is_relative_to(home)]
    assert {path: oct(stat.S_IMODE(path.stat().st_mode)) for path in created} == dict.fromkeys(created, "0o700")


@_POSIX_ONLY
def test_place_file_keeps_mode_of_existing_directories(home: Path) -> None:
    home.mkdir()
    home.chmod(0o755)
    _place("config")("app.toml")
    assert stat.S_IMODE(home.stat().st_mode) == 0o755


@_POSIX_ONLY
def test_ensure_exists_creates_below_sticky_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (shared := tmp_path / "shared").mkdir()
    shared.chmod(0o1777)
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    assert Unix(appname="app", ensure_exists=True).user_data_dir == str(shared / "base" / "app")
    assert {path.name: stat.S_IMODE(path.stat().st_mode) for path in (shared / "base", shared / "base" / "app")} == {
        "base": 0o700,
        "app": 0o700,
    }


@_POSIX_ONLY
def test_place_file_creates_below_sticky_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (shared := tmp_path / "shared").mkdir()
    shared.chmod(0o1777)
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    path = Unix(appname="app").place_data_file("nested/file.txt")
    assert path == shared / "base" / "app" / "nested" / "file.txt"
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


@_POSIX_ONLY
def test_ensure_exists_rejects_writable_parent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (shared := tmp_path / "shared").mkdir()
    shared.chmod(0o777)
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    with pytest.raises(PermissionError):
        _ = Unix(appname="app", ensure_exists=True).user_data_dir
    assert not (shared / "base").exists()


@_POSIX_ONLY
def test_group_writable_user_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tmp_path.chmod(0o775)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    dirs = Unix("app", ensure_exists=True)
    assert dirs.user_config_path == tmp_path / "app"
    assert stat.S_IMODE(dirs.user_config_path.stat().st_mode) == 0o700
    assert dirs.place_config_file("state") == tmp_path / "app" / "state"


@_POSIX_ONLY
@pytest.mark.parametrize("change", ["owner", "mode"])
def test_ensure_exists_checks_new_shared_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture, change: str
) -> None:
    (shared := tmp_path / "shared").mkdir()
    shared.chmod(0o1777)
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    original_mkdir = Path.mkdir
    original_lstat = os.lstat
    changed: set[Path] = set()

    def mkdir(path: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False) -> None:
        original_mkdir(path, mode=mode, parents=parents, exist_ok=exist_ok)
        if path == shared / "base":
            changed.add(path)

    def lstat(path: str | os.PathLike[str]) -> os.stat_result:
        info = original_lstat(path)
        if Path(path) in changed:
            return {
                "owner": os.stat_result((*info[:4], info.st_uid + 1, *info[5:])),
                "mode": os.stat_result((stat.S_IFDIR | 0o777, *info[1:])),
            }[change]
        return info

    mocker.patch.object(Path, "mkdir", autospec=True, side_effect=mkdir)
    mocker.patch.object(os, "lstat", autospec=True, side_effect=lstat)
    with pytest.raises(PermissionError):
        _ = Unix(appname="app", ensure_exists=True).user_data_dir
    assert not (shared / "base" / "app").exists()


@_POSIX_ONLY
@pytest.mark.parametrize(
    ("code", "message"),
    [
        pytest.param(errno.ENOENT, "is missing", id="removed"),
        pytest.param(errno.EIO, "cannot be checked", id="io-error"),
    ],
)
def test_ensure_exists_rejects_unreadable_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture, code: int, message: str
) -> None:
    (shared := tmp_path / "shared").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    original_lstat = os.lstat

    def lstat(path: str | os.PathLike[str]) -> os.stat_result:
        if Path(path) == shared:
            raise OSError(code, os.strerror(code), str(shared))
        return original_lstat(path)

    mocker.patch.object(os, "lstat", autospec=True, side_effect=lstat)
    with pytest.raises(PermissionError, match=message):
        _ = Unix(appname="app", ensure_exists=True).user_data_dir
    assert not (shared / "base").exists()


@_POSIX_ONLY
def test_ensure_exists_rejects_nondirectory_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture
) -> None:
    (shared := tmp_path / "shared").mkdir()
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    original_lstat = os.lstat

    def lstat(path: str | os.PathLike[str]) -> os.stat_result:
        info = original_lstat(path)
        return os.stat_result((stat.S_IFREG | 0o644, *info[1:])) if Path(path) == shared else info

    mocker.patch.object(os, "lstat", autospec=True, side_effect=lstat)
    with pytest.raises(PermissionError, match="not a directory"):
        _ = Unix(appname="app", ensure_exists=True).user_data_dir
    assert not (shared / "base").exists()


@_POSIX_ONLY
def test_ensure_exists_windows_creation_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (shared := tmp_path / "shared").mkdir()
    shared.chmod(0o770)
    monkeypatch.setenv("XDG_DATA_HOME", str(shared / "base"))
    monkeypatch.setattr("platformdirs.api.sys", SimpleNamespace(platform="win32"))
    assert Unix(appname="app", ensure_exists=True).user_data_dir == str(shared / "base" / "app")
    assert (shared / "base" / "app").is_dir()


@pytest.mark.usefixtures("home")
def test_place_file_creates_nested_parents() -> None:
    dirs = Unix("app")
    name = Path(*["n"] * 80, "app.toml")
    previous = sys.getrecursionlimit()
    try:
        sys.setrecursionlimit(len(inspect.stack()) + 50)
        path = dirs.place_config_file(name)
    finally:
        sys.setrecursionlimit(previous)
    assert path == dirs.user_config_path / name
    assert path.parent.is_dir()


_ESCAPING_NAMES: Final[list[pytest.ParameterSet]] = [
    pytest.param("../evil", id="parent"),
    pytest.param("sub/../../evil", id="nested-parent"),
    pytest.param("..\\evil", id="backslash-parent"),
    pytest.param("/evil", id="rooted"),
    pytest.param("\\evil", id="backslash-rooted"),
    pytest.param("//server/share/evil", id="unc"),
    pytest.param(
        "C:/evil",
        marks=pytest.mark.skipif(sys.platform != "win32", reason="drive letters only exist on Windows"),
        id="drive",
    ),
    pytest.param(
        "C:evil",
        marks=pytest.mark.skipif(sys.platform != "win32", reason="drive letters only exist on Windows"),
        id="drive-relative",
    ),
]


@pytest.mark.parametrize("name", _ESCAPING_NAMES)
@pytest.mark.usefixtures("home")
def test_place_file_rejects_name_escaping_the_directory(name: str) -> None:
    with pytest.raises(ValueError, match=rf"^name must stay inside the base directory, got {re.escape(repr(name))}$"):
        _place("config")(name)


_WINDOWS_SEPARATOR: Final[pytest.MarkDecorator] = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows path separator"
)


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("", id="empty"),
        pytest.param(".", id="dot"),
        pytest.param("app.toml/", id="trailing-slash"),
        pytest.param("sub/.", id="directory-dot"),
        pytest.param("sub\\", id="backslash", marks=_WINDOWS_SEPARATOR),
        pytest.param("sub\\.", id="backslash-dot", marks=_WINDOWS_SEPARATOR),
    ],
)
def test_place_file_rejects_name_without_a_file(name: str, home: Path) -> None:
    with pytest.raises(ValueError, match=rf"^name must point to a file, got {re.escape(repr(name))}$"):
        _place("config")(name)
    assert not home.exists()


def test_place_file_rejects_name_with_null_byte(home: Path) -> None:
    with pytest.raises(ValueError, match=r"^name must not contain a null byte, got 'app\\x00\.toml'$"):
        _place("config")("app\x00.toml")
    assert not home.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Backslashes separate Windows paths")
@pytest.mark.parametrize("name", [pytest.param("sub\\", id="backslash"), pytest.param("sub\\.", id="backslash-dot")])
@pytest.mark.usefixtures("home")
def test_place_file_keeps_literal_backslash(name: str) -> None:
    assert _place("config")(name).name == name


def test_place_file_rejected_name_creates_nothing(home: Path) -> None:
    with pytest.raises(ValueError, match="must stay inside"):
        _place("config")("../evil")
    assert not home.exists()


@pytest.mark.usefixtures("home")
def test_place_file_on_missing_root_raises_file_not_found(mocker: MockerFixture) -> None:
    # On a missing Windows drive or network share, even the root fails with FileNotFoundError.
    mocker.patch.object(Path, "mkdir", autospec=True, side_effect=FileNotFoundError)
    with pytest.raises(FileNotFoundError):
        _place("config")("app.toml")


_SUFFIXES: Final[list[pytest.ParameterSet]] = [pytest.param("file", id="file"), pytest.param("files", id="files")]
_MISSING: Final[list[pytest.ParameterSet]] = [
    pytest.param("file", None, id="file"),
    pytest.param("files", [], id="files"),
]


@pytest.fixture
def dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Unix:
    # XDG only accepts POSIX absolute paths, so Windows drops the drive and needs it as the current one.
    monkeypatch.chdir(tmp_path)
    root = tmp_path.as_posix().removeprefix(tmp_path.drive)
    for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR"):
        monkeypatch.setenv(var, f"{root}/user/{var}")
    for var in ("XDG_CONFIG_DIRS", "XDG_DATA_DIRS"):
        monkeypatch.setenv(var, os.pathsep.join(f"{root}/site/{var}/{index}" for index in (1, 2)))
    return Unix("find-files-test")


@pytest.fixture
def config_paths(dirs: Unix) -> list[Path]:
    return list(dirs.iter_config_paths())


@pytest.fixture
def user_file(dirs: Unix, kind: str) -> Path:
    # An existing XDG_RUNTIME_DIR is only used with mode 0o700, which place_runtime_file creates it with.
    (path := getattr(dirs, f"place_{kind}_file")("app.toml")).touch()
    return path


@pytest.mark.parametrize("dirs_class", [pytest.param(Unix, id="unix"), pytest.param(MacOS, id="macos")])
@pytest.mark.parametrize("kind", [pytest.param("config", id="config"), pytest.param("data", id="data")])
@pytest.mark.parametrize(
    "suffix", [pytest.param("", id="same"), pytest.param("/", id="slash"), pytest.param("/.", id="dot")]
)
def test_equivalent_xdg_dirs_keep_first_spelling(equivalent_xdg_dirs: tuple[Unix | MacOS, str], kind: str) -> None:
    dirs, home = equivalent_xdg_dirs
    assert list(getattr(dirs, f"iter_{kind}_dirs")()) == [home]


@pytest.fixture
def equivalent_xdg_dirs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dirs_class: type[Unix | MacOS],
    kind: str,
    suffix: str,
) -> tuple[Unix | MacOS, str]:
    monkeypatch.chdir(tmp_path)
    root = tmp_path.as_posix().removeprefix(tmp_path.drive)
    home = f"{root}{suffix}"
    monkeypatch.setenv(f"XDG_{kind.upper()}_HOME", home)
    monkeypatch.setenv(f"XDG_{kind.upper()}_DIRS", root)
    return dirs_class(), home


@pytest.mark.parametrize("dirs_class", [pytest.param(Unix, id="unix"), pytest.param(MacOS, id="macos")])
@pytest.mark.parametrize("kind", [pytest.param("config", id="config"), pytest.param("data", id="data")])
@pytest.mark.parametrize(
    "suffix", [pytest.param("", id="same"), pytest.param("/", id="slash"), pytest.param("/.", id="dot")]
)
def test_equivalent_xdg_paths_appear_once(equivalent_xdg_dirs: tuple[Unix | MacOS, str], kind: str) -> None:
    dirs, home = equivalent_xdg_dirs
    assert list(getattr(dirs, f"iter_{kind}_paths")()) == [Path(home)]


@pytest.mark.parametrize("dirs_class", [pytest.param(Unix, id="unix"), pytest.param(MacOS, id="macos")])
@pytest.mark.parametrize("kind", [pytest.param("config", id="config"), pytest.param("data", id="data")])
@pytest.mark.parametrize(
    "suffix", [pytest.param("", id="same"), pytest.param("/", id="slash"), pytest.param("/.", id="dot")]
)
def test_equivalent_xdg_files_appear_once(equivalent_xdg_dirs: tuple[Unix | MacOS, str], kind: str) -> None:
    dirs, home = equivalent_xdg_dirs
    expected = Path(home) / "app.toml"
    expected.touch()
    assert getattr(dirs, f"find_{kind}_files")("app.toml") == [expected]


@pytest.mark.parametrize("kind", _EXISTING_KINDS)
def test_find_file_returns_user_file(dirs: Unix, kind: str, user_file: Path) -> None:
    assert getattr(dirs, f"find_{kind}_file")("app.toml") == user_file


@pytest.mark.parametrize("kind", _EXISTING_KINDS)
def test_find_files_lists_user_file_once(dirs: Unix, kind: str, user_file: Path) -> None:
    assert getattr(dirs, f"find_{kind}_files")("app.toml") == [user_file]


@pytest.mark.parametrize(("suffix", "expected"), _MISSING)
@pytest.mark.parametrize("kind", _KINDS)
def test_find_missing_file(dirs: Unix, kind: str, suffix: str, expected: list[Path] | None) -> None:
    assert getattr(dirs, f"find_{kind}_{suffix}")("app.toml") == expected


@pytest.mark.parametrize(("suffix", "expected"), _MISSING)
def test_find_skips_directory_with_the_name(dirs: Unix, suffix: str, expected: list[Path] | None) -> None:
    (dirs.user_config_path / "app.toml").mkdir(parents=True)
    assert getattr(dirs, f"find_config_{suffix}")("app.toml") == expected


def test_find_config_file_prefers_user_over_site(dirs: Unix, config_paths: list[Path]) -> None:
    user = _touch(config_paths[0] / "app.toml")
    _touch(config_paths[2] / "app.toml")
    assert dirs.find_config_file("app.toml") == user


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


def test_find_config_file_falls_back_to_site(dirs: Unix, config_paths: list[Path]) -> None:
    site = _touch(config_paths[2] / "app.toml")
    assert dirs.find_config_file("app.toml") == site


def test_find_config_files_orders_user_before_site(dirs: Unix, config_paths: list[Path]) -> None:
    expected = [_touch(config_paths[index] / "app.toml") for index in (0, 2)]
    assert dirs.find_config_files("app.toml") == expected


@pytest.mark.parametrize(
    ("suffix", "expected"),
    [
        pytest.param("file", Path("second", "app.toml"), id="file"),
        pytest.param("files", [Path("second", "app.toml"), Path("first", "app.toml")], id="files"),
    ],
)
@pytest.mark.parametrize("kind", _EXISTING_KINDS)
def test_find_searches_overridden_path_iterator(
    dirs: Unix, kind: str, suffix: str, expected: Path | list[Path]
) -> None:
    directories = [Path("second"), Path("first")]
    for directory in directories:
        _touch(directory / "app.toml")
    custom_class = type("CustomDirs", (Unix,), {f"iter_{kind}_paths": lambda _: iter(directories)})
    assert getattr(custom_class(dirs.appname), f"find_{kind}_{suffix}")("app.toml") == expected


@_POSIX_ONLY
@pytest.mark.skipif(sys.platform != "win32" and os.geteuid() == 0, reason="root searches any directory")
def test_find_skips_directory_that_denies_access(dirs: Unix, config_paths: list[Path]) -> None:
    # Like a root-owned 0700 /etc/xdg/app that a normal user cannot search.
    _touch((denied := config_paths[1]) / "app.toml")
    site = _touch(config_paths[2] / "app.toml")
    denied.chmod(0)
    try:
        assert dirs.find_config_file("app.toml") == site
        assert dirs.find_config_files("app.toml") == [site]
    finally:
        denied.chmod(0o700)


@pytest.mark.parametrize(("suffix", "expected"), _MISSING)
def test_find_treats_overlong_name_as_missing(dirs: Unix, suffix: str, expected: list[Path] | None) -> None:
    # A name over the 255 byte limit fails stat with ENAMETOOLONG instead of EACCES, and needs no mode bits to set up.
    dirs.user_config_path.mkdir(parents=True)
    assert getattr(dirs, f"find_config_{suffix}")("a" * 256) == expected


def test_find_config_file_accepts_nested_path_like(dirs: Unix, config_paths: list[Path]) -> None:
    nested = _touch(config_paths[1] / "sub" / "app.toml")
    assert dirs.find_config_file(Path("sub", "app.toml")) == nested


@pytest.mark.parametrize("multipath", [pytest.param(True, id="multipath"), pytest.param(False, id="single-path")])
@pytest.mark.parametrize("kind", [pytest.param(kind, id=kind) for kind in ("config", "data")])
@pytest.mark.usefixtures("root_owned_paths")
def test_find_file_finds_root_placed_file_in_first_site_dir(
    dirs: Unix, mocker: MockerFixture, kind: str, multipath: bool
) -> None:
    mocker.patch("platformdirs.unix.geteuid", return_value=0, autospec=True)
    dirs.use_site_for_root = True
    dirs.multipath = multipath
    getattr(dirs, f"place_{kind}_file")("app.toml").touch()
    first_site_dir = os.environ[f"XDG_{kind.upper()}_DIRS"].split(os.pathsep)[0]
    assert getattr(dirs, f"find_{kind}_file")("app.toml") == Path(first_site_dir, "find-files-test", "app.toml")


@pytest.mark.parametrize("suffix", _SUFFIXES)
@pytest.mark.parametrize("kind", _KINDS)
def test_find_creates_no_directory_with_ensure_exists(dirs: Unix, tmp_path: Path, kind: str, suffix: str) -> None:
    dirs.ensure_exists = True
    getattr(dirs, f"find_{kind}_{suffix}")("app.toml")
    assert list(tmp_path.iterdir()) == []


def test_find_keeps_ensure_exists_on_the_instance(dirs: Unix) -> None:
    dirs.ensure_exists = True
    dirs.find_config_file("app.toml")
    assert dirs.ensure_exists is True


@pytest.mark.parametrize(("suffix", "expected"), _MISSING)
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("app.toml/", id="trailing-slash"),
        pytest.param("app.toml/.", id="trailing-dot"),
        pytest.param("app.toml///", id="multiple-trailing-slashes"),
        pytest.param("app.toml\\", marks=_WINDOWS_SEPARATOR, id="trailing-backslash"),
        pytest.param("app.toml\\.", marks=_WINDOWS_SEPARATOR, id="backslash-dot"),
    ],
)
def test_find_does_not_match_file_with_directory_suffix(
    dirs: Unix, suffix: str, expected: list[Path] | None, name: str
) -> None:
    _touch(dirs.user_config_path / "app.toml")
    assert getattr(dirs, f"find_config_{suffix}")(name) == expected


@pytest.fixture
def windows_dirs(dirs: Unix, mocker: MockerFixture) -> Unix:
    mocker.patch("platformdirs.api.sys", autospec=True, platform="win32")
    return dirs


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("NUL", id="null"),
        pytest.param("sub/nul ", id="space"),
        pytest.param("LPT9.", id="trailing-dot"),
        pytest.param("com¹", id="superscript"),
        pytest.param("CONOUT$", id="console"),
    ],
)
def test_place_rejects_windows_device_name(windows_dirs: Unix, name: str) -> None:
    with pytest.raises(ValueError, match=rf"^name must point to a file, got {re.escape(repr(name))}$"):
        windows_dirs.place_config_file(name)


@pytest.mark.parametrize(("suffix", "expected"), _MISSING)
def test_find_ignores_windows_device_name(
    windows_dirs: Unix, suffix: str, expected: list[Path] | None, mocker: MockerFixture
) -> None:
    mocker.patch("os.path.isfile", autospec=True, return_value=True)
    assert getattr(windows_dirs, f"find_config_{suffix}")("NUL") == expected


def test_place_rejects_extension_resolving_to_device(windows_dirs: Unix, mocker: MockerFixture) -> None:
    mocker.patch("platformdirs.api.ntpath", autospec=True).abspath.return_value = r"\\.\NUL"
    with pytest.raises(ValueError, match=r"^name must point to a file, got 'NUL\.txt'$"):
        windows_dirs.place_config_file("NUL.txt")


@pytest.mark.parametrize("name", ["COM", "COM0", "LPT10", "COM4x"])
def test_place_accepts_unreserved_port_name(windows_dirs: Unix, name: str) -> None:
    assert windows_dirs.place_config_file(name) == windows_dirs.user_config_path / name


def test_place_accepts_extension_resolving_to_file(windows_dirs: Unix, mocker: MockerFixture) -> None:
    mocker.patch("platformdirs.api.ntpath", autospec=True).abspath.return_value = r"C:\NUL.txt"
    assert windows_dirs.place_config_file("NUL.txt") == windows_dirs.user_config_path / "NUL.txt"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows reserves NUL")
def test_posix_accepts_windows_device_name(dirs: Unix) -> None:
    path = dirs.place_config_file("NUL")
    path.touch()
    assert dirs.find_config_file("NUL") == path


@pytest.mark.parametrize("suffix", _SUFFIXES)
@pytest.mark.parametrize(
    "name",
    [pytest.param("app\x00.toml", id="string"), pytest.param(Path("app\x00.toml"), id="path-like")],
)
def test_find_rejects_name_with_null_byte(dirs: Unix, suffix: str, name: str | Path) -> None:
    with pytest.raises(ValueError, match=r"^name must not contain a null byte, got 'app\\x00\.toml'$"):
        getattr(dirs, f"find_config_{suffix}")(name)


@pytest.mark.parametrize("suffix", _SUFFIXES)
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("../evil", id="parent"),
        pytest.param("../evil/", id="parent-with-trailing-slash"),
        pytest.param("nested/../../evil", id="nested-parent"),
        pytest.param("..\\evil", id="backslash-parent"),
        pytest.param("/evil", id="rooted"),
        pytest.param("\\evil", id="backslash-rooted"),
        pytest.param("//server/share/evil", id="unc"),
        pytest.param(Path("..", "evil"), id="path-like-parent"),
        pytest.param(
            "C:/evil",
            marks=pytest.mark.skipif(sys.platform != "win32", reason="drive letters only exist on Windows"),
            id="drive",
        ),
    ],
)
def test_find_rejects_name_escaping_the_directory(dirs: Unix, name: str | Path, suffix: str) -> None:
    with pytest.raises(
        ValueError, match=rf"^name must stay inside the base directory, got {re.escape(repr(os.fspath(name)))}$"
    ):
        getattr(dirs, f"find_config_{suffix}")(name)


@_POSIX_ONLY
@pytest.mark.usefixtures("_clear_xdg_env", "_umask")
@pytest.mark.parametrize(
    ("dirs_class", "prop", "created"),
    [
        pytest.param(Unix, "site_cache_dir", "/var/cache/app", id="unix-cache"),
        pytest.param(Unix, "site_state_dir", "/var/lib/app", id="unix-state"),
        pytest.param(Unix, "site_log_dir", "/var/log/app", id="unix-log"),
        pytest.param(Unix, "site_runtime_dir", "/run/app", id="unix-runtime"),
        pytest.param(MacOS, "site_log_dir", "/Library/Logs/app", id="macos-log"),
    ],
)
def test_system_site_dir_keeps_default_mode(
    mocker: MockerFixture, dirs_class: type[Unix | MacOS], prop: str, created: str
) -> None:
    mocker.patch("sys.platform", "linux")
    mkdir = mocker.patch.object(Path, "mkdir", autospec=True)
    getattr(dirs_class(appname="app", ensure_exists=True), prop)
    assert mkdir.call_args_list == [mocker.call(Path(created), mode=0o777, exist_ok=True)]
