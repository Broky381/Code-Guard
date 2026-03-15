// test_js_new_vulns.js

// New Vulnerability 1: document.write
document.write("Hello from JavaScript!");

// New Vulnerability 2: innerHTML assignment
const element = document.getElementById("myDiv");
element.innerHTML = "<img src=x onerror=alert(1)>";

// Existing Vulnerability 3: insecure-eval
eval("alert('This is an eval call');");

// Existing Vulnerability 4: hardcoded-password
const userPassword = "mySecureJS_Pass";

// Existing Vulnerability 5: debug-print
console.log("Debugging JS code...");
