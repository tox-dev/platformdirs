"""Main entry point."""

from __future__ import annotations

__lazy_modules__ = ["argparse", "json", "platformdirs"]

import argparse
import json

from platformdirs import PlatformDirs, __version__

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Final

    from platformdirs.api import PlatformDirsABC

PROPS: Final[tuple[str, ...]] = (
    "user_data_dir",
    "user_config_dir",
    "user_cache_dir",
    "user_state_dir",
    "user_log_dir",
    "user_documents_dir",
    "user_downloads_dir",
    "user_pictures_dir",
    "user_videos_dir",
    "user_music_dir",
    "user_desktop_dir",
    "user_projects_dir",
    "user_publicshare_dir",
    "user_templates_dir",
    "user_fonts_dir",
    "user_preference_dir",
    "user_bin_dir",
    "site_bin_dir",
    "user_applications_dir",
    "user_runtime_dir",
    "site_data_dir",
    "site_config_dir",
    "site_cache_dir",
    "site_state_dir",
    "site_log_dir",
    "site_applications_dir",
    "site_runtime_dir",
)


def main(*, output_json: bool = False) -> None:
    app_name = "MyApp"
    app_author = "MyCompany"
    profiles = (
        ("with optional 'version'", PlatformDirs(app_name, app_author, version="1.0")),
        ("without optional 'version'", PlatformDirs(app_name, app_author)),
        ("without optional 'appauthor'", PlatformDirs(app_name)),
        ("with disabled 'appauthor'", PlatformDirs(app_name, appauthor=False)),
    )

    if output_json:
        report = {
            "version": __version__,
            "profiles": [
                {"name": name, "directories": {prop: _dir_or_error(dirs, prop) for prop in PROPS}}
                for name, dirs in profiles
            ],
        }
        print(json.dumps(report, indent=2))  # ruff:ignore[print]  # CLI output
        return

    print(f"-- platformdirs {__version__} --")  # ruff:ignore[print]  # CLI output
    for index, (name, dirs) in enumerate(profiles):
        prefix = "\n" if index else ""
        print(f"{prefix}-- app dirs ({name})")  # ruff:ignore[print]  # CLI output
        _print_dirs(dirs)


def _print_dirs(dirs: PlatformDirsABC) -> None:
    for prop in PROPS:
        print(f"{prop}: {_dir_or_error(dirs, prop)}")  # ruff:ignore[print]  # CLI output


def _dir_or_error(dirs: PlatformDirsABC, prop: str) -> str:
    # A missing home or an unusable runtime directory should not stop the diagnostic report.
    try:
        return getattr(dirs, prop)
    except (OSError, RuntimeError) as error:
        return str(error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Show the directories platformdirs resolves for an example application."
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    main(output_json=parser.parse_args().json)
