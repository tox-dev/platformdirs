from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, TypedDict

import pytest

import platformdirs
from platformdirs import android
from platformdirs.android import Android

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from pytest_mock import MockerFixture


@pytest.mark.skipif(os.name != "posix", reason="POSIX directory ownership")
def test_android_app_below_system_directories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = tmp_path / "data"
    package = data / "data/org.example"
    package.mkdir(parents=True)
    data.chmod(0o771)
    package.parent.chmod(0o771)
    owner = package.stat().st_uid + 1
    lstat = os.lstat

    def system_owner(path: Path) -> os.stat_result:
        info = lstat(path)
        return os.stat_result((*info[:4], owner, *info[5:])) if path in {data, package.parent} else info

    monkeypatch.setattr(os, "lstat", system_owner)
    monkeypatch.setattr(android, "android_folder", lambda: str(package))
    dirs = Android("app", ensure_exists=True)
    assert dirs.user_data_path == package / "files/app"
    assert (package / "files/app").is_dir()


@pytest.mark.usefixtures("_clear_android_caches", "_restore_platformdirs")
@pytest.mark.parametrize("root", ["A", "/system", None])
@pytest.mark.parametrize("data", ["D", "/data", None])
@pytest.mark.parametrize("path", ["/data/data/a/files", "/C"])
@pytest.mark.parametrize("shell", ["/data/data/com.app/files/usr/bin/sh", "/usr/bin/sh", None])
@pytest.mark.parametrize("prefix", ["/data/data/com.termux/files/usr", None])
def test_android_active(  # ruff:ignore[too-many-arguments]  # parametrized case inputs
    monkeypatch: pytest.MonkeyPatch,
    root: str | None,
    data: str | None,
    path: str,
    shell: str | None,
    prefix: str | None,
) -> None:
    android_env = {"ANDROID_DATA": data, "ANDROID_ROOT": root, "SHELL": shell, "PREFIX": prefix}
    with monkeypatch.context() as patch:
        for env_var in android_env:
            patch.delenv(env_var, raising=False)
        for env_var, value in {name: value for name, value in android_env.items() if value is not None}.items():
            patch.setenv(env_var, value)
        patch.setattr(sys, "path", ["/A", "/B", path, *sys.path])
        importlib.reload(platformdirs)
        expects_android = (
            root == "/system" and data == "/data" and shell is None and prefix is None and path == "/data/data/a/files"
        )
        assert (platformdirs.PlatformDirs is Android) is expects_android


@pytest.mark.usefixtures("_clear_android_caches", "_restore_platformdirs")
@pytest.mark.parametrize(
    ("env", "expects_android"),
    [
        pytest.param({}, True, id="cleared-environment"),
        pytest.param(
            {"PREFIX": "/data/data/com.termux/files/usr"},
            False,
            id="termux",
        ),
    ],
)
def test_android_build_detected_without_environment(
    monkeypatch: pytest.MonkeyPatch, env: dict[str, str], expects_android: bool
) -> None:
    with monkeypatch.context() as patch:
        for env_var in ("ANDROID_DATA", "ANDROID_ROOT", "SHELL", "PREFIX"):
            patch.delenv(env_var, raising=False)
        for env_var, value in env.items():
            patch.setenv(env_var, value)
        patch.setattr(sys, "getandroidapilevel", lambda: 34, raising=False)
        patch.setattr(sys, "path", ["/data/user/0/org.example.app/files/app", *sys.path])
        importlib.reload(platformdirs)
        assert (platformdirs.PlatformDirs is Android) is expects_android


@pytest.fixture
def _restore_platformdirs() -> Iterator[None]:
    yield
    importlib.reload(platformdirs)


@pytest.fixture
def _example_android_folder(mocker: MockerFixture) -> None:
    mocker.patch("platformdirs.android.android_folder", return_value="/data/data/com.example", autospec=True)
    mocker.patch("platformdirs.android.os.path.join", lambda *args: "/".join(args))


