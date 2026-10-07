"""Local benchmark server. Requires the complete backend checkout and installed deps."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bench.model_guard import install
install()  # Before any backend imports or clients are created.
if os.environ.get('NEWSNERD_AGENTIC') == '1':
    import user_search_apis
    import translation_guard
    translation_guard.install(user_search_apis)
import main
import uvicorn
uvicorn.run(main.app, host='127.0.0.1', port=int(sys.argv[1]))
