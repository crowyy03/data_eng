from pathlib import Path

from weasyprint import CSS, HTML

ROOT = Path(__file__).resolve().parent


def main() -> None:
    for homework in ("hw6", "hw7"):
        body = ROOT.parent / homework / "report" / "report.html"
        out = body.with_suffix(".pdf")
        HTML(filename=str(body)).write_pdf(out, stylesheets=[CSS(filename=str(ROOT / "style.css"))])
        print(out.relative_to(ROOT.parent))


if __name__ == "__main__":
    main()
