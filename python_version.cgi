#!/usr/bin/python3

import sys
import platform
import sysconfig

print("Content-Type: text/plain")
print()

print("Python:", sys.version)
print("Executable:", sys.executable)
print("Platform:", platform.platform())
print("Architecture:", platform.machine())
print("Libc:", platform.libc_ver())
print("Python build platform:", sysconfig.get_platform())
print("Base prefix:", sys.base_prefix)
