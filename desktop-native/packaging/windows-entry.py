"""Start the embedded app with its own platform plugins."""

import os
import runpy

# Python and Qt use the universal CRT's private environment snapshot.
# SetEnvironmentVariableW alone cannot remove foreign Qt settings there.
for key in ("QT_QPA_PLATFORM", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
    os.environ.pop(key, None)
    os.unsetenv(key)

runpy.run_module("realm", run_name="__main__", alter_sys=True)
