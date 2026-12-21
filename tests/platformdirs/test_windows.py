from __future__ import annotations

import ctypes
import importlib
import ntpath
import os
import pathlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final, TypedDict

import pytest
from pytest_mock import MockType

import platformdirs
from platformdirs import windows
from platformdirs.windows import (
    Windows,
    get_win_folder,
    get_win_folder_from_env_vars,
    get_win_folder_from_registry,
    get_win_folder_if_csidl_name_not_env_var,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from pytest_mock import MockerFixture

_WIN_FOLDERS: Final[dict[str, str]] = {
    "CSIDL_APPDATA": r"C:\Users\Test\AppData\Roaming",
    "CSIDL_LOCAL_APPDATA": r"C:\Users\Test\AppData\Local",
    "CSIDL_COMMON_APPDATA": r"C:\ProgramData",
    "CSIDL_PERSONAL": r"C:\Users\Test\Documents",
    "CSIDL_DOWNLOADS": r"C:\Users\Test\Downloads",
    "CSIDL_MYPICTURES": r"C:\Users\Test\Pictures",
    "CSIDL_MYVIDEO": r"C:\Users\Test\Videos",
    "CSIDL_MYMUSIC": r"C:\Users\Test\Music",
    "CSIDL_DESKTOPDIRECTORY": r"C:\Users\Test\Desktop",
    "CSIDL_PROGRAMS": r"C:\Users\Test\AppData\Roaming\Microsoft\Windows\Start Menu\Programs",
    "CSIDL_COMMON_PROGRAMS": r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
    "CSIDL_TEMPLATES": r"C:\Users\Test\AppData\Roaming\Microsoft\Windows\Templates",
    "CSIDL_PUBLIC": r"C:\Users\Public",
    "CSIDL_USER_PROGRAM_FILES": r"C:\Users\Test\AppData\Local\Programs",
}

_LOCAL: Final[str] = os.path.normpath(_WIN_FOLDERS["CSIDL_LOCAL_APPDATA"])
_COMMON: Final[str] = os.path.normpath(_WIN_FOLDERS["CSIDL_COMMON_APPDATA"])


@pytest.fixture(autouse=True)
def win_folder_mock(mocker: MockerFixture) -> MockType:
    return mocker.patch(
        "platformdirs.windows.get_win_folder", autospec=True, side_effect=lambda csidl: _WIN_FOLDERS[csidl]
    )


class AppParams(TypedDict, total=False):
    appname: str
    version: str
    appauthor: str


@pytest.mark.parametrize(
    ("params", "suffix_parts", "cache_parts"),
    [
        pytest.param({}, (), (), id="no_args"),
        pytest.param({"appname": "foo"}, ("foo", "foo"), ("foo", "foo", "Cache"), id="app_name"),
        pytest.param(
            {"appname": "foo", "version": "v1.0"},
            ("foo", "foo", "v1.0"),
            ("foo", "foo", "Cache", "v1.0"),
            id="app_name_version",
        ),
    ],
)
def test_windows(params: AppParams, suffix_parts: tuple[str, ...], cache_parts: tuple[str, ...], func: str) -> None:
    result = getattr(Windows(**params), func)

    # match host separators
    local = os.path.join(_LOCAL, *suffix_parts)  # ruff:ignore[os-path-join]
    common = os.path.join(_COMMON, *suffix_parts)  # ruff:ignore[os-path-join]  # host separators
    temp = os.path.join(_LOCAL, "Temp", *suffix_parts)  # ruff:ignore[os-path-join]  # host separators
    cache_local = os.path.join(_LOCAL, *cache_parts)  # ruff:ignore[os-path-join]  # host separators
    cache_common = os.path.join(_COMMON, *cache_parts)  # ruff:ignore[os-path-join]  # host separators
    log = os.path.join(_LOCAL, *suffix_parts, "Logs")  # ruff:ignore[os-path-join]  # host separators
    log_common = os.path.join(_COMMON, *suffix_parts, "Logs")  # ruff:ignore[os-path-join]  # host separators

    expected_map = {
        "user_data_dir": local,
        "site_data_dir": common,
        "user_config_dir": local,
        "site_config_dir": common,
        "user_cache_dir": cache_local,
        "site_cache_dir": cache_common,
        "user_state_dir": local,
        "site_state_dir": common,
        "user_log_dir": log,
        "site_log_dir": log_common,
        "user_documents_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_PERSONAL"]),
        "user_downloads_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_DOWNLOADS"]),
        "user_pictures_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_MYPICTURES"]),
        "user_videos_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_MYVIDEO"]),
        "user_music_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_MYMUSIC"]),
        "user_desktop_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_DESKTOPDIRECTORY"]),
        "user_projects_dir": os.path.normpath(pathlib.Path("~/Projects").expanduser()),
        "user_publicshare_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_PUBLIC"]),
        "user_templates_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_TEMPLATES"]),
        "user_fonts_dir": os.path.normpath(str(Path(_LOCAL) / "Microsoft" / "Windows" / "Fonts")),
        "user_preference_dir": local,
        "user_bin_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_USER_PROGRAM_FILES"]),
        "site_bin_dir": os.path.join(_COMMON, "bin"),  # ruff:ignore[os-path-join]  # match host separators
        "user_applications_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_PROGRAMS"]),
        "site_applications_dir": os.path.normpath(_WIN_FOLDERS["CSIDL_COMMON_PROGRAMS"]),
        "user_runtime_dir": temp,
        "site_runtime_dir": temp,
    }
    assert result == expected_map[func]


