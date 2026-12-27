import os

CORE_USER_CONTEXT = (
    "User: Mithun. Status: 4th-semester B.Tech Computer Science and Engineering student. "
    "Current Focus Topics: Operating Systems, Computer Architecture. "
    "Critical Objective: Delivering the JARVIS Capstone project by July 6."
)

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Where Jarvis keeps its files. The tests point both at a temporary folder.
DATA_DIR = os.environ.get("JARVIS_DATA_DIR") or os.path.join(_PROJECT_ROOT, "data")
LOGS_DIR = os.environ.get("JARVIS_LOGS_DIR") or os.path.join(_PROJECT_ROOT, "logs")
