import hashlib
import subprocess
from pathlib import Path

def compile_lualatex(directory: Path, main_file: str) -> tuple[str, str]:
    """Compiles a tailored copy of a lualatex template folder (fonts, class files, and all)."""
    result=subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", main_file], cwd=directory, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError(result.stdout[-2000:] + result.stderr[-2000:])
    pdf=directory/Path(main_file).with_suffix(".pdf")
    return str(pdf), hashlib.sha256(pdf.read_bytes()).hexdigest()