def test_site_applications_path_multipath_keeps_pathsep(mocker: MockerFixture) -> None:
    folder = rf"C:\ProgramData\Start{os.pathsep}Menu"
    mocker.patch.dict(_WIN_FOLDERS, {"CSIDL_COMMON_PROGRAMS": folder})
    assert Windows(multipath=True).site_applications_path == Path(folder)


@pytest.mark.parametrize(
    ("func", "csidl_name"),
    [
        pytest.param("user_templates_dir", "CSIDL_TEMPLATES", id="templates"),
        pytest.param("user_publicshare_dir", "CSIDL_PUBLIC", id="publicshare"),
        pytest.param("user_bin_dir", "CSIDL_USER_PROGRAM_FILES", id="bin"),
    ],
)
def test_windows_dir_follows_known_folder(win_folder_mock: MockType, func: str, csidl_name: str) -> None:
    win_folder_mock.side_effect = {csidl_name: r"D:\Moved"}.__getitem__
    assert getattr(Windows(), func) == os.path.normpath(r"D:\Moved")


_DEFAULT_PUBLIC: Final[str] = os.path.join("C:\\", "Users", "Public")  # ruff:ignore[os-path-join]  # host separators


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param({"PUBLIC": r"D:\Users\Shared"}, r"D:\Users\Shared", id="public"),
        pytest.param(
            {"PUBLIC": "", "SYSTEMDRIVE": "E:"},
            str(Path("E:\\", "Users", "Public")),
            id="system-drive",
        ),
        pytest.param({}, _DEFAULT_PUBLIC, id="default"),
        pytest.param({"USERPROFILE": "relative", "HOME": ""}, _DEFAULT_PUBLIC, id="unusable-home"),
        pytest.param(
            {"PUBLIC": r"relative\Public", "SYSTEMDRIVE": "E:"},
            str(Path("E:\\", "Users", "Public")),
            id="relative-public",
        ),
        pytest.param({"PUBLIC": r"D:Users\Public"}, _DEFAULT_PUBLIC, id="drive-relative-public"),
        pytest.param({"PUBLIC": r".\D:\Users"}, _DEFAULT_PUBLIC, id="drive-after-dot"),
        pytest.param({"PUBLIC": r"\Users\Public"}, _DEFAULT_PUBLIC, id="rooted-without-drive"),
        pytest.param({"PUBLIC": r"\\server"}, _DEFAULT_PUBLIC, id="unc-without-share"),
        pytest.param({"PUBLIC": r"\\server\share"}, r"\\server\share", id="unc-public"),
        pytest.param({"PUBLIC": "D:\\Shared\u00a0"}, "D:\\Shared\u00a0", id="trailing-no-break-space"),
        pytest.param({"SYSTEMDRIVE": "1:"}, _DEFAULT_PUBLIC, id="non-letter-system-drive"),
        pytest.param({"PUBLIC": "", "SYSTEMDRIVE": "E"}, _DEFAULT_PUBLIC, id="system-drive-without-colon"),
    ],
)
def test_get_win_folder_from_env_vars_public(mocker: MockerFixture, env: dict[str, str], expected: str) -> None:
    mocker.patch.dict(os.environ, env, clear=True)
    assert get_win_folder_from_env_vars("CSIDL_PUBLIC") == expected


def test_user_projects_dir_raises_without_home(
    monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture, tmp_path: Path
) -> None:
    # On POSIX, a missing or relative HOME bypasses os.path.expanduser and uses the password database.
    monkeypatch.setenv("HOME", str(tmp_path))
    mocker.patch.object(os.path, "expanduser", return_value="~/Projects", autospec=True)
    with pytest.raises(RuntimeError, match=r"^could not determine the home directory for '~/Projects'"):
        _ = Windows().user_projects_dir


@pytest.mark.skipif(sys.platform != "win32", reason="ntpath.expanduser reads USERPROFILE")
def test_user_projects_dir_ignores_empty_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", "")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert Windows().user_projects_dir == str(tmp_path / "Projects")


def test_roaming_uses_appdata(win_folder_mock: MockType) -> None:
    _result = Windows(appname="foo", roaming=True).user_data_dir
    win_folder_mock.assert_called_with("CSIDL_APPDATA")


def test_non_roaming_uses_local_appdata(win_folder_mock: MockType) -> None:
    _result = Windows(appname="foo", roaming=False).user_data_dir
    win_folder_mock.assert_called_with("CSIDL_LOCAL_APPDATA")


@pytest.mark.parametrize("suffix", [pytest.param("dir", id="dir"), pytest.param("path", id="path")])
def test_user_log_function_forwards_roaming(mocker: MockerFixture, suffix: str) -> None:
    mocker.patch("platformdirs.PlatformDirs", Windows)
    result = getattr(platformdirs, f"user_log_{suffix}")("foo", roaming=True)
    assert Path(result) == Path(os.path.normpath(_WIN_FOLDERS["CSIDL_APPDATA"]), "foo", "foo", "Logs")


def test_appauthor_false_skips_author() -> None:
    result = Windows(appname="foo", appauthor=False).user_data_dir
    assert result == os.path.join(_LOCAL, "foo")  # ruff:ignore[os-path-join]  # match host separators


