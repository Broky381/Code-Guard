# scanner.py
import yaml
import os
import re
import sys
import ast
import fnmatch
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from taint_analyzer import TaintAnalyzer
except ImportError:
    TaintAnalyzer = None

try:
    import javalang
except ImportError:
    javalang = None

try:
    from language_registry import (
        get_language_from_path as _registry_get_language,
        get_supported_extensions as _registry_get_extensions,
        use_ast_for_language,
        has_languages_dir,
        get_rules_path_for_language,
        get_languages_list,
    )
except ImportError:
    _registry_get_language = None
    _registry_get_extensions = None
    use_ast_for_language = None
    has_languages_dir = None
    get_rules_path_for_language = None
    get_languages_list = None

#-----------------------------------------------------------------------------------------------------------------------------------------------------
def get_rules_dir():
    """Gets the correct path to the 'rules' directory, works for dev and for PyInstaller."""
    if getattr(sys, 'frozen', False):
        # Running as a PyInstaller bundle.
        # The executable is in the 'dist' folder, so we go up one level to the project root.
        executable_path = os.path.dirname(sys.executable)
        project_root = os.path.abspath(os.path.join(executable_path, ".."))
        return os.path.join(project_root, "rules")
    else:
        # Running as a script.
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules")

RULES_DIR = get_rules_dir()

#-----------------------------------------------------------------------------------------------------------------------------------------------------
# Parallel scanning: max workers for ThreadPoolExecutor (per-file parallelism).
# Thread-safety: workers only read inputs and return new data; main thread alone merges into results/scanned_content.
def _default_max_workers():
    return min(32, (os.cpu_count() or 1) + 4)

#-----------------------------------------------------------------------------------------------------------------------------------------------------
SEVERITY_PENALTIES = {"High": 20, "Medium": 10, "Low": 5}

def calculate_risk_score(results):
    """
    คำนวณ security score จากผลการสแกน (post-processing).
    เริ่มต้น 100 คะแนน, High -20, Medium -10, Low -5, ต่ำสุด 0
    """
    score = 100
    for r in results:
        severity = r.get("severity", "Unknown")
        penalty = SEVERITY_PENALTIES.get(severity, 0)
        score -= penalty
    return max(0, score)

def get_safe_files(scanned_content, results):
    """
    คืนรายชื่อไฟล์ที่ถูกสแกนแล้วแต่ไม่พบช่องโหว่ (สถานะ SAFE).
    """
    files_with_vulns = {r["file_path"] for r in results}
    return sorted(f for f in scanned_content if f not in files_with_vulns)

def build_scan_summary(results):
    """
    สร้างข้อมูลสรุปผลการสแกน (post-processing).
    คืน dict ประกอบด้วย: high, medium, low, total_risk, security_score
    """
    counts = {"High": 0, "Medium": 0, "Low": 0}
    total_risk = 0
    for r in results:
        severity = r.get("severity", "Unknown")
        if severity in counts:
            counts[severity] += 1
            total_risk += SEVERITY_PENALTIES[severity]
    security_score = max(0, 100 - total_risk)
    return {
        "high": counts["High"],
        "medium": counts["Medium"],
        "low": counts["Low"],
        "total_risk": total_risk,
        "security_score": security_score
    }

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def load_config(base_path=None):
    """Loads .codeguard.yaml from the specified base_path or current working directory."""
    default_config = {
        'disabled_rules': [],
        'exclude_paths': [],
        'disabled_rule_files': []
    }
    try:
        if base_path is None:
            base_path = os.getcwd() # Use current working directory if no base_path is provided

        config_path = os.path.join(base_path, ".codeguard.yaml")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
                if not config: return default_config
                for key in default_config:
                    if key not in config:
                        config[key] = default_config[key]
                return config
    except Exception as e:
        print(f"Warning: Could not load or parse .codeguard.yaml. Error: {e}")
    return default_config

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def _get_file_language(file_path):
    """Language id for file: from Registry if languages/ present, else hardcoded fallback."""
    if has_languages_dir and has_languages_dir():
        return _registry_get_language(file_path)
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".py": return "python"
    if ext == ".js": return "javascript"
    if ext == ".java": return "java"
    return "unknown"

