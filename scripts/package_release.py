"""Create a source archive from HEAD without copying the working tree."""
import hashlib
from pathlib import Path
import subprocess
import tarfile

root = Path(__file__).resolve().parents[1]
sha = subprocess.check_output(["git", "rev-parse", "--short=12", "HEAD"], cwd=root, text=True).strip()
name = f"nexus-os-1.10.0-{sha}"
target = root / "dist" / (name + ".tar.gz")
target.parent.mkdir(exist_ok=True)
subprocess.run(["git", "archive", "--format=tar.gz", "--prefix=" + name + "/",
                "-o", str(target), "HEAD"], cwd=root, check=True)
with tarfile.open(target) as archive:
    for entry in archive:
        path = Path(entry.name)
        if (entry.issym() or entry.islnk() or ".nexus-beta" in path.parts
                or "private-backups" in path.parts or path.name == "invite.txt"
                or path.suffix in {".db", ".sqlite", ".sqlite3", ".log", ".pem"}
                or (path.name.startswith(".env") and path.name != ".env.example")):
            target.unlink()
            raise ValueError(f"Unexpected file in package: {path}")
digest = hashlib.sha256(target.read_bytes()).hexdigest()
target.with_suffix(".gz.sha256").write_text(f"{digest}  {target.name}\n")
print(target)
