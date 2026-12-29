"""One temporary database / upload folder / recycle bin shared by all tests in a run.

Must set the environment BEFORE `app.main` is imported by any test module.
"""
import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="odai_test_")
os.environ["ADMIN_PASSWORD"] = "test-only-password"
os.environ["SECRET_KEY"] = "test-only-secret-key"
os.environ["OD_SCHEDULER"] = "off"
os.environ["OD_AI_WORKER"] = "off"   # tests drive the AI queue themselves
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_TMP, "t.db").replace("\\", "/")
os.environ["UPLOAD_DIR"] = os.path.join(_TMP, "uploads")
os.environ["RECYCLE_BIN_DIR"] = os.path.join(_TMP, "database", "recycle_bin")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