def _supported_extensions():
    """Tuple of supported file extensions for scanning."""
    if has_languages_dir and has_languages_dir() and _registry_get_extensions:
        return _registry_get_extensions()
    return (".py", ".js", ".java")

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def _merge_rules_from_data(data, regex_rules, ast_rules, loaded_rule_ids):
    """Merge YAML-loaded data into regex_rules/ast_rules in-place; use loaded_rule_ids to skip duplicates."""
    for rule in data.get("rules", []):
        rule_id = rule.get("id")
        if rule_id and rule_id not in loaded_rule_ids:
            rule['disabled'] = rule.get('disabled', False)
            regex_rules.append(rule)
            loaded_rule_ids.add(rule_id)
    for rule in data.get("ast_rules", []):
        rule_id = rule.get("id")
        if rule_id and rule_id not in loaded_rule_ids:
            rule['disabled'] = rule.get('disabled', False)
            ast_rules.append(rule)
            loaded_rule_ids.add(rule_id)
    for rule in data.get("java_ast_rules", []):
        rule_id = rule.get("id")
        if rule_id and rule_id not in loaded_rule_ids:
            rule = dict(rule)
            rule['disabled'] = rule.get('disabled', False)
            rule['ast_language'] = 'java'
            ast_rules.append(rule)
            loaded_rule_ids.add(rule_id)