def test_appauthor_explicit() -> None:
    result = Windows(appname="foo", appauthor="bar").user_data_dir
    assert result == os.path.join(_LOCAL, "bar", "foo")  # ruff:ignore[os-path-join]  # match host separators


@pytest.mark.parametrize(
    ("csidl_name", "env_var", "value"),
    [
        pytest.param("CSIDL_APPDATA", "APPDATA", r"C:\Users\Test\AppData\Roaming", id="appdata"),
        pytest.param("CSIDL_LOCAL_APPDATA", "LOCALAPPDATA", r"C:\Users\Test\AppData\Local", id="local_appdata"),
        pytest.param("CSIDL_COMMON_APPDATA", "ALLUSERSPROFILE", r"C:\ProgramData", id="common_appdata"),
    ],
)
def test_get_win_folder_from_env_vars_direct(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, env_var: str, value: str
) -> None:
    monkeypatch.setenv(env_var, value)
    assert get_win_folder_from_env_vars(csidl_name) == value


_USERPROFILE_CSIDL_PARAMS: Final[list[pytest.ParameterSet]] = [
    pytest.param("CSIDL_PERSONAL", "Documents", id="personal"),
    pytest.param("CSIDL_DOWNLOADS", "Downloads", id="downloads"),
    pytest.param("CSIDL_MYPICTURES", "Pictures", id="pictures"),
    pytest.param("CSIDL_MYVIDEO", "Videos", id="video"),
    pytest.param("CSIDL_MYMUSIC", "Music", id="music"),
    pytest.param("CSIDL_DESKTOPDIRECTORY", "Desktop", id="desktop"),
]


@pytest.mark.parametrize(("csidl_name", "subfolder"), _USERPROFILE_CSIDL_PARAMS)
def test_get_win_folder_from_env_vars_user_folders(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, subfolder: str
) -> None:
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Test")
    assert get_win_folder_from_env_vars(csidl_name).endswith(subfolder)


@pytest.mark.parametrize(
    ("csidl_name", "env_var", "value", "parts"),
    [
        pytest.param(
            "CSIDL_TEMPLATES",
            "APPDATA",
            r"C:\Users\Test\AppData\Roaming",
            ("Microsoft", "Windows", "Templates"),
            id="templates",
        ),
        pytest.param(
            "CSIDL_USER_PROGRAM_FILES", "LOCALAPPDATA", r"C:\Users\Test\AppData\Local", ("Programs",), id="bin"
        ),
    ],
)
def test_get_win_folder_from_env_vars_joined_folder(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, env_var: str, value: str, parts: tuple[str, ...]
) -> None:
    monkeypatch.setenv(env_var, value)
    # match host separators
    assert get_win_folder_from_env_vars(csidl_name) == os.path.join(value, *parts)  # ruff:ignore[os-path-join]


def test_get_win_folder_from_env_vars_programs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", r"C:\Users\Test\AppData\Roaming")
    result = get_win_folder_from_env_vars("CSIDL_PROGRAMS")
    assert result.endswith("Programs")


def test_get_win_folder_from_env_vars_unknown() -> None:
    with pytest.raises(ValueError, match="Unknown CSIDL name"):
        get_win_folder_from_env_vars("CSIDL_BOGUS")


@pytest.mark.parametrize("env", [pytest.param({}, id="unset"), pytest.param({"APPDATA": ""}, id="empty")])
def test_get_win_folder_from_env_vars_unset(mocker: MockerFixture, env: dict[str, str]) -> None:
    mocker.patch.dict(os.environ, env, clear=True)
    with pytest.raises(ValueError, match="Unset environment variable"):
        get_win_folder_from_env_vars("CSIDL_APPDATA")


@pytest.mark.parametrize(
    ("csidl_name", "env_var"),
    [
        pytest.param("CSIDL_PERSONAL", "USERPROFILE", id="documents"),
        pytest.param("CSIDL_PROGRAMS", "APPDATA", id="programs"),
    ],
)
def test_get_win_folder_from_env_vars_empty_base(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, env_var: str
) -> None:
    monkeypatch.setenv(env_var, "")
    with pytest.raises(KeyError, match=env_var):
        get_win_folder_from_env_vars(csidl_name)


