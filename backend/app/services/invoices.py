"""Resumen de compra descargable, en HTML autocontenido (imprimible a PDF)."""

from html import escape
from zoneinfo import ZoneInfo

from app.schemas.commerce import OrderDetail


def _money(cents: int, currency: str) -> str:
    units, rest = divmod(cents, 100)
    grouped = f"{units:,}".replace(",", ".")
    symbol = "€" if currency == "EUR" else currency
    return f"{grouped},{rest:02d} {symbol}"


def render(order: OrderDetail) -> str:
    money = lambda cents: _money(cents, order.currency)  # noqa: E731
    address = order.shipping_address
    address_lines = [
        address.get("full_name"),
        address.get("line1"),
        address.get("line2"),
        " ".join(filter(None, [address.get("postal_code"), address.get("city")])),
        address.get("province"),
        address.get("country"),
    ]
    address_html = "<br>".join(escape(str(line)) for line in address_lines if line)
    rows = "".join(
        f"<tr><td>{escape(i.product_name)}<small>{escape(i.variant_name)} · {escape(i.sku)}</small></td>"
        f"<td class=n>{i.quantity}</td><td class=n>{money(i.unit_price_cents)}</td>"
        f"<td class=n>{money(i.line_total_cents)}</td></tr>"
        for i in order.items
    )
    issued = order.created_at.astimezone(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y")
    tax_pct = f"{order.tax_rate_bps / 100:g}"

    return f"""<!doctype html>
<html lang="es">
<meta charset="utf-8">
<title>Resumen de compra {escape(order.order_number)}</title>
<style>
  body {{ font: 14px/1.5 system-ui, sans-serif; color: #111; max-width: 680px; margin: 48px auto; padding: 0 20px; }}
  header {{ display: flex; justify-content: space-between; border-bottom: 1px solid #111; padding-bottom: 16px; }}
  h1 {{ font-size: 20px; letter-spacing: .08em; margin: 0; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 32px; font-variant-numeric: tabular-nums; }}
  th, td {{ text-align: left; padding: 10px 0; border-bottom: 1px solid #e5e5e5; vertical-align: top; }}
  .n {{ text-align: right; }}
  small {{ display: block; color: #666; }}
  tfoot td {{ border: 0; padding: 4px 0; }}
  tfoot tr:first-child td {{ padding-top: 20px; }}
  .total td {{ font-weight: 600; font-size: 16px; }}
  address {{ font-style: normal; margin-top: 24px; }}
  footer {{ margin-top: 48px; color: #666; font-size: 12px; }}
</style>
<header><h1>KOVA STORE</h1><div>{escape(order.order_number)}<br>{issued}</div></header>
<address><strong>Enviado a</strong><br>{address_html}</address>
<table>
  <thead><tr><th>Artículo</th><th class=n>Uds.</th><th class=n>Precio</th><th class=n>Importe</th></tr></thead>
  <tbody>{rows}</tbody>
  <tfoot>
    <tr><td colspan=3 class=n>Subtotal</td><td class=n>{money(order.subtotal_cents)}</td></tr>
    <tr><td colspan=3 class=n>Envío</td><td class=n>{money(order.shipping_cents)}</td></tr>
    <tr class=total><td colspan=3 class=n>Total</td><td class=n>{money(order.total_cents)}</td></tr>
    <tr><td colspan=3 class=n>IVA incluido ({tax_pct} %)</td><td class=n>{money(order.tax_cents)}</td></tr>
  </tfoot>
</table>
<footer>Documento generado por una tienda de demostración. No tiene validez fiscal.</footer>
</html>"""