class AppParams(TypedDict, total=False):
    appname: str
    version: str
    appauthor: str


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({}, id="no_args"),
        pytest.param({"appname": "foo"}, id="app_name"),
        pytest.param({"appname": "foo", "appauthor": "bar"}, id="app_name_with_app_author"),
        pytest.param({"appname": "foo", "appauthor": "bar", "version": "v1.0"}, id="app_name_author_version"),
        pytest.param(
            {"appname": "foo", "appauthor": "bar", "version": "v1.0", "opinion": False},
            id="app_name_author_version_false_opinion",
        ),
    ],
)
@pytest.mark.usefixtures("_example_android_folder")
def test_android(params: AppParams, func: str) -> None:
    result = getattr(Android(**params), func)

    suffix = "/".join(("", *(params[key] for key in ("appname", "version") if key in params)))
    opinion = params.get("opinion", True)
    log_dir = {True: "/log", False: ""}[opinion]
    val = "/tmp"  # ruff:ignore[hardcoded-temp-file]  # no file is written
    runtime_dir = {True: val, False: ""}[opinion]

    expected_map = {
        "user_data_dir": f"/data/data/com.example/files{suffix}",
        "site_data_dir": f"/data/data/com.example/files{suffix}",
        "user_config_dir": f"/data/data/com.example/shared_prefs{suffix}",
        "site_config_dir": f"/data/data/com.example/shared_prefs{suffix}",
        "user_cache_dir": f"/data/data/com.example/cache{suffix}",
        "site_cache_dir": f"/data/data/com.example/cache{suffix}",
        "user_state_dir": f"/data/data/com.example/files{suffix}",
        "site_state_dir": f"/data/data/com.example/files{suffix}",
        "user_log_dir": f"/data/data/com.example/cache{suffix}{log_dir}",
        "site_log_dir": f"/data/data/com.example/cache{suffix}{log_dir}",
        "user_documents_dir": "/storage/emulated/0/Documents",
        "user_downloads_dir": "/storage/emulated/0/Download",
        "user_pictures_dir": "/storage/emulated/0/Pictures",
        "user_videos_dir": "/storage/emulated/0/Movies",
        "user_music_dir": "/storage/emulated/0/Music",
        "user_desktop_dir": "/storage/emulated/0/Documents/Desktop",
        "user_projects_dir": "/storage/emulated/0/Documents/Projects",
        "user_publicshare_dir": "/storage/emulated/0/Documents/Public",
        "user_templates_dir": "/storage/emulated/0/Documents/Templates",
        "user_fonts_dir": "/storage/emulated/0/Documents/fonts",
        "user_preference_dir": f"/data/data/com.example/shared_prefs{suffix}",
        "user_bin_dir": "/data/data/com.example/files/bin",
        "site_bin_dir": "/data/data/com.example/files/bin",
        "user_applications_dir": f"/data/data/com.example/files{suffix}",
        "site_applications_dir": f"/data/data/com.example/files{suffix}",
        "user_runtime_dir": f"/data/data/com.example/cache{suffix}{runtime_dir}",
        "site_runtime_dir": f"/data/data/com.example/cache{suffix}{runtime_dir}",
    }
    expected = expected_map[func]

    assert result == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param("/data/user/1/a/files", "/data/user/1/a", id="user"),
        pytest.param("/data/user_de/10/a/files/app", "/data/user_de/10/a", id="device-protected"),
        pytest.param("/data/data/a/files", "/data/data/a", id="data"),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/1/a/files",
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/1/a",
            id="adopted",
        ),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user_de/11/a/files/app",
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user_de/11/a",
            id="adopted-device-protected",
        ),
        pytest.param("/data/data/filesync.app/files/app", "/data/data/filesync.app", id="data-files-prefix"),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/0/filesync.app/files/app",
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/0/filesync.app",
            id="adopted-files-prefix",
        ),
        pytest.param("/data/data/a/files/app/lib/files", "/data/data/a", id="nested-files"),
    ],
)
@pytest.mark.usefixtures("_clear_android_caches")
def test_android_folder_from_sys_path(
    mocker: MockerFixture, path: str, expected: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    mocker.patch.dict(sys.modules, {"jnius": None, "android": None})

    monkeypatch.setattr(sys, "path", ["/A", "/B", path])

    assert Android().user_data_path == Path(expected, "files")


@pytest.fixture
def _clear_android_caches() -> Iterator[None]:
    # Attribute lookup resolves lazy imports before checking for the cache.
    def clear() -> None:
        for name in dir(android):
            if hasattr(cached := getattr(android, name), "cache_clear"):
                cached.cache_clear()

    clear()
    yield
    clear()


@pytest.mark.usefixtures("_clear_android_caches", "_posix_path_join")
@pytest.mark.parametrize(
    ("app_folder", "storage"),
    [
        pytest.param("/data/data/org.example.app", "/storage/emulated/0", id="owner"),
        pytest.param("/data/user/10/org.example.app", "/storage/emulated/10", id="secondary-user"),
        pytest.param("/data/user_de/10/org.example.app", "/storage/emulated/10", id="device-protected"),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/11/org.example.app",
            "/storage/emulated/11",
            id="adopted",
        ),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user_de/11/org.example.app",
            "/storage/emulated/11",
            id="adopted-device-protected",
        ),
        pytest.param(None, "/storage/emulated/0", id="unknown"),
    ],
)
@pytest.mark.parametrize(
    ("prop", "folder"),
    [
        pytest.param("user_documents_dir", "Documents", id="documents"),
        pytest.param("user_downloads_dir", "Download", id="downloads"),
        pytest.param("user_pictures_dir", "Pictures", id="pictures"),
        pytest.param("user_videos_dir", "Movies", id="videos"),
        pytest.param("user_music_dir", "Music", id="music"),
        pytest.param("user_desktop_dir", "Documents/Desktop", id="desktop"),
        pytest.param("user_projects_dir", "Documents/Projects", id="projects"),
        pytest.param("user_publicshare_dir", "Documents/Public", id="publicshare"),
        pytest.param("user_templates_dir", "Documents/Templates", id="templates"),
        pytest.param("user_fonts_dir", "Documents/fonts", id="fonts"),
    ],
)
def test_android_shared_storage_follows_user(
    mocker: MockerFixture, app_folder: str | None, storage: str, prop: str, folder: str
) -> None:
    mocker.patch.dict(sys.modules, {"jnius": None})
    mocker.patch("platformdirs.android.android_folder", return_value=app_folder, autospec=True)
    assert getattr(Android(), prop) == f"{storage}/{folder}"


