#!/usr/bin/env python3
"""Reset asynchronous shell SIGINT inheritance before exec (rosbag clean close)."""
import os
import signal
import sys
signal.signal(signal.SIGINT,signal.SIG_DFL)
signal.signal(signal.SIGTERM,signal.SIG_DFL)
os.execvp(sys.argv[1],sys.argv[1:])
