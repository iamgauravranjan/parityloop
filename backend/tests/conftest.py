"""Test setup: a throwaway work folder and the offline fake AI, set before app modules load."""

import os
import tempfile

os.environ['PARITYLOOP_WORK_DIR'] = tempfile.mkdtemp(prefix='parityloop-test-')
os.environ['PARITYLOOP_AI'] = 'fake'
