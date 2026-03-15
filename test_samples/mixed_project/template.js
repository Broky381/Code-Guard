// Mix: one safe, one vulnerable path
export function setTitle(el, userInput, mode) {
  if (mode === "safe") {
    el.textContent = String(userInput);
    return;
  }
  // Vulnerable XSS
  el.innerHTML = "<h1>" + userInput + "</h1>";
}

