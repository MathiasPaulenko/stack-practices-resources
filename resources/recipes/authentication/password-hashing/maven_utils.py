import os
import shutil
from pathlib import Path


def maven_binary() -> str:
    configured = os.environ.get("MAVEN_CMD", "mvn")
    if Path(configured).name == configured:
        resolved = shutil.which(configured)
        if resolved:
            return resolved
        return configured
    return str(Path(configured).resolve())
