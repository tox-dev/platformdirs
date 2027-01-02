from __future__ import annotations

import errno
import os
import sys
from subprocess import check_output  # ruff:ignore[suspicious-subprocess-import]  # CLI subprocess test
from typing import TYPE_CHECKING, Final

import pytest

from platformdirs import __version__
from platformdirs.__main__ import PROPS, main
from platformdirs.unix import Unix

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture


def test_props_same_as_test(props: tuple[str, ...]) -> None:
    assert props == PROPS


def test_run_as_module() -> None:
    out = check_output([sys.executable, "-m", "platformdirs"], text=True)

    assert out.startswith(f"-- platformdirs {__version__} --")
    for prop in PROPS:
        assert prop in out


@pytest.mark.parametrize(
    ("io_encoding", "shown"),
    [
        pytest.param("cp1252", "\\u0418\\u0432\\u0430\\u043d", id="strict-escaped"),
        pytest.param("cp1252:replace", "????", id="chosen-handler-kept"),
    ],
)
def test_run_as_module_reports_folder_names_the_output_encoding_lacks(
    tmp_path: Path, io_encoding: str, shown: str
) -> None:
    # A report redirected to a file on Windows uses the ANSI code page, which holds only some folder names.
    folder: Final[str] = str(tmp_path / "\u0418\u0432\u0430\u043d")
    env: Final[dict[str, str]] = {
        **os.environ,
        "PYTHONIOENCODING": io_encoding,
        "WIN_PD_OVERRIDE_LOCAL_APPDATA": folder,
        "XDG_DATA_HOME": folder,
    }

    out: Final[str] = check_output([sys.executable, "-m", "platformdirs"], env=env).decode("cp1252")

    assert f"{os.sep}{shown}{os.sep}" in out
    assert out.splitlines()[-1].startswith("site_runtime_dir: ")


@pytest.mark.usefixtures("_unknown_home", "_clear_xdg_env")
def test_run_prints_missing_home_and_continues(
    mocker: MockerFixture, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    mocker.patch("platformdirs.__main__.PlatformDirs", Unix)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    main()
    output: Final[str] = capsys.readouterr().out
    assert output.count("user_data_dir: could not determine the home directory") == 4
    assert output.count("site_data_dir: /usr/local/share/MyApp") == 4


def test_run_prints_permission_error_and_continues(
    mocker: MockerFixture, runtime_temp_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mocker.patch("platformdirs.__main__.PlatformDirs", Unix)
    owner: Final[int] = runtime_temp_dir.stat().st_uid
    (runtime_temp_dir / f"runtime-{owner + 1}").mkdir()
    mocker.patch("platformdirs.unix.geteuid", return_value=owner + 1, autospec=True)
    mocker.patch("platformdirs._runtime.geteuid", return_value=owner + 1, autospec=True)
    main()
    error: Final[str] = (
        f"runtime directory {runtime_temp_dir}/runtime-{owner + 1} is owned by uid {owner}, not {owner + 1}"
    )
    # every report section continues past the failing property
    assert capsys.readouterr().out.splitlines().count(f"user_runtime_dir: {error}; set XDG_RUNTIME_DIR instead") == 4


@pytest.mark.skipif(sys.platform == "win32", reason="XDG runtime paths are POSIX paths")
@pytest.mark.usefixtures("runtime_temp_dir", "_clear_xdg_env")
def test_run_prints_missing_temp_dir_and_continues(mocker: MockerFixture, capsys: pytest.CaptureFixture[str]) -> None:
    mocker.patch("platformdirs.__main__.PlatformDirs", Unix)
    error: Final[FileNotFoundError] = FileNotFoundError(
        errno.ENOENT, "No usable temporary directory found in ['/tmp', '/var/tmp', '/usr/tmp', '/']"
    )
    mocker.patch("platformdirs.unix.gettempdir", autospec=True, side_effect=error)
    main()
    output: Final[str] = capsys.readouterr().out
    assert output.splitlines().count(f"user_runtime_dir: {error}") == 4
    assert output.count("site_data_dir: /usr/local/share/MyApp") == 4
