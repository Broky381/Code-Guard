# language_registry.py
"""
Language Registry: Plugin-based language discovery and config.
- Discovery: scan languages/ for subdirs with config.yaml
- Load config per language (name, id, extensions, use_ast)
- Build extension -> language id mapping and lists for Scanner/GUI
"""
from __future__ import annotations

import os
import shutil
import sys
import yaml

# -----------------------------------------------------------------------------
def get_project_root():
    """Project root (where languages/ and rules/ live). Works for dev and PyInstaller."""
    if getattr(sys, "frozen", False):
        executable_path = os.path.dirname(sys.executable)
        return os.path.abspath(os.path.join(executable_path, ".."))
    return os.path.dirname(os.path.abspath(__file__))

def get_languages_dir():
    """Path to languages/ directory."""
    return os.path.join(get_project_root(), "languages")

# -----------------------------------------------------------------------------
def _discover_language_ids():
    """Find all subdirs under languages/ that contain config.yaml. Returns list of (dir_name, config_path)."""
    base = get_languages_dir()
    if not os.path.isdir(base):
        return []
    result = []
    for name in sorted(os.listdir(base)):
        subdir = os.path.join(base, name)
        if not os.path.isdir(subdir):
            continue
        config_path = os.path.join(subdir, "config.yaml")
        if os.path.isfile(config_path):
            result.append((name, config_path))
    return result

def _load_language_config(config_path):
    """Load one config.yaml. Returns dict with name, id, extensions, use_ast (with defaults)."""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception:
        return None
    if not data or not isinstance(data, dict):
        return None
    lang_id = data.get("id") or os.path.basename(os.path.dirname(config_path))
    name = data.get("name") or lang_id
    exts = data.get("extensions")
    if not exts:
        exts = []
    if isinstance(exts, str):
        exts = [exts]
    use_ast = data.get("use_ast", False)
    return {
        "id": lang_id,
        "name": name,
        "extensions": list(exts),
        "use_ast": bool(use_ast),
        "config_path": config_path,
    }

# -----------------------------------------------------------------------------
# Singleton registry state (lazy-loaded)
_registry = None

def _ensure_registry():
    global _registry
    if _registry is not None:
        return _registry
    # Build: list of configs, extension -> lang_id, supported_extensions, languages list
    configs = []
    ext_to_id = {}
    all_extensions = []
    for dir_name, config_path in _discover_language_ids():
        cfg = _load_language_config(config_path)
        if not cfg:
            continue
        cfg["_dir_name"] = dir_name
        configs.append(cfg)
        for ext in cfg["extensions"]:
            ext = ext.lower() if ext.startswith(".") else "." + ext.lower()
            if ext not in ext_to_id:  # first wins if duplicate
                ext_to_id[ext] = cfg["id"]
            if ext not in all_extensions:
                all_extensions.append(ext)
    _registry = {
        "configs": configs,
        "ext_to_id": ext_to_id,
        "supported_extensions": tuple(all_extensions),
        "id_to_config": {c["id"]: c for c in configs},
    }
    return _registry

def reset_registry():
    """Clear cached registry (e.g. after adding a new language dir)."""
    global _registry
    _registry = None

# -----------------------------------------------------------------------------
def get_language_from_path(file_path):
    """
    Return language id for the given file path based on extension, or "unknown" if not supported.
    """
    reg = _ensure_registry()
    if not reg["ext_to_id"]:
        return "unknown"
    ext = os.path.splitext(file_path)[1].lower()
    return reg["ext_to_id"].get(ext, "unknown")

def get_supported_extensions():
    """Return tuple of file extensions that are supported (e.g. ('.py', '.js', '.java'))."""
    reg = _ensure_registry()
    return reg["supported_extensions"] if reg["supported_extensions"] else (".py", ".js", ".java")

def get_languages_list():
    """
    Return list of dicts for GUI: [{"id": "python", "name": "Python"}, ...].
    """
    reg = _ensure_registry()
    return [{"id": c["id"], "name": c["name"]} for c in reg["configs"]]

def get_language_config(lang_id):
    """Return config dict for a language id, or None."""
    reg = _ensure_registry()
    return reg["id_to_config"].get(lang_id)

def use_ast_for_language(lang_id):
    """Return True if this language has use_ast enabled (and we have a parser; currently only python)."""
    cfg = get_language_config(lang_id)
    if not cfg:
        return False
    return cfg.get("use_ast", False)

