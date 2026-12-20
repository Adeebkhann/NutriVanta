"""The existing suite pins the fixed patterns of the dietitian's chat, so it runs with the model router switched off. The router,
its tools and its safety rules are tested in test_orchestrator.py with a scripted provider and `conversational=True`."""
import os

os.environ.setdefault("NUTRIVANTA_ORCHESTRATOR", "0")