@pytest.mark.parametrize(
    ("env", "expected_base"),
    [
        pytest.param(
            {"PROGRAMDATA": r"D:\ProgramData", "ALLUSERSPROFILE": r"E:\ProgramData"},
            r"D:\ProgramData",
            id="programdata-precedes-all-users-profile",
        ),
        pytest.param({"ALLUSERSPROFILE": r"D:\ProgramData"}, r"D:\ProgramData", id="programdata-unset"),
        pytest.param(
            {"PROGRAMDATA": "", "ALLUSERSPROFILE": r"D:\ProgramData"},
            r"D:\ProgramData",
            id="programdata-empty",
        ),
        pytest.param({"PROGRAMDATA": "", "ALLUSERSPROFILE": ""}, r"C:\ProgramData", id="both-empty"),
        pytest.param(
            {"PROGRAMDATA": r"relative\ProgramData", "ALLUSERSPROFILE": r"D:\ProgramData"},
            r"D:\ProgramData",
            id="relative-programdata",
        ),
        pytest.param(
            {"PROGRAMDATA": r"C:ProgramData", "ALLUSERSPROFILE": "relative"},
            r"C:\ProgramData",
            id="both-relative",
        ),
        pytest.param(
            {"PROGRAMDATA": "D:\\Shared\u00a0"},
            "D:\\Shared\u00a0",
            id="trailing-no-break-space",
        ),
    ],
)
def test_get_win_folder_from_env_vars_common_programs(
    mocker: MockerFixture, env: dict[str, str], expected_base: str
) -> None:
    mocker.patch.dict(os.environ, env, clear=True)
    assert get_win_folder_from_env_vars("CSIDL_COMMON_PROGRAMS") == str(
        Path(expected_base, "Microsoft", "Windows", "Start Menu", "Programs")
    )


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param(
            {"PROGRAMDATA": r"D:\ProgramData", "ALLUSERSPROFILE": r"E:\ProgramData"},
            r"D:\ProgramData",
            id="programdata-precedes-all-users-profile",
        ),
        pytest.param({"ALLUSERSPROFILE": r"D:\ProgramData"}, r"D:\ProgramData", id="programdata-unset"),
        pytest.param({}, r"C:\ProgramData", id="both-unset"),
        pytest.param(
            {"PROGRAMDATA": r"relative\ProgramData", "ALLUSERSPROFILE": r"D:\ProgramData"},
            r"D:\ProgramData",
            id="relative-programdata",
        ),
        pytest.param({"ALLUSERSPROFILE": "relative"}, r"C:\ProgramData", id="relative-all-users-profile"),
        pytest.param({"ALLUSERSPROFILE": r"D:ProgramData"}, r"C:\ProgramData", id="drive-relative"),
    ],
)
def test_get_win_folder_from_env_vars_common_appdata(mocker: MockerFixture, env: dict[str, str], expected: str) -> None:
    mocker.patch.dict(os.environ, env, clear=True)
    assert get_win_folder_from_env_vars("CSIDL_COMMON_APPDATA") == expected
    # the shared programs folder sits under the same base
    assert get_win_folder_from_env_vars("CSIDL_COMMON_PROGRAMS") == str(
        Path(expected, "Microsoft", "Windows", "Start Menu", "Programs")
    )


def test_get_win_folder_if_csidl_name_not_env_var_returns_none() -> None:
    assert get_win_folder_if_csidl_name_not_env_var("CSIDL_APPDATA") is None


@pytest.mark.parametrize(("csidl_name", "subfolder"), _USERPROFILE_CSIDL_PARAMS)
def test_get_win_folder_if_csidl_name_not_env_var(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, subfolder: str
) -> None:
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Test")
    result = get_win_folder_if_csidl_name_not_env_var(csidl_name)
    assert result is not None
    assert result.endswith(subfolder)


def test_get_win_folder_if_csidl_name_not_env_var_programs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", r"C:\Users\Test\AppData\Roaming")
    result = get_win_folder_if_csidl_name_not_env_var("CSIDL_PROGRAMS")
    assert result is not None
    assert result.endswith("Programs")


@pytest.fixture
def _non_windows_ctypes(mocker: MockerFixture) -> Iterator[None]:
    if sys.platform == "win32":
        yield
        return
    _setup_ctypes_mocks(mocker, win_dll=mocker.create_autospec(ctypes.CDLL, side_effect=lambda _name: _dll(mocker)))
    yield
    _cleanup_ctypes_mocks()


def _setup_ctypes_mocks(mocker: MockerFixture, *, win_dll: MockType | None = None) -> None:
    # Mock ctypes internals so get_win_folder_via_ctypes can be tested on non-Windows.
    for attr, spec in (("HRESULT", ctypes.c_long), ("WinDLL", ctypes.CDLL)):
        if not hasattr(ctypes, attr):
            setattr(ctypes, attr, mocker.create_autospec(spec))
    if win_dll is not None:
        mocker.patch.object(ctypes, "WinDLL", win_dll)
    mocker.patch("sys.platform", "win32")
    mocker.patch("ctypes.POINTER", return_value=ctypes.c_void_p, autospec=True)


def _dll(mocker: MockerFixture) -> MockType:
    return mocker.MagicMock(  # simplint: ignore[mock-without-spec]  # Windows DLL exports are absent on Unix
        spec=("CLSIDFromString", "CoTaskMemFree", "GetShortPathNameW", "SHGetKnownFolderPath")
    )


def _cleanup_ctypes_mocks() -> None:
    for attr in ("HRESULT", "WinDLL"):
        if isinstance(getattr(ctypes, attr, None), MockType):
            delattr(ctypes, attr)


@pytest.mark.skipif(sys.platform != "win32", reason="real ctypes test only runs on Windows")
@pytest.mark.parametrize("csidl_name", list(_WIN_FOLDERS), ids=list(_WIN_FOLDERS))
def test_get_win_folder_via_ctypes_real(csidl_name: str) -> None:
    importlib.reload(windows)
    # import after module reload
    from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

    result = fresh_fn(csidl_name)
    assert isinstance(result, str)
    assert len(result) > 0


@pytest.mark.skipif(sys.platform != "win32", reason="compares against the folders of an unredirected Windows profile")
@pytest.mark.parametrize(
    ("csidl_name", "base_csidl_name", "parts"),
    [
        pytest.param("CSIDL_TEMPLATES", "CSIDL_APPDATA", ("Microsoft", "Windows", "Templates"), id="templates"),
        pytest.param("CSIDL_USER_PROGRAM_FILES", "CSIDL_LOCAL_APPDATA", ("Programs",), id="bin"),
    ],
)
def test_get_win_folder_via_ctypes_real_matches_default_layout(
    csidl_name: str, base_csidl_name: str, parts: tuple[str, ...]
) -> None:
    importlib.reload(windows)
    # import after module reload
    from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

    # match host separators
    assert fresh_fn(csidl_name) == os.path.join(fresh_fn(base_csidl_name), *parts)  # ruff:ignore[os-path-join]


