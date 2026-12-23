"""Create starter website projects safely on the local machine."""
from pathlib import Path
import re


def create_website(name: str, destination: str, template: str = "html") -> Path:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-_")
    if not slug:
        raise ValueError("نام پروژه معتبر نیست")
    root = Path(destination).expanduser().resolve() / slug
    root.mkdir(parents=True, exist_ok=False)
    if template == "php":
        (root / "index.php").write_text("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>My Website</title><link rel="stylesheet" href="style.css"></head>
<body><main><h1>Welcome to your new website</h1><p>Created with ServerEtcher.</p></main></body></html>
""", encoding="utf-8")
    else:
        (root / "index.html").write_text("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>My Website</title><link rel="stylesheet" href="style.css"></head>
<body><main><h1>Welcome to your new website</h1><p>Created with ServerEtcher.</p></main></body></html>
""", encoding="utf-8")
    (root / "style.css").write_text("""*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b1020;color:#eef2ff;font:16px system-ui}main{max-width:760px;padding:48px;border:1px solid #293653;border-radius:24px;background:#121c30}h1{color:#49d9d0}
""", encoding="utf-8")
    (root / "README.md").write_text(f"# {slug}\n\nCreated by ServerEtcher.\n", encoding="utf-8")
    return root
