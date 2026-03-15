function setTextSafely(el, userInput) {
  // Avoid innerHTML; use textContent
  el.textContent = String(userInput);
}

export function buildUrl(base, id) {
  const u = new URL(base);
  u.searchParams.set("id", String(id));
  return u.toString();
}