@pytest.mark.skipif(sys.platform != "win32", reason="compares against the folders of an unredirected Windows profile")
def test_get_win_folder_via_ctypes_real_public_matches_old_lookup() -> None:
    importlib.reload(windows)
    # import after module reload
    from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

    # tox does not pass PUBLIC through, so the old lookup falls back to the home directory's sibling here
    expected = os.path.normpath(os.environ.get("PUBLIC") or str(Path("~").expanduser().parent / "Public"))
    assert fresh_fn("CSIDL_PUBLIC") == expected


@pytest.mark.skipif(sys.platform == "win32", reason="mock-based GUID inspection only runs on non-Windows")
@pytest.mark.parametrize(
    ("csidl_name", "folder_guid"),
    [
        pytest.param("CSIDL_TEMPLATES", "{A63293E8-664E-48DB-A079-DF759E0509F7}", id="templates"),
        pytest.param("CSIDL_PUBLIC", "{DFDF76A2-C82A-4D63-906A-5644AC457385}", id="public"),
        pytest.param("CSIDL_USER_PROGRAM_FILES", "{5CD7AEE2-2219-4A67-B85D-6C9CE15660CB}", id="user_program_files"),
    ],
)
def test_get_win_folder_via_ctypes_queries_known_folder(
    mocker: MockerFixture, csidl_name: str, folder_guid: str
) -> None:
    _setup_ctypes_mocks(mocker)
    dlls = {"ole32": _dll(mocker), "shell32": _dll(mocker)}
    mocker.patch.object(ctypes, "WinDLL", mocker.create_autospec(ctypes.CDLL, side_effect=dlls.__getitem__))
    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)
    mocker.patch("ctypes.wintypes.LPWSTR", return_value=ctypes.c_wchar_p(r"D:\Moved"), autospec=True)

    try:
        importlib.reload(windows)
        # import after module reload
        from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

        result = fresh_fn(csidl_name)
    finally:
        _cleanup_ctypes_mocks()

    assert (result, dlls["ole32"].CLSIDFromString.call_args[0][0]) == (r"D:\Moved", folder_guid)


@pytest.mark.skipif(sys.platform == "win32", reason="mock-based flag inspection only runs on non-Windows")
def test_get_win_folder_via_ctypes_passes_dont_verify_flag(mocker: MockerFixture) -> None:
    _setup_ctypes_mocks(mocker)

    mock_ole32 = _dll(mocker)
    mock_shell32 = _dll(mocker)
    mocker.patch.object(
        ctypes,
        "WinDLL",
        mocker.create_autospec(
            ctypes.CDLL, side_effect=lambda name: {"ole32": mock_ole32, "shell32": mock_shell32}[name]
        ),
    )

    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)

    mocker.patch(
        "ctypes.wintypes.LPWSTR",
        return_value=ctypes.c_wchar_p(r"C:\Users\Test\AppData\Local"),
        autospec=True,
    )

    try:
        importlib.reload(windows)
        # import after module reload
        from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

        result = fresh_fn("CSIDL_LOCAL_APPDATA")
    finally:
        _cleanup_ctypes_mocks()

    assert result == r"C:\Users\Test\AppData\Local"
    mock_shell32.SHGetKnownFolderPath.assert_called_once()
    flags_arg = mock_shell32.SHGetKnownFolderPath.call_args[0][1]
    assert flags_arg == 0x4000


@pytest.mark.usefixtures("_non_windows_ctypes")
def test_get_win_folder_via_ctypes_unknown_csidl() -> None:
    importlib.reload(windows)
    # import after module reload
    from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

    with pytest.raises(ValueError, match="Unknown CSIDL name"):
        fresh_fn("CSIDL_BOGUS")


@pytest.mark.skipif(sys.platform == "win32", reason="mock-based call counting only runs on non-Windows")
def test_get_win_folder_via_ctypes_builds_once(mocker: MockerFixture) -> None:
    # Repeated calls must reuse one resolver so ctypes pointer types are not leaked (issue #501).
    _setup_ctypes_mocks(mocker)

    win_dll = mocker.create_autospec(ctypes.CDLL, side_effect=lambda _name: _dll(mocker))
    mocker.patch.object(ctypes, "WinDLL", win_dll)
    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)
    mocker.patch(
        "ctypes.wintypes.LPWSTR",
        return_value=ctypes.c_wchar_p(r"C:\Users\Test\AppData\Local"),
        autospec=True,
    )

    try:
        importlib.reload(windows)
        # import after module reload
        from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

        for _ in range(5):
            fresh_fn("CSIDL_LOCAL_APPDATA")
    finally:
        _cleanup_ctypes_mocks()

    assert win_dll.call_count == 2  # ole32 and shell32 loaded once total, not once per call


