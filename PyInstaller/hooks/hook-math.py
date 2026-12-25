#-----------------------------------------------------------------------------
# Copyright (c) 2025, PyInstaller Development Team.
#
# Distributed under the terms of the GNU General Public License (version 2
# or later) with exception for distributing the bootloader.
#
# The full license is in the file COPYING.txt, distributed with this software.
#
# SPDX-License-Identifier: (GPL-2.0-or-later WITH Bootloader-exception)
#-----------------------------------------------------------------------------

from PyInstaller.compat import is_py315, is_py316

hiddenimports = []

# Starting with python 3.15.0a2, the stdlib `math` extension depends on `_math_integer` extension (PEP-791).
# See: https://github.com/python/cpython/commit/dcf3cc5796693ba3c3d1ddb8659849635e4fa373
#
# In python 3.16.0a3, this extension was renamed to math.integer.
# See: https://github.com/python/cpython/commit/0385cbcaf87101bd625d94988a27d831a149bd3a
if is_py316:
    hiddenimports = ['math.integer']
elif is_py315:
    hiddenimports = ['_math_integer']