@pytest.fixture
def _posix_path_join(mocker: MockerFixture) -> None:
    mocker.patch("platformdirs.android.os.path.join", lambda *args: "/".join(args))


def _context(app_folder: str) -> SimpleNamespace:
    app_dir = SimpleNamespace(getAbsolutePath=lambda: app_folder)
    return SimpleNamespace(getFilesDir=lambda: SimpleNamespace(getParentFile=lambda: app_dir))


@pytest.mark.usefixtures("_clear_android_caches", "_posix_path_join")
@pytest.mark.parametrize(
    ("activity", "service"),
    [
        pytest.param(_context("/data/user/10/org.example.app"), None, id="activity"),
        pytest.param(None, _context("/data/user/10/org.example.app"), id="service"),
    ],
)
def test_android_folder_from_python_for_android(
    mocker: MockerFixture,
    monkeypatch: pytest.MonkeyPatch,
    activity: SimpleNamespace | None,
    service: SimpleNamespace | None,
) -> None:
    classes = {
        "org.kivy.android.PythonActivity": SimpleNamespace(mActivity=activity),
        "org.kivy.android.PythonService": SimpleNamespace(mService=service),
    }
    mocker.patch.dict(sys.modules, {"jnius": _pyjnius(classes), "android": None})
    monkeypatch.setattr(sys, "path", [])
    assert Android(appname="app").user_data_dir == "/data/user/10/org.example.app/files/app"


def _pyjnius(classes: dict[str, SimpleNamespace]) -> SimpleNamespace:
    # pyjnius raises JavaException for an unknown class and for an instance method called on a class object
    def autoclass(name: str) -> SimpleNamespace:
        if name not in classes:
            msg = f"Class not found {name!r}"
            raise RuntimeError(msg)
        return classes[name]

    return SimpleNamespace(autoclass=autoclass, JavaException=RuntimeError)