@pytest.mark.skipif(sys.platform == "win32", reason="cannot force NULL from real SHGetKnownFolderPath")
def test_get_win_folder_via_ctypes_null_result(mocker: MockerFixture) -> None:
    _setup_ctypes_mocks(mocker)

    mock_ole32 = _dll(mocker)
    mock_shell32 = _dll(mocker)
    mocker.patch.object(
        ctypes,
        "WinDLL",
        mocker.create_autospec(
            ctypes.CDLL, side_effect=lambda name: {"ole32": mock_ole32, "shell32": mock_shell32}[name]
        ),
    )

    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)

    mocker.patch("ctypes.wintypes.LPWSTR", return_value=ctypes.c_wchar_p(None), autospec=True)

    try:
        importlib.reload(windows)
        # import after module reload
        from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

        with pytest.raises(ValueError, match="SHGetKnownFolderPath returned NULL"):
            fresh_fn("CSIDL_LOCAL_APPDATA")
    finally:
        _cleanup_ctypes_mocks()


@pytest.mark.parametrize(
    "path",
    [pytest.param(None, id="null"), pytest.param(r"C:\Users\Test\AppData\Local", id="populated")],
)
def test_get_win_folder_via_ctypes_frees_path_on_error(mocker: MockerFixture, path: str | None) -> None:
    _setup_ctypes_mocks(mocker)
    error = OSError("SHGetKnownFolderPath failed")
    shell32 = _dll(mocker)
    shell32.SHGetKnownFolderPath.side_effect = error
    dlls = {"ole32": _dll(mocker), "shell32": shell32}
    mocker.patch.object(ctypes, "WinDLL", mocker.create_autospec(ctypes.CDLL, side_effect=dlls.__getitem__))
    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)
    path_ptr = ctypes.c_wchar_p(path)
    mocker.patch("ctypes.wintypes.LPWSTR", return_value=path_ptr, autospec=True)

    try:
        importlib.reload(windows)
        with pytest.raises(OSError, match=r"^SHGetKnownFolderPath failed$"):
            windows.get_win_folder_via_ctypes("CSIDL_LOCAL_APPDATA")
    finally:
        _cleanup_ctypes_mocks()

    dlls["ole32"].CoTaskMemFree.assert_called_once_with(path_ptr)


def _short_name(_long: str, buf: ctypes.Array[ctypes.c_wchar], _size: int) -> int:
    buf.value = r"C:\Users\UKASZ~1\AppData\Local"
    return len(buf.value)


@pytest.mark.skipif(sys.platform == "win32", reason="needs a mocked GetShortPathNameW")
@pytest.mark.parametrize(
    "get_short_path_name",
    [
        pytest.param(_short_name, id="short_name_available"),
        pytest.param(lambda _long, _buf, _size: 2048, id="short_name_exceeds_buffer"),
    ],
)
def test_get_win_folder_via_ctypes_keeps_non_latin1_path(
    mocker: MockerFixture, get_short_path_name: Callable[[str, ctypes.Array[ctypes.c_wchar], int], int]
) -> None:
    _setup_ctypes_mocks(mocker)
    dlls = {"ole32": _dll(mocker), "shell32": _dll(mocker), "kernel32": _dll(mocker)}
    dlls["kernel32"].GetShortPathNameW.side_effect = get_short_path_name
    mocker.patch.object(ctypes, "WinDLL", mocker.create_autospec(ctypes.CDLL, side_effect=dlls.__getitem__))
    mocker.patch("ctypes.byref", side_effect=lambda arg: arg, autospec=True)
    mocker.patch(
        "ctypes.wintypes.LPWSTR",
        return_value=ctypes.c_wchar_p(r"C:\Users\Łukasz\AppData\Local"),
        autospec=True,
    )

    try:
        importlib.reload(windows)
        # import after module reload
        from platformdirs.windows import get_win_folder_via_ctypes as fresh_fn  # ruff:ignore[import-outside-top-level]

        result = fresh_fn("CSIDL_LOCAL_APPDATA")
    finally:
        _cleanup_ctypes_mocks()

    assert result == r"C:\Users\Łukasz\AppData\Local"


def test_get_win_folder_from_registry_unknown() -> None:
    # The lookup table is consulted before the platform guard, so this holds off Windows too.
    with pytest.raises(ValueError, match="Unknown CSIDL name: CSIDL_NOT_A_FOLDER"):
        get_win_folder_from_registry("CSIDL_NOT_A_FOLDER")


_NO_SHELL_FOLDER_VALUE: Final[frozenset[str]] = frozenset({"CSIDL_PUBLIC", "CSIDL_USER_PROGRAM_FILES"})


@pytest.mark.skipif(sys.platform == "win32", reason="on Windows the resolver reads the registry instead of raising")
@pytest.mark.parametrize("csidl_name", sorted(_WIN_FOLDERS.keys() - _NO_SHELL_FOLDER_VALUE))
def test_get_win_folder_from_registry_knows_every_known_folder(csidl_name: str) -> None:
    # Reaching the platform guard proves the name is in the lookup table; a missing one raises ValueError instead.
    with pytest.raises(NotImplementedError):
        get_win_folder_from_registry(csidl_name)


@pytest.mark.parametrize(
    ("csidl_name", "env_var", "value", "expected"),
    [
        pytest.param("CSIDL_PUBLIC", "PUBLIC", r"C:\Users\Public", r"C:\Users\Public", id="public"),
        pytest.param(
            "CSIDL_USER_PROGRAM_FILES",
            "LOCALAPPDATA",
            r"C:\Users\Test\AppData\Local",
            # match host separators
            os.path.join(r"C:\Users\Test\AppData\Local", "Programs"),  # ruff:ignore[os-path-join]
            id="user_program_files",
        ),
    ],
)
def test_get_win_folder_from_registry_falls_back_to_env_vars(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str, env_var: str, value: str, expected: str
) -> None:
    monkeypatch.setenv(env_var, value)
    assert get_win_folder_from_registry(csidl_name) == expected


