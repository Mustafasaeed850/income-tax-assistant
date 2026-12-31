"""The online version, for a free host such as Streamlit Community Cloud. It never uses an online model, so it needs no key and costs nothing.

Try it on this computer:  streamlit run online/streamlit_app.py --server.address localhost
"""
import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))
os.chdir(root)
os.environ["TAX_APP_ONLINE"] = "1"
runpy.run_path(str(root / "app.py"), run_name="__main__")
