"""Czytelna wersja HTML raportu audytu: jeden plik bez zewnętrznych zasobów (style i skrypt w pliku).

Użycie:
  python render_report.py <raport.md> <raport.html> [--title "Tytuł"]

Obsługuje podzbiór Markdown używany w szablonie raportu: nagłówki, akapity, listy, tabele, `kod`, **pogrubienie**
i linki. Ważność, statusy i priorytety w komórkach tabel dostają kolorowe oznaczenia. Każda tabela ma pole
filtrowania wierszy. Tekst jest escapowany, więc treść raportu nie wstrzyknie HTML ani skryptów.
Plik wynikowy musi mieć rozszerzenie .html i nie może nadpisać raportu źródłowego.

Kody wyjścia: 0 = zapisano, 2 = błędne argumenty.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

BADGES = {
    "krytyczna": "crit", "critical": "crit", "wysoka": "high", "high": "high", "średnia": "med", "moderate": "med",
    "niska": "low", "low": "low", "p1": "crit", "p2": "med", "p3": "low", "fail": "crit", "eol": "crit",
    "wkrótce eol": "med", "pass": "ok", "wspierana": "ok", "not_run": "muted", "unknown": "muted",
    "wysokie": "high", "średnie": "med", "niskie": "low",
}
CSS = """
:root{--bg:#f7f7f5;--card:#fff;--text:#1f2328;--muted:#656d76;--line:#d8dee4;--crit:#b42318;--high:#c4320a;
--med:#b54708;--low:#175cd3;--ok:#067647;--accent:#0f4c81}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:28px;margin:0 0 6px;color:var(--accent)}h2{font-size:21px;margin:36px 0 12px;padding-bottom:6px;
border-bottom:2px solid var(--line)}h3{font-size:17px;margin:24px 0 8px}h4{font-size:15px;margin:18px 0 6px}
p{margin:8px 0}ul{margin:8px 0 8px 22px;padding:0}li{margin:3px 0}
code{font:13px/1.4 ui-monospace,Consolas,monospace;background:#eef1f4;padding:1px 5px;border-radius:4px;
word-break:break-word}a{color:var(--accent)}
.table-wrap{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:12px 0 18px;overflow:auto}
.filter{display:block;width:100%;border:0;border-bottom:1px solid var(--line);padding:8px 12px;font:inherit;
background:#fbfbfa}.filter:focus{outline:2px solid var(--accent);outline-offset:-2px}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px 12px;text-align:left;vertical-align:top;
border-bottom:1px solid var(--line)}th{position:sticky;top:0;background:#f0f2f4;font-weight:600;cursor:pointer;
white-space:nowrap}tr:last-child td{border-bottom:0}tbody tr:hover{background:#f6f8fa}
.badge{display:inline-block;padding:1px 9px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;
color:#fff}.crit{background:var(--crit)}.high{background:var(--high)}.med{background:var(--med)}
.low{background:var(--low)}.ok{background:var(--ok)}.muted{background:#8c959f}
.meta{color:var(--muted);margin-bottom:18px}footer{margin-top:40px;color:var(--muted);font-size:13px}
@media print{body{background:#fff}.filter{display:none}.table-wrap{border:0;overflow:visible}th{position:static}
main{padding:0}a{color:inherit}}
"""
SCRIPT = """
document.querySelectorAll('.filter').forEach(function(input){
  var rows=input.parentElement.querySelectorAll('tbody tr');
  input.addEventListener('input',function(){var q=input.value.toLowerCase();
    rows.forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(q)<0?'none':'';});});
});
document.querySelectorAll('th').forEach(function(th){th.addEventListener('click',function(){
  var table=th.closest('table'),body=table.tBodies[0],i=Array.prototype.indexOf.call(th.parentNode.children,th);
  var asc=th.dataset.asc!=='1';th.dataset.asc=asc?'1':'0';
  Array.from(body.rows).sort(function(a,b){var x=a.cells[i].textContent,y=b.cells[i].textContent;
    return (asc?1:-1)*x.localeCompare(y,'pl',{numeric:true});}).forEach(function(r){body.appendChild(r);});
});});
"""


def inline(text: str) -> str:
    """Escapuje tekst, a potem dodaje `kod`, **pogrubienie** i bezpieczne linki."""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        safe = html.escape(part)
        safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)

        def link(match: re.Match) -> str:
            url = html.unescape(match.group(2))
            if not re.match(r"^(https?://|#|[\w./-]+$)", url):
                return match.group(0)
            return f'<a href="{html.escape(url, quote=True)}">{match.group(1)}</a>'

        safe = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, safe)
        safe = re.sub(r"&lt;(https?://[^\s&]+)&gt;", r'<a href="\1">\1</a>', safe)
        out.append(safe)
    return "".join(out)


def cell_html(text: str) -> str:
    value = text.strip()
    plain = value.strip("`*").strip()
    kind = BADGES.get(plain.lower())
    if kind:
        return f'<span class="badge {kind}">{html.escape(plain)}</span>'
    lead = re.match(r"^(P[123]|FAIL|PASS|NOT_RUN|UNKNOWN|EOL|Wkrótce EOL|Wspierana)\b(.*)$", plain)
    if lead and BADGES.get(lead.group(1).lower()):
        return f'<span class="badge {BADGES[lead.group(1).lower()]}">{html.escape(lead.group(1))}</span>' \
               f"{inline(lead.group(2))}"
    return inline(value)


def split_row(line: str) -> list[str]:
    cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
    return [c.replace("\\|", "|").strip() for c in cells]


def render(markdown: str, title: str | None = None) -> str:
    lines = markdown.splitlines()
    body: list[str] = []
    paragraph: list[str] = []
    in_list = False
    first_h1 = None
    i = 0

    def flush() -> None:
        nonlocal in_list
        if paragraph:
            body.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()
        if in_list:
            body.append("</ul>")
            in_list = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            flush()
            level = len(heading.group(1))
            if level == 1 and first_h1 is None:
                first_h1 = heading.group(2)
            body.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
        elif stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?$", lines[i + 1].strip()):
            flush()
            header = split_row(stripped)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            body.append('<div class="table-wrap">')
            if len(rows) > 5:
                body.append('<input class="filter" type="search" placeholder="Filtruj wiersze…" aria-label="Filtruj">')
            body.append("<table><thead><tr>" + "".join(f"<th>{inline(h)}</th>" for h in header) + "</tr></thead><tbody>")
            for row in rows:
                row = (row + [""] * len(header))[:len(header)]
                body.append("<tr>" + "".join(f"<td>{cell_html(c)}</td>" for c in row) + "</tr>")
            body.append("</tbody></table></div>")
            continue
        elif re.match(r"^[-*]\s+", stripped):
            if paragraph:
                body.append(f"<p>{inline(' '.join(paragraph))}</p>")
                paragraph.clear()
            if not in_list:
                body.append("<ul>")
                in_list = True
            item = re.sub(r"^[-*]\s+", "", stripped)
            body.append(f"<li>{inline(item)}</li>")
        elif not stripped:
            flush()
        elif in_list and line.startswith("  "):
            body[-1] = body[-1][:-5] + " " + inline(stripped) + "</li>"
        else:
            if in_list:
                flush()
            paragraph.append(stripped)
        i += 1
    flush()
    page_title = html.escape(title or re.sub(r"[`*]", "", first_h1 or "Raport audytu bezpieczeństwa"))
    return (f'<!DOCTYPE html>\n<html lang="pl">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{page_title}</title>\n'
            f"<style>{CSS}</style>\n</head>\n<body>\n<main>\n" + "\n".join(body) +
            "\n<footer>Wygenerowano przez FlowKit (flowkit-devops-security-audit). Kliknij nagłówek kolumny, aby "
            f"posortować tabelę.</footer>\n</main>\n<script>{SCRIPT}</script>\n</body>\n</html>\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Raport audytu w HTML (jeden plik).")
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--title")
    args = parser.parse_args(argv)
    source, target = Path(args.source), Path(args.target)
    if not source.is_file():
        print(f"BŁĄD: brak pliku {args.source}")
        return 2
    if target.suffix.lower() != ".html":
        print("BŁĄD: plik wynikowy musi mieć rozszerzenie .html")
        return 2
    if target.resolve() == source.resolve():
        print("BŁĄD: plik wynikowy nie może nadpisać raportu źródłowego")
        return 2
    target.write_text(render(source.read_text(encoding="utf-8-sig"), args.title), encoding="utf-8")
    print(f"Zapisano: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
