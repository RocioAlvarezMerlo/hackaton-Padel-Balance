"""Arma web/index.html (Cloud Run) e index.html (GitHub Pages) desde mockup/padel-balance.html.

El mockup es la fuente: se edita ahí y se publica como artifact. Este script le saca el
<title> y el meta del visor de claude.ai, y le pone la cabecera de cada destino, que se
conserva de la versión actual de cada archivo (manifest, íconos, <base> en Cloud Run).

Correr desde la raíz del repo: python scripts/build_web.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "mockup" / "padel-balance.html"
TARGETS = [ROOT / "web" / "index.html", ROOT / "index.html"]
CUT = '<link rel="preconnect"'


def build(src: str, old: str) -> str:
    src = src.replace("<title>Padel Balance</title>\n", "", 1)
    src = re.sub(r'<meta name="claude:viewport[^>]*>\n', "", src, count=1)
    i = src.index("</style>\n") + len("</style>\n")
    head, body = src[:i], src[i:]
    assert head.startswith(CUT), "el mockup tiene que empezar con el preconnect de las fuentes"
    return old[: old.index(CUT)] + head + "</head>\n<body>\n" + body + "\n</body>\n</html>\n"


if __name__ == "__main__":
    src = SRC.read_text(encoding="utf-8")
    for t in TARGETS:
        t.write_text(build(src, t.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("listo:", t.relative_to(ROOT))
