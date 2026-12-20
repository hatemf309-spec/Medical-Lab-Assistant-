import uvicorn
from tests.conftest import FakeClient
import backend.agent as agent
agent._client_for = lambda *a, **k: FakeClient(text="**ESR** shows how fast red cells settle.\n- non-specific\n- needs clinician interpretation")
import os; os.environ["GEMINI_API_KEY"]="stub"
from backend.main import app
uvicorn.run(app, port=8103, log_level="warning")
