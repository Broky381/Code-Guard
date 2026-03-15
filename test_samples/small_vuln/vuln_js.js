// Vulnerable XSS: using innerHTML directly from user input
export function renderComment(container, userInput) {
  container.innerHTML = "<p>" + userInput + "</p>";
}

// Vulnerable: hard-coded token
const TOKEN = "ghp_exampletoken1234567890";

