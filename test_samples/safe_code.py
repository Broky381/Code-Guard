# safe_code.py
# This file is designed to be free of vulnerabilities according to the current ruleset.

import os
import secrets  # Using a secure module for secrets
import hashlib  # Using a secure hashing algorithm
import subprocess # Using subprocess safely
import tempfile   # Using tempfile safely

class SafeCalculator:
    """
    A simple calculator class that performs basic arithmetic.
    """
    def __init__(self, initial_value=0):
        self.total = initial_value

    def add(self, number):
        """Adds a number to the total."""
        self.total += number
        return self.total

    def subtract(self, number):
        """Subtracts a number from the total."""
        self.total -= number
        return self.total

def generate_secure_token(length=32):
    """
    Generates a cryptographically secure URL-safe text string.
    """
    return secrets.token_urlsafe(length)

def hash_data(data_string):
    """
    Hashes a string using a secure algorithm (SHA-256).
    """
    sha256_hash = hashlib.sha256(data_string.encode('utf-8')).hexdigest()
    return sha256_hash

def run_safe_command():
    """
    Runs a safe shell command without using shell=True.
    """
    # This is a safe way to run a command.
    # The command and its arguments are passed as a list.
    try:
        result = subprocess.run(["echo", "This is a safe command"], capture_output=True, text=True, check=True)
        # We will not print the result to avoid the 'debug-print' rule.
        return result.stdout
    except FileNotFoundError:
        # Handle case where 'echo' command might not be found.
        return "Command not found."


def create_safe_temp_file():
    """
    Creates a temporary file in a secure manner.
    """
    with tempfile.NamedTemporaryFile(mode='w+', delete=False) as temp_f:
        temp_f.write("This is a safe temporary file.")
        temp_filename = temp_f.name
    
    # Clean up the file afterwards
    os.remove(temp_filename)
    return "Temporary file created and deleted safely."

# Main execution block
if __name__ == "__main__":
    calc = SafeCalculator(10)
    calc.add(5)
    calc.subtract(3)

    token = generate_secure_token()
    hashed_token = hash_data(token)

    run_safe_command()
    create_safe_temp_file()

    # No print() statements are used here to pass the 'debug-print' rule.
    final_result = f"Final calculator value: {calc.total}, Token starts with: {token[:4]}"
    # The result is not printed to the console.
