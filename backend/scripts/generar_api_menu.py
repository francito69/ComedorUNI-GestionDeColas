import pathlib
import re
import shutil
import subprocess


ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = "backend.src.modules.oferta.menu.adaptadores.generado"


def main():
    cli = ["npx.cmd" if shutil.which("npx.cmd") else "npx", "--yes",
           "@openapitools/openapi-generator-cli@2.42.2"]
    subprocess.run(cli + ["validate", "-i", "docs/api/openapi.yaml"], cwd=ROOT, check=True)
    subprocess.run(cli + ["generate", "-i", "docs/api/openapi.yaml", "-g", "python-fastapi",
        "-o", "build/generado", "--additional-properties",
        f"packageName={PACKAGE},sourceFolder=src",
        "--global-property", "apiTests=false,modelTests=false,apiDocs=false,modelDocs=false"],
        cwd=ROOT, check=True)
    source = ROOT / "build/generado/src" / PACKAGE.replace(".", "/")
    destination = ROOT / PACKAGE.replace(".", "/")
    for relative in [path.relative_to(source) for path in (source / "models").glob("*.py")] + [
        pathlib.Path("__init__.py"), pathlib.Path("apis/__init__.py"),
        pathlib.Path("apis/menu_api_base.py"), pathlib.Path("security_api.py"),
    ]:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (source / relative).read_text(encoding="utf-8")
        prefix = "." * len(relative.parts)
        text = re.sub(r"from " + re.escape(PACKAGE) + r"\.([\w.]+) import",
                      lambda match: "from " + prefix + match[1] + " import", text)
        target.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