@pytest.mark.skipif(sys.platform != "win32", reason="reads the live registry")
@pytest.mark.parametrize("csidl_name", sorted(_WIN_FOLDERS))
def test_get_win_folder_from_registry_real(csidl_name: str) -> None:
    assert Path(get_win_folder_from_registry(csidl_name)).is_absolute()


@pytest.mark.parametrize("csidl_name", sorted(_WIN_FOLDERS))
def test_get_win_folder_from_env_vars_knows_every_known_folder(
    monkeypatch: pytest.MonkeyPatch, csidl_name: str
) -> None:
    # Every folder the ctypes resolver finds must also be reachable without it; desktop was missing from both
    # fallbacks, so user_desktop_dir raised ValueError on a Windows build without ctypes.
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Test")
    monkeypatch.setenv("APPDATA", r"C:\Users\Test\AppData\Roaming")
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\Test\AppData\Local")
    monkeypatch.setenv("ALLUSERSPROFILE", r"C:\ProgramData")
    monkeypatch.setenv("PUBLIC", r"C:\Users\Public")
    assert get_win_folder_from_env_vars(csidl_name).startswith("C:")


@pytest.mark.usefixtures("_non_windows_ctypes")
def test_pick_get_win_folder_ctypes() -> None:
    importlib.reload(windows)
    # test platform selection
    assert windows._pick_get_win_folder() is windows.get_win_folder_via_ctypes  # ruff:ignore[private-member-access]


def test_pick_get_win_folder_without_ctypes_or_winreg(mocker: MockerFixture) -> None:
    mocker.patch.dict(sys.modules, {"ctypes": None, "winreg": None})
    # test platform selection
    assert windows._pick_get_win_folder() is windows.get_win_folder_from_env_vars  # ruff:ignore[private-member-access]


