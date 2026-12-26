"""Render a self-contained demo from bundled fixtures only."""

from decimal import Decimal
from pathlib import Path
from cirrusdelta_mcp.billing import Ledger
from cirrusdelta_mcp.insights import monthly

ROOT = Path(__file__).resolve().parent


def card(source, title, unit, tone, caption):
    ledger = Ledger(ROOT / "examples" / f"{source}.csv", source)
    history = ledger.inventory()
    r = monthly(ledger, unit, history[-1]["start"])
    items = [(m["billed"], name) for m, name in zip(history, ["Jan", "Feb", "Mar", "Apr"])]
    items.append((r["forecast"], "May*"))
    bars = "".join(
        f'<div><strong>{Decimal(value):.2f}</strong><i style="height:{Decimal(value) * Decimal("0.36")}px"></i>{label}</div>'
        for value, label in items
    )
    return f"""<article class="{source}" style="--accent:{tone}">
      <h2>{title} <small>{unit}</small></h2><p>{r["basis"]}</p>
      <div class="bars">{bars}</div>
      <section><b>{Decimal(r["change_pct"]):+.0f}%</b><span>Expected {Decimal(r["expected"]):.0f} {unit}<br>April {r["actual"]} {unit}</span></section>
      <p>{caption}</p><footer>May estimate <strong>{Decimal(r["forecast"]):.2f} {unit}</strong></footer></article>"""


def build(output=ROOT / "demo.html"):
    cards = card(
        "aws",
        "AWS",
        "USD",
        "#b94115",
        "USD 460 in usage minus a USD 10 credit. The increase crossed the 25% threshold.",
    )
    cards += card(
        "azure",
        "Azure",
        "EUR",
        "#1262a3",
        "EUR 320 in usage minus a EUR 20 refund. Average daily cost held steady.",
    )
    cards += card(
        "gcp",
        "Google Cloud",
        "USD",
        "#08765c",
        "USD 300 in usage minus a USD 90 credit. The decrease crossed the 25% threshold.",
    )
    html = (
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CirrusDelta · April 2026</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;max-width:1160px;background:#f1f4f8;color:#142941;
font:16px/1.5 system-ui,sans-serif;padding:4vw 20px}header{color:#32536e;font-weight:700;letter-spacing:.09em}
h1{font-size:clamp(30px,5vw,52px);line-height:1.12;margin:.45em 0}p{color:#425971}
main{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(315px,100%),1fr));margin:30px 0}
article{background:white;border-radius:16px;padding:22px;border:1px solid #d7dee6;display:flex;flex-direction:column}
article p{font-size:14px;min-height:43px}h2{margin:0}small{float:right;color:var(--accent);font-size:15px}
.bars{display:flex;justify-content:space-between;align-items:end;height:225px;font-size:12px;text-align:center}
.bars div{width:19%}i{display:block;background:#b6c7d6;border-radius:6px 6px 0 0;margin:6px auto;width:78%}
.bars div:nth-child(4) i{background:var(--accent)}.bars div:last-child i{background:white;border:2px dashed var(--accent)}
section,footer{display:flex;justify-content:space-between;align-items:center;margin-top:20px;padding-top:15px;border-top:1px solid #dde5ed}
b{font-size:36px;color:var(--accent)}span{font-size:14px;text-align:right}footer{margin-top:auto;font-size:15px}
</style><header>CIRRUSDELTA / 04.2026 &nbsp; · &nbsp; SYNTHETIC DATA</header>
<h1>How did April spending compare with expectations?</h1>
<p>Each card shows a separate sample account. Expected April cost equals the January–March daily average multiplied by 30.</p>
<main>"""
        + cards
        + """</main>
<p>* The dashed bar projects May spending using the February–April total divided by 89 days and multiplied by 31.
Credits and refunds affect the projection. Cost definitions differ across sources.</p></html>"""
    )
    output.write_text(html, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