def get_rules_path_for_language(lang_id):
    """Return path to rules.yaml for this language, or None if not found."""
    cfg = get_language_config(lang_id)
    if not cfg:
        return None
    dir_name = cfg.get("_dir_name") or cfg["id"]
    base = get_languages_dir()
    path = os.path.join(base, dir_name, "rules.yaml")
    return path if os.path.isfile(path) else None

def has_languages_dir():
    """Return True if languages/ exists and has at least one language config."""
    reg = _ensure_registry()
    return len(reg["configs"]) > 0


def register_new_language(name: str, lang_id: str, extensions: list, use_ast: bool = False) -> tuple[bool, str | None]:
    """
    สร้างโฟลเดอร์ languages/<lang_id>/ พร้อม config.yaml และ rules.yaml (ว่างถ้ายังไม่มี).
    คืน (True, None) ถ้าสำเร็จ, (False, ข้อความ error) ถ้าล้มเหลว.
    extensions: list ของสตริง เช่น [".c", ".h"] (เฉพาะนามสกุล source code).
    """
    if not name or not lang_id:
        return False, "กรุณาระบุชื่อภาษาและรหัสภาษา (ID)"
    # lang_id ควรเป็นตัวพิมพ์เล็ก ไม่มีช่องว่าง (ใช้เป็นชื่อโฟลเดอร์)
    lang_id = lang_id.strip().lower().replace(" ", "_")
    if not lang_id:
        return False, "รหัสภาษา (ID) ไม่ถูกต้อง"
    if not extensions:
        return False, "กรุณาระบุนามสกุลไฟล์อย่างน้อยหนึ่งรายการ (เช่น .c, .h)"
    # ทำให้ extensions เป็น list และลงท้ายด้วยจุด
    ext_list = []
    for e in extensions:
        e = (e or "").strip().lower()
        if not e:
            continue
        if not e.startswith("."):
            e = "." + e
        ext_list.append(e)
    if not ext_list:
        return False, "นามสกุลไฟล์ไม่ถูกต้อง (เช่น .c หรือ .h)"

    base = get_languages_dir()
    try:
        os.makedirs(base, exist_ok=True)
    except OSError as e:
        return False, f"สร้างโฟลเดอร์ languages/ ไม่ได้: {e}"

    lang_dir = os.path.join(base, lang_id)
    try:
        os.makedirs(lang_dir, exist_ok=True)
    except OSError as e:
        return False, f"สร้างโฟลเดอร์ภาษาหลักไม่ได้: {e}"

    config = {
        "name": name.strip(),
        "id": lang_id,
        "extensions": ext_list,
        "use_ast": bool(use_ast),
    }
    config_path = os.path.join(lang_dir, "config.yaml")
    try:
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, sort_keys=False)
    except OSError as e:
        return False, f"เขียน config.yaml ไม่ได้: {e}"

    rules_path = os.path.join(lang_dir, "rules.yaml")
    if not os.path.isfile(rules_path):
        try:
            with open(rules_path, "w", encoding="utf-8") as f:
                yaml.dump({"rules": [], "ast_rules": []}, f, allow_unicode=True, sort_keys=False)
        except OSError as e:
            return False, f"เขียน rules.yaml ไม่ได้: {e}"

    reset_registry()
    return True, None


def remove_language(lang_id: str) -> tuple[bool, str | None]:
    """
    ลบภาษาออกจากระบบ (ลบโฟลเดอร์ languages/<lang_id>/).
    คืน (True, None) ถ้าสำเร็จ, (False, ข้อความ error) ถ้าล้มเหลว.
    """
    if not lang_id or not isinstance(lang_id, str):
        return False, "รหัสภาษาไม่ถูกต้อง"
    lang_id = lang_id.strip().lower()
    if not lang_id or "/" in lang_id or "\\" in lang_id or lang_id in (".", ".."):
        return False, "รหัสภาษาไม่ถูกต้อง"
    base = get_languages_dir()
    lang_dir = os.path.join(base, lang_id)
    if not os.path.isdir(lang_dir):
        return False, f"ไม่พบโฟลเดอร์ภาษานี้: {lang_id}"
    try:
        real_base = os.path.realpath(base)
        real_lang = os.path.realpath(lang_dir)
        if not real_lang.startswith(real_base + os.sep) and real_lang != real_base:
            return False, "เส้นทางโฟลเดอร์ไม่ถูกต้อง"
    except OSError:
        return False, "ตรวจสอบเส้นทางไม่ได้"
    try:
        shutil.rmtree(lang_dir)
    except OSError as e:
        return False, f"ลบโฟลเดอร์ไม่ได้: {e}"
    reset_registry()
    return True, None
