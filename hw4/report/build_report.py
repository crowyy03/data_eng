import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def main() -> None:
    body = (ROOT / "report_body.html").read_text(encoding="utf-8")
    body = re.sub(r"\{\{img:([^|]+)\|([^}]+)\}\}",
                  lambda m: f'<figure><img src="img/{m.group(1)}.png"><figcaption>{m.group(2)}</figcaption></figure>', body)
    out = ROOT / "report.html"
    out.write_text(body, encoding="utf-8")
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={ROOT / 'report.pdf'}", out.as_uri()], check=True, capture_output=True)
    print(f"written {ROOT / 'report.pdf'}")


if __name__ == "__main__":
    main()