@pytest.mark.usefixtures("_clear_android_caches", "_posix_path_join")
def test_android_folder_without_python_for_android_uses_sys_path(
    mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    mocker.patch.dict(sys.modules, {"jnius": _pyjnius({}), "android": None})
    monkeypatch.setattr(sys, "path", ["/data/user/10/org.example.app/files/app"])
    assert Android(appname="app").user_data_dir == "/data/user/10/org.example.app/files/app"


@pytest.mark.usefixtures("_clear_android_caches", "_posix_path_join")
@pytest.mark.parametrize(
    ("prop", "directory", "expected"),
    [
        pytest.param("user_documents_dir", "Documents", "/storage/emulated/10/Documents", id="documents"),
        pytest.param("user_downloads_dir", "Download", "/storage/emulated/10/Download", id="downloads"),
        pytest.param("user_pictures_dir", "Pictures", "/storage/emulated/10/Pictures", id="pictures"),
        pytest.param("user_videos_dir", "Movies", "/storage/emulated/10/Movies", id="videos"),
        pytest.param("user_music_dir", "Music", "/storage/emulated/10/Music", id="music"),
        pytest.param("user_desktop_dir", "Documents", "/storage/emulated/10/Documents/Desktop", id="desktop"),
        pytest.param("user_projects_dir", "Documents", "/storage/emulated/10/Documents/Projects", id="projects"),
        pytest.param("user_publicshare_dir", "Documents", "/storage/emulated/10/Documents/Public", id="publicshare"),
        pytest.param("user_templates_dir", "Documents", "/storage/emulated/10/Documents/Templates", id="templates"),
        pytest.param("user_fonts_dir", "Documents", "/storage/emulated/10/Documents/fonts", id="fonts"),
    ],
)
def test_android_media_dir_from_environment(mocker: MockerFixture, prop: str, directory: str, expected: str) -> None:
    requested: list[str] = []

    def public_directory(name: str) -> SimpleNamespace:
        requested.append(name)
        return SimpleNamespace(getAbsolutePath=lambda: f"/storage/emulated/10/{name}")

    environment = SimpleNamespace(getExternalStoragePublicDirectory=public_directory)
    mocker.patch.dict(sys.modules, {"jnius": _pyjnius({"android.os.Environment": environment})})
    assert getattr(Android(), prop) == expected
    assert requested == [directory]


@pytest.mark.usefixtures("_clear_android_caches")
@pytest.mark.parametrize(
    ("documents_dir", "expected_prefix"),
    [
        pytest.param("/storage/emulated/10/Documents/", "/storage/emulated/10/Documents", id="trailing-slash"),
        pytest.param("/", "", id="root"),
    ],
)
@pytest.mark.parametrize(
    ("prop", "subdir"),
    [
        pytest.param("user_desktop_dir", "Desktop", id="desktop"),
        pytest.param("user_projects_dir", "Projects", id="projects"),
        pytest.param("user_publicshare_dir", "Public", id="publicshare"),
        pytest.param("user_templates_dir", "Templates", id="templates"),
        pytest.param("user_fonts_dir", "fonts", id="fonts"),
    ],
)
def test_android_documents_subdir_strips_trailing_slash(
    mocker: MockerFixture, documents_dir: str, expected_prefix: str, prop: str, subdir: str
) -> None:
    environment = SimpleNamespace(
        getExternalStoragePublicDirectory=lambda _name: SimpleNamespace(getAbsolutePath=lambda: documents_dir)
    )
    mocker.patch.dict(sys.modules, {"jnius": _pyjnius({"android.os.Environment": environment})})
    assert getattr(Android(), prop) == f"{expected_prefix}/{subdir}"


@pytest.mark.usefixtures("_clear_android_caches")
@pytest.mark.parametrize(
    ("prop", "expected"),
    [
        pytest.param("user_downloads_dir", "/storage/emulated/0/Download", id="downloads"),
        pytest.param("user_desktop_dir", "/storage/emulated/0/Documents/Desktop", id="desktop"),
        pytest.param("user_projects_dir", "/storage/emulated/0/Documents/Projects", id="projects"),
        pytest.param("user_publicshare_dir", "/storage/emulated/0/Documents/Public", id="publicshare"),
        pytest.param("user_templates_dir", "/storage/emulated/0/Documents/Templates", id="templates"),
        pytest.param("user_fonts_dir", "/storage/emulated/0/Documents/fonts", id="fonts"),
    ],
)
def test_android_media_dir_without_environment_falls_back(mocker: MockerFixture, prop: str, expected: str) -> None:
    mocker.patch.dict(sys.modules, {"jnius": _pyjnius({})})
    assert getattr(Android(), prop) == expected


@pytest.mark.usefixtures("_clear_android_caches")
def test_android_folder_not_found(mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    mocker.patch.dict(sys.modules, {"jnius": None})

    monkeypatch.setattr(sys, "path", [])
    with pytest.raises(RuntimeError, match="cannot find the Android app folder"):
        _ = Android().user_data_dir


@pytest.mark.parametrize("prop", ["user_data_dir", "user_config_dir", "user_cache_dir", "user_bin_dir"])
def test_android_folder_not_found_raises(mocker: MockerFixture, prop: str) -> None:
    mocker.patch("platformdirs.android.android_folder", return_value=None, autospec=True)
    with pytest.raises(RuntimeError, match=r"^cannot find the Android app folder"):
        getattr(Android(appname="foo"), prop)


@pytest.mark.parametrize(
    ("prop", "subdir"),
    [
        pytest.param("user_log_dir", "log", id="user_log_dir"),
        pytest.param("user_runtime_dir", "tmp", id="user_runtime_dir"),
    ],
)
def test_android_ensure_exists_creates_opinion_subdir(
    mocker: MockerFixture,
    tmp_path: Path,
    prop: str,
    subdir: str,
) -> None:
    mocker.patch("platformdirs.android.android_folder", return_value=str(tmp_path), autospec=True)
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()

    result = getattr(Android(appname="myapp", ensure_exists=True), prop)

    expected = str(cache_dir / "myapp" / subdir)
    assert result == expected
    assert Path(result).is_dir()


@pytest.mark.parametrize(
    ("func", "expected"),
    [
        pytest.param("iter_config_dirs", "/data/data/com.example/shared_prefs/foo", id="config"),
        pytest.param("iter_data_dirs", "/data/data/com.example/files/foo", id="data"),
        pytest.param("iter_cache_dirs", "/data/data/com.example/cache/foo", id="cache"),
        pytest.param("iter_state_dirs", "/data/data/com.example/files/foo", id="state"),
        pytest.param("iter_log_dirs", "/data/data/com.example/cache/foo/log", id="log"),
        pytest.param("iter_runtime_dirs", "/data/data/com.example/cache/foo/tmp", id="runtime"),
    ],
)
@pytest.mark.usefixtures("_example_android_folder")
def test_android_iter_dirs_no_duplicates(func: str, expected: str) -> None:
    # Every site_*_dir on Android is defined as its user_*_dir.
    assert list(getattr(Android(appname="foo"), func)()) == [expected]


_SCOPED_APPLICATIONS_DIR: Final[str] = "/data/data/com.example/files/foo/1.0"


@pytest.mark.parametrize("func", ["user_applications_dir", "site_applications_dir"])
@pytest.mark.usefixtures("_example_android_folder")
def test_android_applications_dir_function_takes_app_arguments(mocker: MockerFixture, func: str) -> None:
    mocker.patch("platformdirs.PlatformDirs", Android)
    # Android scopes both applications directories to the app, so the function has to forward the name and version.
    assert getattr(platformdirs, func)(appname="foo", version="1.0") == _SCOPED_APPLICATIONS_DIR


@pytest.mark.parametrize("func", ["user_applications_path", "site_applications_path"])
@pytest.mark.usefixtures("_example_android_folder")
def test_android_applications_path_function_takes_app_arguments(mocker: MockerFixture, func: str) -> None:
    mocker.patch("platformdirs.PlatformDirs", Android)
    assert getattr(platformdirs, func)(appname="foo", version="1.0") == Path(_SCOPED_APPLICATIONS_DIR)


@pytest.mark.usefixtures("_example_android_folder")
def test_android_site_applications_path_multipath_keeps_pathsep() -> None:
    appname = f"foo{os.pathsep}bar"
    expected = Path(f"/data/data/com.example/files/{appname}")
    assert Android(appname=appname, multipath=True).site_applications_path == expected


@pytest.mark.skipif(sys.platform == "win32", reason="Windows ignores POSIX mode bits")
@pytest.mark.usefixtures("_umask")
@pytest.mark.parametrize("prop", ["user_log_dir", "user_runtime_dir"])
def test_android_opinion_subdir_created_private(
    mocker: MockerFixture, tmp_path: Path, modes: Callable[[Path], dict[str, int]], prop: str
) -> None:
    mocker.patch("platformdirs.android.android_folder", return_value=str(tmp_path), autospec=True)
    subdir = Path(getattr(Android(appname="app", ensure_exists=True), prop)).name
    assert modes(tmp_path) == {"cache": 0o700, "cache/app": 0o700, f"cache/app/{subdir}": 0o700}


@pytest.mark.usefixtures("_clear_android_caches")
@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/data/data/org.example.app/filesystem", id="internal-prefix"),
        pytest.param("/data/user/10/org.example.app/files-backup/lib", id="secondary-user-prefix"),
        pytest.param("/data/data/org.example.app/files\n", id="internal-newline"),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/10/org.example.app/filesystem",
            id="adopted-prefix",
        ),
        pytest.param(
            "/mnt/expand/8e06fc2f-a86a-44e8-81ce-109e0eedd5ed/user/10/org.example.app/files\n",
            id="adopted-newline",
        ),
    ],
)
def test_android_folder_requires_files_segment(
    mocker: MockerFixture, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    mocker.patch.dict(sys.modules, {"jnius": None})
    monkeypatch.setattr(sys, "path", [path])
    with pytest.raises(RuntimeError, match=r"^cannot find the Android app folder"):
        _ = Android().user_data_dir