def _load_rules_from_single_file(rules_file):
    """โหลดจากไฟล์เดียว (เช่น Rules UI); คืน (regex_rules, ast_rules)."""
    regex_rules, ast_rules, loaded_rule_ids = [], [], set()
    try:
        with open(rules_file, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if data:
                _merge_rules_from_data(data, regex_rules, ast_rules, loaded_rule_ids)
    except Exception:
        pass
    return regex_rules, ast_rules


def _load_rules_from_languages(language_ids, loaded_rule_ids):
    """โหลดจาก languages/<id>/rules.yaml; คืน (regex_rules, ast_rules) หรือ None ถ้าไม่มีไฟล์."""
    if language_ids is None:
        language_ids = [lang["id"] for lang in get_languages_list()]
    files_to_load = []
    for lang_id in language_ids:
        path = get_rules_path_for_language(lang_id)
        if path and os.path.isfile(path):
            files_to_load.append(path)
    if not files_to_load:
        return None
    regex_rules, ast_rules = [], []
    for f_path in files_to_load:
        if not os.path.exists(f_path):
            continue
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if data:
                    _merge_rules_from_data(data, regex_rules, ast_rules, loaded_rule_ids)
        except Exception:
            continue
    return regex_rules, ast_rules


def _load_rules_from_rules_dir(config, rules_file, disabled_rule_files, loaded_rule_ids):
    """โหลดจาก RULES_DIR / rules_subdir หรือจาก rules_file เดียว; คืน (regex_rules, ast_rules)."""
    if rules_file:
        files_to_load = [rules_file]
    else:
        rules_root = RULES_DIR
        rules_subdir = (config.get('rules_subdir') or '').strip()
        if rules_subdir:
            candidate = os.path.join(RULES_DIR, rules_subdir)
            if os.path.isdir(candidate):
                rules_root = candidate
        files_to_load = [
            os.path.join(rules_root, f)
            for f in os.listdir(rules_root)
            if f.endswith('.yaml')
        ]
    regex_rules, ast_rules = [], []
    for f_path in files_to_load:
        if os.path.basename(f_path) in disabled_rule_files:
            continue
        if not os.path.exists(f_path):
            continue
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if data:
                    _merge_rules_from_data(data, regex_rules, ast_rules, loaded_rule_ids)
        except Exception:
            continue
    return regex_rules, ast_rules


def load_rules(rules_file=None, config=None, language_ids=None):
    """Loads scanning rules from YAML files. If languages/ exists, load from languages/<id>/rules.yaml (by language_ids or all); else fallback to RULES_DIR."""
    loaded_rule_ids = set()
    if rules_file and os.path.isfile(rules_file):
        return _load_rules_from_single_file(rules_file)

    if config is None:
        config = load_config()
    disabled_rule_files = config.get('disabled_rule_files', [])

    if has_languages_dir and has_languages_dir() and get_rules_path_for_language:
        result = _load_rules_from_languages(language_ids, loaded_rule_ids)
        if result is not None:
            return result

    return _load_rules_from_rules_dir(config, rules_file, disabled_rule_files, loaded_rule_ids)

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def save_rules(regex_rules, ast_rules, rules_file):
    """Saves lists of regex and AST rules to a YAML file."""
    file_content = {
        'rules': regex_rules,
        'ast_rules': ast_rules
    }
    with open(rules_file, "w", encoding="utf-8") as f:
        yaml.dump(file_content, f, allow_unicode=True, sort_keys=False)

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def _matches_ast_rule(node, rule):
    match_criteria = rule.get("match", {})
    node_types = match_criteria.get("type", [])
    if not isinstance(node_types, list): node_types = [node_types]
    if not any(isinstance(node, getattr(ast, nt, type(None))) for nt in node_types): return False

    if "Call" in node_types:
        func_id, func_attr = match_criteria.get("func_id"), match_criteria.get("func_attr")
        if func_id and func_attr:
            return (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and
                    node.func.value.id == func_id and node.func.attr == func_attr)
        elif func_id:
            return isinstance(node.func, ast.Name) and node.func.id == func_id

    if "Import" in node_types or "ImportFrom" in node_types:
        module_name = match_criteria.get("module_name")
        if not module_name: return False
        if isinstance(node, ast.Import):
            return any(alias.name == module_name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            return node.module == module_name
    return False

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def scan_file_with_ast(file_path, content, ast_rules):
    results = []
    try:
        tree = ast.parse(content, filename=file_path)
        for node in ast.walk(tree):
            for rule in ast_rules:
                if _matches_ast_rule(node, rule):
                    line_content = ast.get_source_segment(content, node) if hasattr(ast, 'get_source_segment') else f"Match on line {node.lineno}"
                    results.append({"file_path": file_path, "line": node.lineno, "content": line_content.strip(), **rule})
    except Exception as e:
        print(f"Warning: AST scan on {file_path} failed. Error: {e}")
    return results


def scan_file_with_ast_java(file_path, content, java_ast_rules):
    """สแกนไฟล์ Java ด้วย AST ผ่าน javalang; ใช้กฎที่ match class/method (java_ast_rules)."""
    results = []
    if not javalang or not java_ast_rules:
        return results
    try:
        tree = javalang.parse.parse(content)
        for _path, node in tree:
            if not isinstance(node, javalang.tree.MethodInvocation):
                continue
            for rule in java_ast_rules:
                if rule.get("disabled"):
                    continue
                match_criteria = rule.get("match", {})
                method_name = match_criteria.get("method")
                class_name = match_criteria.get("class")
                if not method_name:
                    continue
                if node.member != method_name:
                    continue
                qualifier_str = ""
                if node.qualifier is not None:
                    qualifier_str = str(node.qualifier)
                if class_name and class_name not in qualifier_str:
                    continue
                line = 0
                if hasattr(node, "position") and node.position is not None:
                    line = getattr(node.position, "line", 0) or (node.position[0] if isinstance(node.position, (list, tuple)) else 0)
                lines = content.splitlines()
                line_content = lines[line - 1].strip() if line and 1 <= line <= len(lines) else ""
                results.append({
                    "file_path": file_path,
                    "line": line,
                    "content": line_content,
                    "issue": rule.get("issue", ""),
                    "severity": rule.get("severity", "Medium"),
                    "id": rule.get("id", "java-ast"),
                })
    except Exception as e:
        print(f"Warning: Java AST scan on {file_path} failed. Error: {e}")
    return results

#-----------------------------------------------------------------------------------------------------------------------------------------------------
# Single-file scan: pure function, no I/O, no shared state. Safe to call from any thread.
def _scan_single_file(relative_path, content, file_language, active_regex_rules, active_ast_rules):
    """
    สแกนหนึ่งไฟล์ด้วย AST (ถ้า Python) และ regex rules.
    คืนเฉพาะ list ของผลลัพธ์ของไฟล์นี้ ไม่เขียน shared state (thread-safe เมื่อใช้เป็น worker).
    """
    file_results = []
    use_ast = (use_ast_for_language and use_ast_for_language(file_language)) or (use_ast_for_language is None and file_language == "python")
    if use_ast and active_ast_rules:
        python_ast_rules = [r for r in active_ast_rules if r.get("ast_language") != "java"]
        java_ast_rules = [r for r in active_ast_rules if r.get("ast_language") == "java"]
        if file_language == "python" and python_ast_rules:
            file_results.extend(scan_file_with_ast(relative_path, content, python_ast_rules))
        if file_language == "java" and java_ast_rules and javalang is not None:
            file_results.extend(scan_file_with_ast_java(relative_path, content, java_ast_rules))
    # Taint Analysis (Python only): รวมผลจาก taint เข้า pipeline
    if file_language == "python" and TaintAnalyzer is not None:
        try:
            taint_findings = TaintAnalyzer().analyze(content, relative_path)
            file_results.extend(taint_findings)
        except Exception:
            pass
    if active_regex_rules:
        lines = content.splitlines()
        for i, line in enumerate(lines, start=1):
            for rule in active_regex_rules:
                if rule.get("languages") and file_language not in rule.get("languages", []):
                    continue
                if re.search(rule["pattern"], line):
                    file_results.append({"file_path": relative_path, "line": i, "content": line.strip(), **rule})
    return file_results

#-----------------------------------------------------------------------------------------------------------------------------------------------------
# Worker for scan_directory: reads file and runs _scan_single_file. Returns data only; no shared state written.
def _worker_scan_directory(args):
    """
    Worker สำหรับ parallel scan_directory.
    Thread-safety: อ่านไฟล์และ rules เท่านั้น คืน (relative_path, content, results, error_msg).
    Main thread เป็นคนเดียวที่ merge เข้า all_results / scanned_content.
    หมายเหตุ: รายการไฟล์ที่ส่งเข้ามาถูกกรอง language_filter ที่ caller แล้ว
    """
    file_path, relative_path, active_regex_rules, active_ast_rules = args
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return (relative_path, "", [], f"Warning: Could not scan {file_path}. Error: {e}")
    file_language = _get_file_language(file_path)
    results = _scan_single_file(relative_path, content, file_language, active_regex_rules, active_ast_rules)
    return (relative_path, content, results, None)

#-----------------------------------------------------------------------------------------------------------------------------------------------------
# Worker for scan_project phase 2: content already read in phase 1; only run rules. No shared state written.
def _worker_scan_project(args):
    """
    Worker สำหรับ parallel scan_project (phase 2).
    Thread-safety: รับ content ที่ส่งมาแล้ว ไม่มี I/O แชร์ คืน (relative_path, content, results).
    Main thread เป็นคนเดียวที่ merge เข้า all_results / scanned_content.
    """
    relative_path, content, file_language, active_regex_rules, active_ast_rules = args
    results = _scan_single_file(relative_path, content, file_language, active_regex_rules, active_ast_rules)
    return (relative_path, content, results)

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def _find_local_imports(file_path, content):
    imports = []
    import_pattern = re.compile(r"^(?:from|import)\s+([a-zA-Z0-9_]+)")
    base_dir = os.path.dirname(file_path)
    exts = _supported_extensions()
    for line in content.split('\n'):
        match = import_pattern.match(line.strip())
        if match:
            module_name = match.group(1)
            for ext in exts:
                potential_path = os.path.join(base_dir, f"{module_name}{ext}")
                if os.path.exists(potential_path):
                    imports.append(potential_path)
                    break
    return imports

#-------------------------------------นําไฟล์มาครวจสอบและแสกนไฟล์----------------------------------------------------

def scan_project(start_file, regex_rules, ast_rules, language_filter=None, use_parallel=True):
    """
    Scans a project recursively, respecting config and language filters.
    use_parallel=True: phase 1 รวบรวมรายการไฟล์แบบ sequential, phase 2 สแกนต่อไฟล์ด้วย ThreadPoolExecutor.
    use_parallel=False: สแกนแบบ sequential แบบเดิม (รองรับการปิด parallel ในอนาคต).
    """
    project_root = os.path.dirname(os.path.abspath(start_file))
    config = load_config(project_root)
    exclude_paths = config.get('exclude_paths', [])
    active_regex_rules = [r for r in regex_rules if not r.get('disabled', False)]
    active_ast_rules = [r for r in ast_rules if not r.get('disabled', False)]

    if not use_parallel:
        # Sequential path: logic เดิม ไม่มี shared state ระหว่าง thread
        files_to_scan = [os.path.abspath(start_file)]
        scanned_files = set()
        all_results, scanned_content = [], {}
        while files_to_scan:
            current_file = files_to_scan.pop(0)
            if current_file in scanned_files: continue
            file_language = _get_file_language(current_file)
            if language_filter and file_language not in language_filter:
                continue
            relative_path = os.path.relpath(current_file, project_root)
            if any(fnmatch.fnmatch(relative_path, p) for p in exclude_paths):
                continue
            scanned_files.add(current_file)
            try:
                with open(current_file, "r", encoding="utf-8") as f:
                    content = f.read()
                scanned_content[relative_path] = content
                new_imports = _find_local_imports(current_file, content)
                for imp in new_imports:
                    if imp not in scanned_files:
                        files_to_scan.append(imp)
                file_results = _scan_single_file(relative_path, content, file_language, active_regex_rules, active_ast_rules)
                all_results.extend(file_results)
            except Exception as e:
                print(f"Warning: Could not scan {current_file}. Error: {e}")
        return {"results": all_results, "scanned_content": scanned_content}

    # --- Parallel path: phase 1 collect files (sequential), phase 2 scan with ThreadPoolExecutor ---
    # Phase 1: รวบรวมรายการไฟล์และ content แบบ sequential (ต้องรู้ import ก่อน)
    files_to_scan = [os.path.abspath(start_file)]
    scanned_files = set()
    file_tasks = []  # list of (relative_path, content, file_language)

    while files_to_scan:
        current_file = files_to_scan.pop(0)
        if current_file in scanned_files:
            continue
        file_language = _get_file_language(current_file)
        if language_filter and file_language not in language_filter:
            continue
        relative_path = os.path.relpath(current_file, project_root)
        if any(fnmatch.fnmatch(relative_path, p) for p in exclude_paths):
            continue
        scanned_files.add(current_file)
        try:
            with open(current_file, "r", encoding="utf-8") as f:
                content = f.read()
            file_tasks.append((relative_path, content, file_language))
            new_imports = _find_local_imports(current_file, content)
            for imp in new_imports:
                if imp not in scanned_files:
                    files_to_scan.append(imp)
        except Exception as e:
            print(f"Warning: Could not scan {current_file}. Error: {e}")

    if not file_tasks:
        return {"results": [], "scanned_content": {}}

    # Phase 2: แต่ละ task สแกนใน worker; แต่ละ worker คืนผลของตัวเอง ไม่เขียน shared state
    all_results = []
    scanned_content = {}
    worker_args = [
        (relative_path, content, file_language, active_regex_rules, active_ast_rules)
        for relative_path, content, file_language in file_tasks
    ]
    max_workers = max(1, _default_max_workers())
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_worker_scan_project, a): a for a in worker_args}
        for future in as_completed(futures):
            try:
                relative_path, content, results = future.result()
                # Merge ใน main thread เท่านั้น เพื่อหลีกเลี่ยง race condition กับ list/dict
                scanned_content[relative_path] = content
                all_results.extend(results)
            except Exception as e:
                # Fallback: ไม่ใส่ผลของไฟล์นี้ แต่ยัง merge ไฟล์อื่นต่อ
                args = futures[future]
                print(f"Warning: Parallel scan failed for {args[0]}. Error: {e}")
    return {"results": all_results, "scanned_content": scanned_content}

