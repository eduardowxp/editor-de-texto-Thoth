"""Usa o ambiente ativo ou o ambiente local do Sílica."""
import os
import sys
from pathlib import Path
from importlib.util import find_spec


def iniciar():
    if find_spec("PySide6") and find_spec("silica3"):
        return
    pasta = Path(__file__).resolve().parent
    silica = Path(os.environ.get("SILICA_HOME", pasta.parent / "estetica1" / "silica-3.0"))
    ambiente = pasta / ".venv"
    if not (ambiente / "bin" / "python").is_file():
        ambiente = silica / ".venv"
    if ambiente.is_dir():
        python = ambiente / "bin" / "python"
        if python.is_file() and Path(sys.prefix).resolve() != ambiente.resolve():
            os.execv(python, [str(python), *sys.argv])
    sys.exit("Instale o Sílica 3.0 no ambiente do Thoth. Consulte README.md.")
