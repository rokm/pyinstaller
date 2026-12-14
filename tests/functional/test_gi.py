#-----------------------------------------------------------------------------
# Copyright (c) 2005-2023, PyInstaller Development Team.
#
# Distributed under the terms of the GNU General Public License (version 2
# or later) with exception for distributing the bootloader.
#
# The full license is in the file COPYING.txt, distributed with this software.
#
# SPDX-License-Identifier: (GPL-2.0-or-later WITH Bootloader-exception)
#-----------------------------------------------------------------------------
"""
Functional tests for PyGObject.
"""

import pytest

from PyInstaller.utils.tests import importorskip, parametrize
from PyInstaller.utils.hooks.gi import GiModuleInfo

# Names of all "gi.repository" packages provided by PyGObject  to be tested below, typically corresponding to
# those packages hooked by PyInstaller.
_gi_repositories = [
    ('Gst', '1.0'),
    ('GLib', '2.0'),
    ('GModule', '2.0'),
    ('GObject', '2.0'),
    ('GdkPixbuf', '2.0'),
    ('Gio', '2.0'),
    ('Clutter', '1.0'),
    ('GtkClutter', '1.0'),
    ('Champlain', '0.12'),
    ('GtkChamplain', '0.12'),
]


# Test the usability of "gi.repository" packages provided by PyGObject.
@importorskip('gi.repository')
@parametrize(
    ('name', 'version'),
    [pytest.param(name, version) for name, version in _gi_repositories],
    ids=[f"{name}-{version}" for name, version in _gi_repositories],  # Ensure human-readable test parameter names.
)
def test_gi_repository(pyi_builder, name, version, monkeypatch):
    """
    Test the importability of the `gi.repository` submodule with the passed name installed with PyGObject. For example,
    `GLib`, corresponds to the `gi.repository.GLib` submodule. Version '1.0' are for PyGObject >=1.0,
    '2.0' for PyGObject >= 2.0. Some other libraries have strange version (e.g., Champlain).
    """

    module_info = GiModuleInfo(name, version)
    if not module_info.available:
        pytest.skip(f'{name}-{version} is not available.')

    # Patch Analysis to set module version via hooksconfig
    import PyInstaller.building.build_main

    class _Analysis(PyInstaller.building.build_main.Analysis):
        def __init__(self, *args, **kwargs):
            kwargs['hooksconfig'] = {
                "gi": {
                    "module-versions": {
                        name: version,
                    },
                },
            }
            super().__init__(*args, **kwargs)

    monkeypatch.setattr('PyInstaller.building.build_main.Analysis', _Analysis)

    # Test the importability of this subpackage.
    pyi_builder.test_source(
        f"""
        import sys
        import pathlib

        import gi

        # Check that package/namespace can be imported
        print("Importing module...", file=sys.stderr)
        gi.require_version('{name}', '{version}')
        from gi.repository import {name}
        print(f"  Imported: {{{name}}}", file=sys.stderr)

        # Check that the typelib is, in fact, loaded from the frozen application (instead of falling back to the copy
        # that is installed on the system).
        print("Checking that module's typelib is loaded from frozen application...", file=sys.stderr)
        repo = gi.Repository.get_default()
        typelib_path = repo.get_typelib_path('{name}')
        print(f"  Typelib path: {{typelib_path}}", file=sys.stderr)

        typelib_path = pathlib.Path(typelib_path).resolve()
        application_path = pathlib.Path(sys._MEIPASS).resolve()
        if application_path not in typelib_path.parents:
            raise ValueError(f"Typelib {{str(typelib_path)!r}} is not loaded from frozen application's directory!")

        # Similarly, ensure that all gi.repository sub-modules that are now registered in sys.modules (i.e., were loaded
        # during the above import of the target module) are also loaded from the frozen application. This aims to catch
        # implicit dependencies that were missed during collection, and are therefore loaded from the system.
        print("Checking all loaded gi.repository sub-modules...", file=sys.stderr)
        for module_name, module in sys.modules.items():
            if not module_name.startswith('gi.repository.'):
                continue
            module_path = module.__path__[0]
            module_path = pathlib.Path(module_path).resolve()
            print(f"  Module: {{module_name!r}}, path: {{module_path!r}}", file=sys.stderr)

            if application_path not in module_path.parents:
                raise ValueError(f"Typelib {{str(module_path)!r}} is not loaded from frozen application's directory!")
        """
    )


# A scan with no existing registry cache must find bundled plugins without adding the bundle root to the search path.
def test_gi_gst_plugin_path(pyi_builder):
    module_info = GiModuleInfo('Gst', '1.0')
    if not module_info.available:
        pytest.skip('Gst-1.0 is not available.')

    pyi_builder.test_source(
        """
        import os
        import pathlib
        import sys
        import tempfile

        # Clear any versioned plugin path overrides inherited from the environment.
        os.environ.pop('GST_PLUGIN_PATH_1_0', None)
        os.environ.pop('GST_PLUGIN_SYSTEM_PATH_1_0', None)

        plugin_dir = pathlib.Path(sys._MEIPASS, 'gst_plugins').resolve()
        assert pathlib.Path(os.environ['GST_PLUGIN_PATH']).resolve() == plugin_dir

        with tempfile.TemporaryDirectory() as tempdir:
            registry = os.path.join(tempdir, 'registry.bin')
            os.environ['GST_REGISTRY'] = registry
            os.environ['GST_REGISTRY_1_0'] = registry

            import gi
            gi.require_version('Gst', '1.0')
            from gi.repository import Gst
            Gst.init(None)
            plugin = Gst.Registry.get().find_plugin('coreelements')
            assert plugin is not None
            assert pathlib.Path(plugin.get_filename()).resolve().parent == plugin_dir
        """
    )


@pytest.mark.win32
def test_gi_spelling_winspell(pyi_builder, monkeypatch, tmp_path):
    import os
    import pathlib
    import shutil

    module_info = GiModuleInfo('Spelling', '1')
    if not module_info.available:
        pytest.skip('Spelling-1 is not available.')

    libdir = pathlib.Path(module_info.get_libdir())
    provider = pathlib.Path('lib', 'enchant-2', 'enchant_winspell.dll')
    if not (libdir.parent / provider).is_file():
        pytest.skip("Requires the Enchant WinSpell provider")

    # An Enchant DLL earlier on PATH should not divert collection away from libspelling's own installation.
    other_bin = tmp_path / 'other-bin'
    other_bin.mkdir()
    shutil.copy2(libdir / 'libenchant-2-2.dll', other_bin)
    monkeypatch.setenv('PATH', str(other_bin), prepend=os.pathsep)

    pyi_builder.test_source(
        """
        import ctypes
        import pathlib
        import sys
        from ctypes import wintypes

        import gi
        gi.require_version('Spelling', '1')
        from gi.repository import Spelling
        Spelling.Provider.get_default().list_languages()

        # Query the already-loaded provider by its full path; the host installation may also contain WinSpell.
        expected = pathlib.Path(sys._MEIPASS, 'lib', 'enchant-2', 'enchant_winspell.dll')
        get_module_handle = ctypes.windll.kernel32.GetModuleHandleW
        get_module_handle.argtypes = [wintypes.LPCWSTR]
        get_module_handle.restype = wintypes.HMODULE
        assert get_module_handle(str(expected)), expected
        """
    )
