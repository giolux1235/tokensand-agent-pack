"""Build the standalone v2 download from the exact native adapters' transport."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parents[1]
transport = (source / "pytest-checks/tokensand_pytest/reporter.py").read_text()
cli = (Path(__file__).with_name("cli.py")).read_text()
destination = Path(sys.argv[1]) if len(sys.argv) == 2 else source / "tokensand_repo_checks-v2.py"
destination.write_text(transport + "\n\n" + cli)
destination.chmod(0o644)
print(destination)
