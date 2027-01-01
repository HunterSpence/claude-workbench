"""Import this first in a test that runs the save scripts: a test must never know which session runs it. A test that inherits
CLAUDE_CODE_SESSION_ID reads that session's transcript, claims its compaction flag and writes rows under its name."""
import os

os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
os.environ.pop("SAVE_SAID", None)   # the typed-message list is off unless a test switches it on