@pytest.mark.parametrize(
    ("csidl_name", "env_suffix"),
    [
        pytest.param("CSIDL_APPDATA", "APPDATA", id="appdata"),
        pytest.param("CSIDL_LOCAL_APPDATA", "LOCAL_APPDATA", id="local_appdata"),
        pytest.param("CSIDL_COMMON_APPDATA", "COMMON_APPDATA", id="common_appdata"),
        pytest.param("CSIDL_PERSONAL", "PERSONAL", id="personal"),
        pytest.param("CSIDL_DOWNLOADS", "DOWNLOADS", id="downloads"),
        pytest.param("CSIDL_MYPICTURES", "MYPICTURES", id="mypictures"),
        pytest.param("CSIDL_MYVIDEO", "MYVIDEO", id="myvideo"),
        pytest.param("CSIDL_MYMUSIC", "MYMUSIC", id="mymusic"),
        pytest.param("CSIDL_DESKTOPDIRECTORY", "DESKTOPDIRECTORY", id="desktop"),
        pytest.param("CSIDL_PROGRAMS", "PROGRAMS", id="programs"),
        pytest.param("CSIDL_TEMPLATES", "TEMPLATES", id="templates"),
        pytest.param("CSIDL_PUBLIC", "PUBLIC", id="public"),
        pytest.param("CSIDL_USER_PROGRAM_FILES", "USER_PROGRAM_FILES", id="user_program_files"),
    ],
)
def test_get_win_folder_override(monkeypatch: pytest.MonkeyPatch, csidl_name: str, env_suffix: str) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda _csidl: _WIN_FOLDERS[_csidl])
    override_path = r"X:\custom\override"
    monkeypatch.setenv(f"WIN_PD_OVERRIDE_{env_suffix}", override_path)
    assert get_win_folder(csidl_name) == override_path


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("   ", id="whitespace_only"),
        pytest.param("appdata", id="relative"),
        pytest.param(r"..\shared", id="parent_relative"),
        pytest.param(r".\D:\appdata", id="drive_after_dot"),
        pytest.param("D:", id="drive_only"),
        pytest.param(r"\\?\D:", id="extended_drive_only"),
        pytest.param(r"\\?\D:relative", id="extended_drive_relative"),
        pytest.param("//?/D:", id="extended_drive_only_forward_slashes"),
        pytest.param(r"\\.\D:", id="device_drive_only"),
        pytest.param(r"D:appdata", id="drive_relative"),
        pytest.param(r"\shared", id="rooted_without_drive"),
        pytest.param(r"\\server\.", id="unc_dot_share"),
        pytest.param(r"\\server\..", id="unc_parent_share"),
        pytest.param(r"\\server\.\appdata", id="unc_dot_share_with_folder"),
        pytest.param(r"//server/.", id="unc_forward_slash_dot_share"),
        pytest.param(r"\\?\UNC\.\share", id="extended_unc_dot_server"),
        pytest.param(r"\\?\UNC\..\share", id="extended_unc_parent_server"),
        pytest.param(r"\\?\UNC\server\.", id="extended_unc_dot_share"),
        pytest.param(r"\\server", id="unc_without_share"),
        pytest.param("\\\\server\\", id="unc_empty_share"),
        pytest.param(r"\\server\\appdata", id="unc_empty_share_with_folder"),
        pytest.param("//server/", id="unc_forward_slash_empty_share"),
        pytest.param(r"\\?\UNC\server", id="extended_unc_without_share"),
        pytest.param("\\\\?\\UNC\\server\\", id="extended_unc_empty_share"),
        pytest.param(r"\\?\UNC", id="extended_unc_without_server"),
        pytest.param(r"\\.\UNC", id="device_unc_without_server"),
        pytest.param(r"\\.\UNC\server", id="device_unc_without_share"),
        pytest.param("\\\\.\\UNC\\server\\", id="device_unc_empty_share"),
        pytest.param("\\\\?\\UNC\\", id="extended_unc_empty_server"),
        pytest.param("\\\\.\\UNC\\", id="device_unc_empty_server"),
        pytest.param(r"\\.\UNC\server\share\..", id="device_unc_parent_of_share"),
        pytest.param(r"\\.\UNC\server\.", id="device_unc_dot_share"),
        pytest.param(r"\\.\UNC\..\share", id="device_unc_parent_server"),
    ],
)
def test_get_win_folder_override_ignored(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", value)
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == _WIN_FOLDERS["CSIDL_LOCAL_APPDATA"]


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(r"X:\appdata", id="drive_backslash"),
        pytest.param("X:/appdata", id="drive_slash"),
        pytest.param(r"\\?\Volume{01234567-89ab-cdef-0123-456789abcdef}\data", id="device_volume"),
        pytest.param(r"\\server\share", id="unc_share"),
        pytest.param(r"\\server\share\appdata", id="unc_share_folder"),
        pytest.param("//server/share", id="unc_forward_slashes"),
        pytest.param(r"\\?\C:\appdata", id="extended_drive"),
        pytest.param("\\\\?\\D:\\", id="extended_drive_root"),
        pytest.param("//?/D:/", id="extended_drive_root_forward_slashes"),
        pytest.param("\\\\.\\D:\\", id="device_drive_root"),
        pytest.param(r"\\?\UNC\server\share", id="extended_unc_share"),
        pytest.param(r"\\?\unc\server\share", id="extended_unc_lowercase_share"),
        pytest.param(r"\\.\UNC\server\share", id="device_unc_share"),
        pytest.param(r"\\.\UNC\server\share\appdata", id="device_unc_share_folder"),
        pytest.param(r"\\.\UNC\server\\appdata", id="device_unc_repeated_share_separator"),
        pytest.param(r"\\.\UNC\\server\appdata", id="device_unc_repeated_server_separator"),
        pytest.param("//./unc/server/share", id="device_unc_lowercase_forward_slashes"),
    ],
)
def test_get_win_folder_override_absolute(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", value)
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == value


def test_extended_unc_share_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    override = r"\\?\UNC\server\share\.."
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", override)
    # Windows Python 3.11 removes the share when normalizing its parent.
    expected = {r"\\?\UNC\server": _WIN_FOLDERS["CSIDL_LOCAL_APPDATA"], r"\\?\UNC\server\share": override}
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == expected[ntpath.normpath(override).rstrip("\\")]


def test_get_win_folder_override_not_set_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    monkeypatch.delenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", raising=False)
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == _WIN_FOLDERS["CSIDL_LOCAL_APPDATA"]


@pytest.mark.parametrize(
    "whitespace",
    [
        pytest.param(" ", id="space"),
        pytest.param("\t", id="tab"),
        pytest.param("\n", id="line-feed"),
        pytest.param("\r", id="carriage-return"),
        pytest.param("\v", id="vertical-tab"),
        pytest.param("\f", id="form-feed"),
    ],
)
def test_get_win_folder_override_strips_whitespace(monkeypatch: pytest.MonkeyPatch, whitespace: str) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", f"{whitespace}X:\\custom{whitespace}")
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == r"X:\custom"


_UNICODE_WHITESPACE_PARAMS: Final[list[pytest.ParameterSet]] = [
    pytest.param("\u0085", id="next-line"),
    pytest.param("\u00a0", id="no-break-space"),
    pytest.param("\u2003", id="em-space"),
    pytest.param("\u202f", id="narrow-no-break-space"),
]


@pytest.mark.parametrize("whitespace", _UNICODE_WHITESPACE_PARAMS)
def test_get_win_folder_override_preserves_trailing_unicode_whitespace(
    monkeypatch: pytest.MonkeyPatch, whitespace: str
) -> None:
    path = f"X:\\custom{whitespace}"
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", path)
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == path


@pytest.mark.parametrize("whitespace", _UNICODE_WHITESPACE_PARAMS)
def test_get_win_folder_override_strips_leading_unicode_whitespace(
    monkeypatch: pytest.MonkeyPatch, whitespace: str
) -> None:
    monkeypatch.setattr("platformdirs.windows._RESOLVE_WIN_FOLDER", lambda csidl: _WIN_FOLDERS[csidl])
    monkeypatch.setenv("WIN_PD_OVERRIDE_LOCAL_APPDATA", f"{whitespace}X:\\custom")
    assert get_win_folder("CSIDL_LOCAL_APPDATA") == r"X:\custom"


def test_windows_iter_runtime_dirs_no_duplicate() -> None:
    # site_runtime_dir is defined as user_runtime_dir.
    expected = os.path.join(_LOCAL, "Temp", "bar", "foo")  # ruff:ignore[os-path-join]
    assert list(Windows(appname="foo", appauthor="bar").iter_runtime_dirs()) == [expected]