#-----------------------------------------------------------------------------------------------------------------------------------------------------

def scan_directory(directory_path, regex_rules, ast_rules, language_filter=None, use_parallel=True):
    """
    Scans a directory, respecting config and language filters.
    use_parallel=True: ส่งแต่ละไฟล์เข้า ThreadPoolExecutor แล้ว merge ผลใน main thread.
    use_parallel=False: สแกนแบบ sequential แบบเดิม.
    """
    config = load_config(directory_path)
    exclude_paths = config.get('exclude_paths', [])
    active_regex_rules = [r for r in regex_rules if not r.get('disabled', False)]
    active_ast_rules = [r for r in ast_rules if not r.get('disabled', False)]

    if not use_parallel:
        # Sequential path
        all_results, scanned_content = [], {}
        for root, _, files in os.walk(directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                file_language = _get_file_language(file_path)
                if language_filter and file_language not in language_filter:
                    continue
                relative_path = os.path.relpath(file_path, directory_path)
                if any(fnmatch.fnmatch(relative_path, p) for p in exclude_paths):
                    continue
                if not file.endswith(_supported_extensions()):
                    continue
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                    scanned_content[relative_path] = content
                    file_results = _scan_single_file(relative_path, content, file_language, active_regex_rules, active_ast_rules)
                    all_results.extend(file_results)
                except Exception as e:
                    print(f"Warning: Could not scan {file_path}. Error: {e}")
        return {"results": all_results, "scanned_content": scanned_content}

    # --- Parallel path: รวบรวมรายการไฟล์ก่อน แล้วส่งเข้า worker แต่ละไฟล์ ---
    supported_ext = _supported_extensions()
    file_list = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            file_path = os.path.join(root, file)
            file_language = _get_file_language(file_path)
            if language_filter and file_language not in language_filter:
                continue
            relative_path = os.path.relpath(file_path, directory_path)
            if any(fnmatch.fnmatch(relative_path, p) for p in exclude_paths):
                continue
            if not file.endswith(supported_ext):
                continue
            file_list.append((file_path, relative_path))

    if not file_list:
        return {"results": [], "scanned_content": {}}

    worker_args = [
        (file_path, relative_path, active_regex_rules, active_ast_rules)
        for file_path, relative_path in file_list
    ]
    all_results = []
    scanned_content = {}
    max_workers = max(1, _default_max_workers())
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_worker_scan_directory, a): a for a in worker_args}
        for future in as_completed(futures):
            try:
                relative_path, content, results, error_msg = future.result()
                if error_msg:
                    print(error_msg)
                scanned_content[relative_path] = content
                all_results.extend(results)
            except Exception as e:
                args = futures[future]
                print(f"Warning: Parallel scan failed for {args[1]}. Error: {e}")
    return {"results": all_results, "scanned_content": scanned_content}

#-----------------------------------------------------------------------------------------------------------------------------------------------------
