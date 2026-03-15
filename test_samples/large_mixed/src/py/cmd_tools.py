import subprocess


def safe_ls(path: str):
    return subprocess.run(["cmd", "/c", "dir", path], capture_output=True, text=True)


def vuln_shell(user_arg: str):
    # Vulnerable: shell injection via shell=True
    return subprocess.run("echo " + user_arg, shell=True, capture_output=True, text=True)

