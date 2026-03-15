export function safeRender(el, text) {
  el.textContent = String(text);
}

export function vulnRender(el, html) {
  // Vulnerable: XSS
  el.innerHTML = "<div>" + html + "</div>";
}

