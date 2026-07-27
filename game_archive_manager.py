#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Game Archive Manager
Function: Monitor game save files created on C: drive, provide backup and restore functionality
"""

import os
import sys
import json
import time
import shutil
import threading
import subprocess
from pathlib import Path
from datetime import datetime
from collections import Counter
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import ctypes
import locale

# ============================================================
# Configuration & Paths
# ============================================================

TOOL_DIR = Path(sys.argv[0]).parent.resolve()
ARCHIVE_MANAGER_DIR = TOOL_DIR / "Archive Manager"
CONFIG_FILE = ARCHIVE_MANAGER_DIR / "config.json"
SNAPSHOT_DIR = ARCHIVE_MANAGER_DIR / "snapshots"
SNAPSHOT_TEMP_DIR = ARCHIVE_MANAGER_DIR / "snapshots_temp"
MAPPING_FILE = ARCHIVE_MANAGER_DIR / "path_mapping.json"
ICON_FILE = TOOL_DIR / "icon.png"

def _get_user_profile():
    """Get current user's profile directory from environment variable."""
    return os.environ.get("USERPROFILE", "C:\\Users\\Administrator")


def _build_user_paths():
    """Build path lists that depend on the current user's profile directory."""
    user = _get_user_profile()
    return {
        "exclude": [
            os.path.join(user, "AppData", "Local", "Temp"),
        ],
        "blacklist": [
            "C:\\Windows", "C:\\Program Files", "C:\\Program Files (x86)",
            "C:\\ProgramData", "C:\\System Volume Information", "C:\\$Recycle.Bin",
            "C:\\Users\\All Users", "C:\\Users\\Default", "C:\\Users\\Public",
            "C:\\boot", "C:\\Users",
            os.path.join(user),
            os.path.join(user, "AppData"),
            os.path.join(user, "AppData", "Local"),
            os.path.join(user, "AppData", "Local", "Temp"),
            os.path.join(user, "AppData", "LocalLow"),
            os.path.join(user, "AppData", "Roaming"),
            os.path.join(user, "Documents"),
            os.path.join(user, "Desktop"),
            os.path.join(user, "Downloads"),
            os.path.join(user, "Pictures"),
            os.path.join(user, "Music"),
            os.path.join(user, "Videos"),
            os.path.join(user, "Saved Games"),
            os.path.join(user, "Favorites"),
            os.path.join(user, "Contacts"),
            os.path.join(user, "Links"),
        ],
    }


# Build initial paths
_USER_PATHS = _build_user_paths()
DEFAULT_EXCLUDE_PATHS = _USER_PATHS["exclude"]
SYSTEM_ROOT_BLACKLIST = _USER_PATHS["blacklist"]

DEFAULT_CONFIG = {
    "game_process_name": "",
    "game_executable_path": "",
    "first_run_complete": False,
    "archive_root_paths": [],
    "last_backup_time": "",
    "exclude_paths": DEFAULT_EXCLUDE_PATHS,
    "auto_backup": False,
    "auto_restore": False,
    "four_no_two_direct": False,
    "ignore_blacklist": False,
    "midway_attach": False,
    "skip_analysis": False,
    "language": "zh",
    "source_username": "",
    "game_executable_fallback": True,
}


# ============================================================
# Internationalization (i18n) - Language from config, auto-detect on first run
# ============================================================

LANG = {
    "zh": {
        # General UI
        "app_title": "游戏存档管理器",
        "by_hlbq": "by HLBQ",
        "close": "关闭",
        "continue_btn": "继续",
        "retry": "🔄 重试",
        "terminate": "⛔ 终止运行",
        "processing": "处理中...",
        "retrying": "重试中...",
        "completed": "✅ 完成",
        "failed": "❌ 失败",
        "settings_title": "⚙ 设置",
        "confirm": "确认",
        "cancel": "取消",
        "exit": "退出",
        "browse": "浏览...",
        "error": "错误",
        "warning": "警告",
        "info": "提示",

        # FirstRunDialog
        "first_run_title": "Game Archive Manager - 首次设置",
        "first_run_desc": "首次使用需要绑定游戏主进程，以便管理器自动启动游戏并监控存档文件。",
        "game_process": "游戏主进程",
        "advanced_options": "高级选项",
        "ignore_blacklist": "忽略Windows通用路径过滤",
        "ignore_blacklist_desc": "监控所有C盘路径（包括系统目录）",
        "midway_attach": "中途附加",
        "midway_attach_desc": "捕获移动/重命名事件，补充文件替换场景",
        "skip_analysis": "跳过分析",
        "skip_analysis_desc": "不分析文件夹，直接去重列出",
        "confirm_binding": "确认绑定",
        "select_exe_error": "请选择游戏主进程文件！",
        "file_not_exist": "所选文件不存在，请重新选择！",
        "select_exe_only": "请选择 .exe 可执行文件！",
        "config_complete_title": "配置完成",
        "config_complete_msg": "游戏进程已绑定：{process_name}\n\n游戏将启动进行首次监控，游戏退出后将分析存档目录。",

        # ArchiveRootBindDialog
        "bind_title": "Game Archive Manager - 绑定存档目录",
        "bind_desc_title": "📂 请选择游戏的存档目录",
        "bind_desc": "根据分析，以下目录可能是游戏的存档位置（按概率排序）。\n勾选你认为正确的目录（可多选），只有这些目录会被备份。",
        "detected_dirs": "检测到的候选存档目录",
        "no_dirs_detected": "未检测到明显的存档目录，请手动添加。",
        "occurrences": "出现次数：{count}",
        "add_manual": "➕ 手动添加目录",
        "reset": "🔄 重置",
        "confirm_binding_btn": "✅ 确认绑定",
        "skip_later": "⏭ 跳过（稍后配置）",
        "select_at_least_one": "请至少选择一个存档目录，或点击跳过。",
        "confirm_reset_title": "确认重置",
        "confirm_reset_msg": "这将清除 Archive Manager 文件夹中的所有配置和备份数据。\n下次启动将重新初始化。\n\n是否继续？",
        "cleared_title": "已清除",
        "cleared_msg": "Archive Manager 文件夹已清除。\n下次启动将重新初始化。",
        "clear_failed": "清除失败：{error}",
        "added_dir": "目录已添加：\n{path}\n\n请勾选并确认绑定。",
        "only_c_drive": "只能添加C盘目录作为存档目录。",

        # StartupDialog
        "launch_game": "启动游戏",
        "launching_in": "{seconds} 秒后启动...",
        "run_program": "运行程序",
        "open_settings": "打开设置",

        # ArchiveMissingDialog
        "missing_title": "存档目录缺失",
        "missing_desc": "以下绑定的存档目录在C盘中不存在：\n{paths}\n请选择启动方式：",
        "restore_and_run": "还原并运行",
        "run_directly": "直接运行",

        # BackupConfirmDialog
        "backup_title": "备份存档",
        "backup_question": "游戏已退出，是否备份存档？",
        "backup_desc": "建议备份存档，以防系统意外导致数据丢失。",
        "backup_archive": "备份存档",
        "dont_backup": "不备份",

        # ProgressDialog
        "restoring_archive": "正在还原存档",
        "backing_up_archive": "正在备份存档",

        # SettingsDialog
        "settings_window_title": "Game Archive Manager - 设置",
        "managed_app": "管理的应用程序进程",
        "process_label": "进程：{name}",
        "path_label": "路径：{path}",
        "archive_dir_label": "存档目录：{path}",
        "behavior_options": "行为选项",
        "auto_backup": "自动备份 - 游戏退出时自动备份，不提示",
        "auto_restore": "自动还原 - C盘存档缺失时自动还原，不提示",
        "full_auto": "全自动模式 - 全自动（依赖以上两项）",
        "settings_tip": "提示：设置自动保存，无需点击保存按钮。",

        # Backup & Restore messages
        "backup_success": "成功备份 {count} 个存档目录。",
        "backup_no_roots": "未绑定存档目录，无法备份。",
        "backup_no_dirs": "未找到可备份的存档目录。",
        "backup_failed": "备份失败：{error}",
        "restore_success": "成功还原 {count} 个存档目录。",
        "restore_no_roots": "未绑定存档目录，无法还原。",
        "restore_no_snapshot": "快照目录不存在，无备份可供还原。",
        "restore_no_dirs": "快照中未找到可还原的存档目录。",
        "restore_failed": "还原失败：{error}",

        # SizeMismatchDialog
        "size_mismatch_title": "存档大小不一致",
        "size_mismatch_desc": "当前C盘存档数据大小与备份快照不一致。\n\nC盘存档大小：{live_size}\n备份快照大小：{snap_size}\n\n存档数据可能已发生变化，请选择操作：",
        "restore_and_run": "还原并运行",
        "run_directly": "直接运行",
        "terminate_run": "⛔ 终止运行",

        # Launch errors
        "launch_error_title": "错误",
        "launch_error_msg": "游戏可执行文件未找到：\n{path}\n\n请重新配置。",
        "launch_failed_title": "启动失败",
        "launch_failed_msg": "无法启动游戏：\n{error}",
    },
    "en": {
        # General UI
        "app_title": "Game Archive Manager",
        "by_hlbq": "by HLBQ",
        "close": "Close",
        "continue_btn": "Continue",
        "retry": "🔄 Retry",
        "terminate": "⛔ Terminate",
        "processing": "Processing...",
        "retrying": "Retrying...",
        "completed": "✅ Completed",
        "failed": "❌ Failed",
        "settings_title": "⚙ Settings",
        "confirm": "Confirm",
        "cancel": "Cancel",
        "exit": "Exit",
        "browse": "Browse...",
        "error": "Error",
        "warning": "Warning",
        "info": "Info",

        # FirstRunDialog
        "first_run_title": "Game Archive Manager - First Time Setup",
        "first_run_desc": "First time setup requires binding the game main process so the manager can auto-launch the game and monitor save files.",
        "game_process": "Game Main Process",
        "advanced_options": "Advanced Options",
        "ignore_blacklist": "Ignore Windows Common Path Filter",
        "ignore_blacklist_desc": "Monitor all C: drive paths (including system directories)",
        "midway_attach": "Midway Attach",
        "midway_attach_desc": "Capture move/rename events, complement file replacement scenarios",
        "skip_analysis": "Skip Analysis",
        "skip_analysis_desc": "Do not analyze folders, just deduplicate and list directly",
        "confirm_binding": "Confirm Binding",
        "select_exe_error": "Please select the game main process file!",
        "file_not_exist": "Selected file does not exist, please reselect!",
        "select_exe_only": "Please select a .exe executable file!",
        "config_complete_title": "Configuration Complete",
        "config_complete_msg": "Game process bound: {process_name}\n\nThe game will now launch for first-time monitoring. Archive directories will be analyzed after the game exits.",

        # ArchiveRootBindDialog
        "bind_title": "Game Archive Manager - Bind Archive Directory",
        "bind_desc_title": "📂 Please select the game's archive directories",
        "bind_desc": "Based on analysis, the following directories may be the game's save locations (sorted by probability).\nCheck the directories you believe are correct (multiple selection allowed). Only these directories will be backed up.",
        "detected_dirs": "Detected Candidate Archive Directories",
        "no_dirs_detected": "No obvious archive directories detected, please add manually.",
        "occurrences": "Occurrences: {count}",
        "add_manual": "➕ Add Directory Manually",
        "reset": "🔄 Reset",
        "confirm_binding_btn": "✅ Confirm Binding",
        "skip_later": "⏭ Skip (Configure Later)",
        "select_at_least_one": "Please select at least one archive directory, or click Skip.",
        "confirm_reset_title": "Confirm Reset",
        "confirm_reset_msg": "This will clear all configuration and backup data in the Archive Manager folder.\nThe next startup will reinitialize.\n\nContinue?",
        "cleared_title": "Cleared",
        "cleared_msg": "Archive Manager folder has been cleared.\nThe next startup will reinitialize.",
        "clear_failed": "Clear failed: {error}",
        "added_dir": "Directory added:\n{path}\n\nPlease check and confirm binding.",
        "only_c_drive": "Only C: drive directories can be added as archive directories.",

        # StartupDialog
        "launch_game": "Launch Game",
        "launching_in": "Launching in {seconds} seconds...",
        "run_program": "Run Program",
        "open_settings": "Open Settings",

        # ArchiveMissingDialog
        "missing_title": "Archive Directory Missing",
        "missing_desc": "The following bound archive directories do not exist on C: drive:\n{paths}\nPlease select launch method:",
        "restore_and_run": "Restore & Run",
        "run_directly": "Run Directly",

        # BackupConfirmDialog
        "backup_title": "Backup Archive",
        "backup_question": "Game exited. Backup archive?",
        "backup_desc": "It is recommended to backup your archive to ensure data is not lost in case of unexpected system events.",
        "backup_archive": "Backup Archive",
        "dont_backup": "Don't Backup",

        # ProgressDialog
        "restoring_archive": "Restoring Archive",
        "backing_up_archive": "Backing Up Archive",

        # SettingsDialog
        "settings_window_title": "Game Archive Manager - Settings",
        "managed_app": "Managed Application Process",
        "process_label": "Process: {name}",
        "path_label": "Path: {path}",
        "archive_dir_label": "Archive Dir: {path}",
        "behavior_options": "Behavior Options",
        "auto_backup": "Auto Backup - Automatically backup when game exits, no prompt",
        "auto_restore": "Auto Restore - Auto restore when C: drive save is missing, no prompt",
        "full_auto": "Full Auto Mode - Fully automatic (depends on the above two)",
        "settings_tip": "Tip: Settings are auto-saved, no need to click a save button.",

        # Backup & Restore messages
        "backup_success": "Successfully backed up {count} archive director{plural}.",
        "backup_no_roots": "No archive directories bound, cannot backup.",
        "backup_no_dirs": "No backupable archive directories found.",
        "backup_failed": "Backup failed: {error}",
        "restore_success": "Successfully restored {count} archive director{plural}.",
        "restore_no_roots": "No archive directories bound, cannot restore.",
        "restore_no_snapshot": "Snapshot directory does not exist, no backup available for restore.",
        "restore_no_dirs": "No restorable archive directories found in snapshot.",
        "restore_failed": "Restore failed: {error}",

        # SizeMismatchDialog
        "size_mismatch_title": "Archive Size Mismatch",
        "size_mismatch_desc": "The current archive data size does not match the backup snapshot.\n\nC: Drive Archive Size: {live_size}\nBackup Snapshot Size: {snap_size}\n\nThis may indicate the save data has changed. Please choose an action:",
        "restore_and_run": "Restore & Run",
        "run_directly": "Run Directly",
        "terminate_run": "⛔ Terminate",

        # Launch errors
        "launch_error_title": "Error",
        "launch_error_msg": "Game executable not found:\n{path}\n\nPlease reconfigure.",
        "launch_failed_title": "Launch Failed",
        "launch_failed_msg": "Cannot launch game:\n{error}",
    }
}


_LANG_CACHE = None


def get_language():
    """Get language from config file. If not set, auto-detect and save to config.
    Returns 'zh' for Chinese, 'en' for everything else."""
    global _LANG_CACHE
    if _LANG_CACHE is not None:
        return _LANG_CACHE

    # Try to read from config first
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                lang = cfg.get("language")
                if lang:
                    _LANG_CACHE = lang
                    print(f"[Locale] Loaded language from config: {lang}")
                    return _LANG_CACHE
    except Exception as e:
        print(f"[Locale] Failed to read language from config: {e}")

    # Auto-detect and save to config
    try:
        code = locale.getlocale(locale.LC_CTYPE)[0]
        print(f"[Locale] Detected system locale: {code}")
        if code:
            code_lower = code.lower()
            if code_lower.startswith("zh") or "chinese" in code_lower:
                _LANG_CACHE = "zh"
            else:
                _LANG_CACHE = "en"
        else:
            _LANG_CACHE = "en"
    except Exception as e:
        print(f"[Locale] Failed to detect locale: {e}")
        _LANG_CACHE = "en"

    print(f"[Locale] Auto-detected language: {_LANG_CACHE}")

    # Save to config if config exists
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["language"] = _LANG_CACHE
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=4)
            print(f"[Locale] Saved language to config: {_LANG_CACHE}")
    except Exception as e:
        print(f"[Locale] Failed to save language to config: {e}")

    return _LANG_CACHE


def tr(key, **kwargs):
    """Translate a key using language from config (auto-detected on first run).
    Falls back to 'en' if key missing in selected language."""
    lang = get_language()
    text = LANG.get(lang, LANG["en"]).get(key, LANG["en"].get(key, key))
    if kwargs:
        try:
            text = text.format(**kwargs)
        except:
            pass
    return text


# ============================================================
# Utility Functions
# ============================================================

def load_config():
    print(f"[Config] Loading config from: {CONFIG_FILE}")
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            print(f"[Config] Config loaded successfully, keys: {list(config.keys())}")
            for key in DEFAULT_CONFIG:
                if key not in config:
                    print(f"[Config] Missing key '{key}', applying default value (in memory only)")
                    config[key] = DEFAULT_CONFIG[key]
            return config
        except Exception as e:
            print(f"[Config] Failed to load config: {e}, using defaults")
            return DEFAULT_CONFIG.copy()
    print("[Config] Config file not found, returning None")
    return None


def save_config(config):
    print(f"[Config] Saving config to: {CONFIG_FILE}")
    ARCHIVE_MANAGER_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=4)
    print(f"[Config] Config saved successfully, keys: {list(config.keys())}")


def is_c_drive_path(path):
    path_str = str(Path(path).resolve()).lower()
    result = path_str.startswith("c:\\") or path_str.startswith("c:/")
    print(f"[PathCheck] is_c_drive_path('{path}') -> {result}")
    return result


def set_window_icon(dialog):
    """Set window icon, compatible with script and packaged environments"""
    try:
        if ICON_FILE.exists():
            icon = tk.PhotoImage(file=str(ICON_FILE))
            dialog.iconphoto(True, icon)
            print(f"[UI] Window icon set from: {ICON_FILE}")
    except Exception as e:
        print(f"[UI] Failed to set window icon: {e}")


def _calculate_dir_size(path):
    """Calculate total size (in bytes) of all files under a directory recursively."""
    total = 0
    try:
        # Use \\?\ prefix to handle long paths on Windows
        # Only add prefix if not already present (avoid double prefix on recursive calls)
        path_str = str(Path(path).resolve())
        if path_str.startswith("\\\\?\\"):
            long_path = path_str
        else:
            long_path = "\\\\?\\" + path_str
        for entry in os.scandir(long_path):
            if entry.is_file(follow_symlinks=False):
                try:
                    total += entry.stat(follow_symlinks=False).st_size
                except:
                    pass
            elif entry.is_dir(follow_symlinks=False):
                total += _calculate_dir_size(entry.path)
    except Exception as e:
        print(f"[SizeCalc] Error calculating size for '{path}': {e}")
    return total


def _format_size(bytes_val):
    """Format bytes into a human-readable string (KB, MB, GB)."""
    if bytes_val < 1024:
        return f"{bytes_val} B"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.2f} KB"
    elif bytes_val < 1024 * 1024 * 1024:
        return f"{bytes_val / (1024 * 1024):.2f} MB"
    else:
        return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"


def _get_current_username():
    """Get current Windows username from environment variable."""
    return os.environ.get("USERNAME", "Administrator")


def _translate_snapshot_rel(rel, source_username):
    """
    Translate a relative path from current username to source username.
    The snapshot stores paths using the source username (e.g. 'Users\\hello word\\...').
    When running on a different machine, the archive_roots have been translated to
    the current username, so we need to translate back to source username to match
    the snapshot paths.
    
    E.g. rel='Users\\Administrator\\AppData\\LocalLow\\Game', source_username='hello word',
    current user='Administrator' -> 'Users\\hello word\\AppData\\LocalLow\\Game'
    
    If source_username is empty or matches current user, returns rel unchanged.
    """
    if not source_username:
        return rel
    current_user = _get_current_username()
    if source_username == current_user:
        return rel
    # Replace the current username segment with source username in the relative path
    rel_str = str(rel)
    parts = Path(rel_str).parts
    if len(parts) >= 2 and parts[0].lower() == 'users' and parts[1] == current_user:
        new_parts = list(parts)
        new_parts[1] = source_username
        translated = str(Path(*new_parts))
        print(f"[PathTranslate] Translated '{rel_str}' (current user='{current_user}') -> '{translated}' (source user='{source_username}')")
        return translated
    return rel_str


def _translate_archive_root(root, source_username):
    """
    Translate an archive root path from source username to current username.
    E.g. 'C:\\Users\\hello word\\AppData\\LocalLow\\Game' with source_username='hello word'
    on a machine with username 'Administrator' becomes
    'C:\\Users\\Administrator\\AppData\\LocalLow\\Game'
    
    If source_username is empty or matches current user, returns root unchanged.
    """
    if not source_username:
        return root
    current_user = _get_current_username()
    if source_username == current_user:
        return root
    root_str = str(Path(root).resolve())
    parts = Path(root_str).parts
    if len(parts) >= 3 and parts[0].upper().rstrip('\\') in ('C:', 'C:/') and parts[1].lower() == 'users' and parts[2] == source_username:
        new_parts = list(parts)
        new_parts[2] = current_user
        translated = str(Path(*new_parts))
        print(f"[PathTranslate] Translated archive root '{root_str}' (source user='{source_username}') -> '{translated}' (current user='{current_user}')")
        return translated
    return root_str

def _find_default_exe():
    """Scan TOOL_DIR for .exe files, exclude uninstall and Unreal Engine executables,
    and return the path of the executable with the shortest filename."""
    EXCLUDE_KEYWORDS = [
        # Uninstallers
        "unins", "uninstall", "uninst", "卸载","UNIN",
        # Unreal Engine related
        "UE", "UE_", "Unreal", "UnrealEngine",
        "EpicGamesLauncher", "UE4Editor", "UE5Editor", "UnrealEditor",
        "UnrealVersionSelector", "UnrealCEFSubProcess", "UnrealLightmass",
        "UnrealPak", "ShaderCompileWorker", "CrashReportClient",
        # Common launchers / platforms
        "steam", "epic", "gog", "origin", "uplay", "battle", "galaxy",
        "launcher", "updater", "patcher", "redist", "dxsetup", "vcredist",
        "dotnet", "directx", "vc_redist", "vulkan",
        # Config / settings / tools
        "config", "setting", "option", "tool", "utility", "manager",
        "setup", "install", "msi", "bootstrapper",
        # Galgame / ADV common patterns
        "help","update", 
        # Common engine / runtime files
        "python", "java", "jre", "jdk", "vcredist", "msi",
        "winrar", "7zip", "winzip", "bandizip", "peazip",
        # System / Windows files
        "rundll", "regedit", "cmd", "powershell", "explorer",
        "notepad", "calc", "mspaint", "taskmgr", "msconfig",
        "dxdiag", "msinfo", "perfmon", "resmon",
        # Unity
        "Unity",
    ]
    # Get the current executable's absolute path for self-exclusion
    self_exe = Path(sys.argv[0]).resolve()
    self_name_lower = self_exe.name.lower()
    print(f"[AutoDetect] Current executable (self): {self_exe}")
    print(f"[AutoDetect] Scanning for default executable in: {TOOL_DIR}")
    candidates = []
    try:
        for entry in os.scandir(TOOL_DIR):
            if entry.is_file() and entry.name.lower().endswith(".exe"):
                name_lower = entry.name.lower()
                # Exclude self (the current running program), regardless of name
                entry_path = Path(entry.path).resolve()
                if entry_path == self_exe:
                    print(f"[AutoDetect] Excluded (self): {entry.name}")
                    continue
                # Exclude based on keywords
                excluded = False
                for kw in EXCLUDE_KEYWORDS:
                    if kw.lower() in name_lower:
                        print(f"[AutoDetect] Excluded (keyword '{kw}'): {entry.name}")
                        excluded = True
                        break
                if excluded:
                    continue
                candidates.append(entry.path)
    except Exception as e:
        print(f"[AutoDetect] Error scanning directory: {e}")
        return ""

    if not candidates:
        print("[AutoDetect] No suitable executable found")
        return ""

    # Pick the one with the shortest filename (stem only, not full path)
    candidates.sort(key=lambda p: len(Path(p).stem))
    chosen = candidates[0]
    print(f"[AutoDetect] Selected default executable: {chosen} (stem length: {len(Path(chosen).stem)})")
    return chosen


_PID_LOOKUP_PRINTED = False


def get_process_pid_by_name(name, verbose=True):
    """Look up PID by process name. Only prints on first call or when verbose=True."""
    global _PID_LOOKUP_PRINTED
    if verbose and not _PID_LOOKUP_PRINTED:
        print(f"[Process] Looking up PID for process name: '{name}'")
        _PID_LOOKUP_PRINTED = True
    try:
        import psutil
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if proc.info['name'] and name.lower() in proc.info['name'].lower():
                    pid = proc.info['pid']
                    if verbose:
                        print(f"[Process] Found PID {pid} for process '{name}' via psutil")
                    return pid
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except ImportError:
        if verbose:
            print("[Process] psutil not available, falling back to tasklist")
        try:
            result = subprocess.run(
                ['tasklist', '/FI', f'IMAGENAME eq {name}'],
                capture_output=True, text=True, timeout=5
            )
            lines = result.stdout.strip().split('\n')
            if verbose:
                print(f"[Process] tasklist output lines: {len(lines)}")
            if len(lines) > 3:
                parts = lines[3].split()
                if len(parts) >= 2:
                    pid = int(parts[1])
                    if verbose:
                        print(f"[Process] Found PID {pid} for process '{name}' via tasklist")
                    return pid
        except Exception as e:
            if verbose:
                print(f"[Process] tasklist lookup failed: {e}")
    if verbose:
        print(f"[Process] Process '{name}' not found (PID=None)")
    return None


# ============================================================
# Intelligent Path Analysis Algorithm
# ============================================================

def get_relative_to_c(path):
    """Get path relative to C: drive root"""
    path = Path(path).resolve()
    parts = path.parts
    if len(parts) > 1 and (parts[0].upper() == 'C:\\' or parts[0].upper() == 'C:/'):
        rel = Path(*parts[1:])
        print(f"[Path] get_relative_to_c('{path}') -> '{rel}'")
        return rel
    print(f"[Path] get_relative_to_c('{path}') -> None (not on C: drive)")
    return None


def is_blacklisted_path(path_str, blacklist):
    """Check if path is in blacklist (exact match or as prefix)"""
    path_lower = path_str.lower().rstrip('\\')
    for black in blacklist:
        black_lower = black.lower().rstrip('\\')
        if path_lower == black_lower or path_lower.startswith(black_lower + '\\'):
            print(f"[Blacklist] Path '{path_str}' is blacklisted by '{black}'")
            return True
    return False


def strip_blacklist_prefix(path_str, blacklist):
    """Strip blacklist prefix from path, return remaining part"""
    path_lower = path_str.lower().rstrip('\\')
    best_black = ""
    for black in blacklist:
        black_lower = black.lower().rstrip('\\')
        if path_lower.startswith(black_lower + '\\') or path_lower == black_lower:
            if len(black) > len(best_black):
                best_black = black
    if best_black:
        prefix_len = len(best_black.rstrip('\\'))
        remaining = path_str[prefix_len:].lstrip('\\')
        print(f"[Blacklist] Stripped prefix '{best_black}' from '{path_str}' -> '{remaining}'")
        return remaining
    return path_str


def analyze_paths(paths, ignore_blacklist=False):
    """
    Intelligent path analysis algorithm
    
    Flow:
    1. Remove excluded paths (DEFAULT_EXCLUDE_PATHS)
    2. Remove file extensions (keep only directory paths)
    3. Strip blacklist headers (SYSTEM_ROOT_BLACKLIST)
    4. Group by first-level directory, find "split point" for each group
    
    "Head max, take split minus one" principle:
    - Group by first-level directory name
    - For each group, compare all paths level by level to find first divergence (split point)
    - Take the parent of the split point as the group's root directory
    """
    print(f"[Analysis] Starting path analysis with {len(paths)} paths, ignore_blacklist={ignore_blacklist}")
    if not paths:
        print("[Analysis] No paths provided, returning empty result")
        return []

    # Step 1: Remove excluded paths (DEFAULT_EXCLUDE_PATHS)
    exclude_paths = DEFAULT_EXCLUDE_PATHS
    filtered_paths = []
    for p in paths:
        p_str = str(Path(p).resolve())
        if not is_blacklisted_path(p_str, exclude_paths):
            filtered_paths.append(p_str)
        else:
            print(f"[Analysis] Step1 - Excluded path: {p_str}")
    
    print(f"[Analysis] Step1 - After excluding default paths: {len(filtered_paths)} paths remaining")
    if not filtered_paths:
        print("[Analysis] No paths after exclusion, returning empty result")
        return []

    # Step 2: Remove file extensions (keep only directory paths)
    dir_paths = set()
    for p in filtered_paths:
        p_obj = Path(p)
        if p_obj.is_file() or (p_obj.suffix and p_obj.suffix != ''):
            dir_paths.add(str(p_obj.parent))
            print(f"[Analysis] Step2 - '{p}' is a file, using parent dir: '{p_obj.parent}'")
        else:
            dir_paths.add(str(p_obj))
    
    print(f"[Analysis] Step2 - After file-to-dir conversion: {len(dir_paths)} unique dirs")
    
    # Step 3: Strip blacklist headers (SYSTEM_ROOT_BLACKLIST)
    if ignore_blacklist:
        stripped_paths = []
        for p in dir_paths:
            rel = get_relative_to_c(p)
            if rel:
                stripped_paths.append(str(rel))
            else:
                stripped_paths.append(p)
        print(f"[Analysis] Step3 - ignore_blacklist=True, stripped to {len(stripped_paths)} paths")
    else:
        stripped_paths = []
        for p in dir_paths:
            remaining = strip_blacklist_prefix(p, SYSTEM_ROOT_BLACKLIST)
            if remaining and remaining != p:
                stripped_paths.append(remaining)
            else:
                rel = get_relative_to_c(p)
                if rel:
                    stripped_paths.append(str(rel))
                else:
                    stripped_paths.append(p)
        print(f"[Analysis] Step3 - After blacklist stripping: {len(stripped_paths)} paths")
    
    if not stripped_paths:
        print("[Analysis] No paths after stripping, returning empty result")
        return []

    # Step 4: Group by first-level directory, apply "head max, take split minus one"
    all_parts = []
    for p in stripped_paths:
        parts = Path(p).parts
        if parts:
            all_parts.append(list(parts))
    
    print(f"[Analysis] Step4 - Split into {len(all_parts)} path part lists")
    if not all_parts:
        return []

    # Group by first-level directory name
    groups = {}
    for parts in all_parts:
        first_dir = parts[0]
        if first_dir not in groups:
            groups[first_dir] = []
        groups[first_dir].append(parts)
    
    print(f"[Analysis] Step4 - Grouped into {len(groups)} groups by first-level directory")
    for g, items in groups.items():
        print(f"[Analysis]   Group '{g}': {len(items)} paths")

    result = []
    for first_dir, group_parts in groups.items():
        count = len(group_parts)
        
        # Find "split point": compare all paths level by level, find first divergence
        max_depth = min(len(parts) for parts in group_parts)
        split_level = None
        
        for level in range(1, max_depth):
            values_at_level = set()
            for parts in group_parts:
                if len(parts) > level:
                    values_at_level.add(parts[level])
            if len(values_at_level) > 1:
                split_level = level
                print(f"[Analysis]   Group '{first_dir}': split found at level {level} (values: {values_at_level})")
                break
        
        if split_level is None:
            root_parts = [group_parts[0][0]]
            print(f"[Analysis]   Group '{first_dir}': no split, using root: {root_parts}")
        else:
            root_parts = group_parts[0][:split_level]
            print(f"[Analysis]   Group '{first_dir}': split at level {split_level}, root parts: {root_parts}")
        
        if root_parts:
            full_path = find_full_path(root_parts, dir_paths)
            display_name = root_parts[-1]
            
            result.append({
                "path": full_path,
                "name": display_name,
                "count": count,
                "level": len(root_parts) - 1
            })
            print(f"[Analysis]   Result entry: path='{full_path}', name='{display_name}', count={count}")
    
    result.sort(key=lambda x: x["count"], reverse=True)
    print(f"[Analysis] Analysis complete, returning {len(result)} candidate directories")
    return result


def find_full_path(root_parts, original_paths):
    """
    Based on analyzed root directory parts, find the corresponding full C: drive path in original paths
    Keep head, remove tail: keep blacklist prefix, remove analyzed tail
    """
    root_str = "\\".join(root_parts)
    print(f"[Path] find_full_path: looking for '{root_str}' in {len(original_paths)} original paths")
    
    for orig in original_paths:
        orig_lower = orig.lower()
        if root_str.lower() in orig_lower:
            idx = orig_lower.find(root_str.lower())
            if idx >= 0:
                full = orig[:idx + len(root_str)]
                print(f"[Path] find_full_path: matched '{orig}' -> '{full}'")
                return full
    
    fallback = "C:\\" + root_str
    print(f"[Path] find_full_path: no match found, using fallback '{fallback}'")
    return fallback


# ============================================================
# File Monitor
# ============================================================

class CDriveMonitorHandler(FileSystemEventHandler):
    def __init__(self, exclude_paths=None, midway_attach=False):
        super().__init__()
        self.created_paths = set()
        self.lock = threading.Lock()
        self.exclude_dirs = set(exclude_paths) if exclude_paths else set()
        self._ignore_events = False
        self._midway_attach = midway_attach
        print(f"[Monitor] Handler initialized: midway_attach={midway_attach}, exclude_dirs count={len(self.exclude_dirs)}")

    def _should_exclude(self, path):
        path_lower = path.lower()
        for exclude in self.exclude_dirs:
            if path_lower.startswith(exclude.lower()):
                return True
        name = Path(path).name
        if name.startswith("~") or name.startswith("."):
            return True
        return False

    def on_created(self, event):
        if self._ignore_events:
            return
        if self._should_exclude(event.src_path):
            return
        with self.lock:
            self.created_paths.add(event.src_path)
            print(f"[Monitor] Created: {event.src_path} (total tracked: {len(self.created_paths)})")

    def on_deleted(self, event):
        """File/directory deletion event - midway attach mode"""
        if self._ignore_events:
            return
        if not self._midway_attach:
            return
        if self._should_exclude(event.src_path):
            return
        with self.lock:
            self.created_paths.add(event.src_path)
            print(f"[Monitor] Deleted (midway): {event.src_path} (total tracked: {len(self.created_paths)})")

    def on_modified(self, event):
        if self._ignore_events:
            return
        if self._should_exclude(event.src_path):
            return
        with self.lock:
            self.created_paths.add(event.src_path)
            print(f"[Monitor] Modified: {event.src_path} (total tracked: {len(self.created_paths)})")

    def on_moved(self, event):
        """File/directory move/rename event - midway attach mode"""
        if self._ignore_events:
            return
        if not self._midway_attach:
            return
        if self._should_exclude(event.dest_path):
            return
        with self.lock:
            self.created_paths.add(event.dest_path)
            print(f"[Monitor] Moved (midway): {event.src_path} -> {event.dest_path} (total tracked: {len(self.created_paths)})")

    def get_and_clear_paths(self):
        with self.lock:
            paths = list(self.created_paths)
            count = len(paths)
            self.created_paths.clear()
        print(f"[Monitor] get_and_clear_paths: returning {count} paths")
        return paths

    def stop_monitoring(self):
        print("[Monitor] Handler stop_monitoring called, ignoring future events")
        self._ignore_events = True


class CDriveMonitor:
    def __init__(self, exclude_paths=None, midway_attach=False):
        self.handler = CDriveMonitorHandler(exclude_paths=exclude_paths, midway_attach=midway_attach)
        self.observer = Observer()
        self._setup_watches()

    def _setup_watches(self):
        user_profile = os.environ.get("USERPROFILE", "C:\\Users\\Administrator")
        print(f"[Monitor] Current user profile: {user_profile}")
        watch_dirs = [
            os.path.join(user_profile, "Documents"),
            os.path.join(user_profile, "AppData", "Local"),
            os.path.join(user_profile, "AppData", "Roaming"),
            os.path.join(user_profile, "Saved Games"),
            os.path.join(user_profile, "AppData", "LocalLow"),
        ]
        print(f"[Monitor] Setting up watches for {len(watch_dirs)} directories")
        for watch_dir in watch_dirs:
            if os.path.exists(watch_dir):
                try:
                    self.observer.schedule(self.handler, watch_dir, recursive=True)
                    print(f"[Monitor] Watching directory: {watch_dir}")
                except Exception as e:
                    print(f"[Monitor] Failed to watch directory {watch_dir}: {e}")
            else:
                print(f"[Monitor] Directory does not exist, skipping: {watch_dir}")

    def start(self):
        print("[Monitor] Starting observer...")
        self.observer.start()
        print("[Monitor] Observer started successfully")

    def stop(self):
        print("[Monitor] Stopping observer...")
        self.handler.stop_monitoring()
        self.observer.stop()
        self.observer.join(timeout=5)
        print("[Monitor] Observer stopped")

    def get_new_paths(self):
        return self.handler.get_and_clear_paths()


# ============================================================
# Progress Dialog (Unified Style)
# ============================================================

class ProgressDialog:
    """
    Unified progress dialog
    Style: Title | Progress bar (determinate, minimum 2 seconds) | Completed/Failed status | Retry button (failed only)
    auto_close: Auto close on success
    """

    def __init__(self, title, task_func, task_args=None, auto_close=False):
        self.title = title
        self.task_func = task_func
        self.task_args = task_args or []
        self.auto_close = auto_close
        self.result = None
        self.message = ""
        self.dialog = None
        self.progress_bar = None
        self.status_label = None
        self.retry_btn = None
        self.close_btn = None
        self._running = True
        self._progress = 0
        print(f"[Progress] Created ProgressDialog: title='{title}', auto_close={auto_close}")

    def show(self):
        self.dialog = tk.Tk()
        self.dialog.title(tr("app_title"))
        self.dialog.geometry("480x200")
        self.dialog.resizable(False, False)
        self.dialog.attributes("-topmost", True)
        set_window_icon(self.dialog)

        self.dialog.update_idletasks()
        w = 480
        h = 200
        x = (self.dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (h // 2)
        self.dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(self.dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.title_label = ttk.Label(
            main_frame, text=self.title, font=("Microsoft YaHei", 12, "bold")
        )
        self.title_label.pack(pady=(0, 15))

        self.progress_bar = ttk.Progressbar(
            main_frame, mode='determinate', length=400, maximum=100
        )
        self.progress_bar.pack(pady=(0, 10))

        self.status_label = ttk.Label(
            main_frame, text=tr("processing"), font=("Microsoft YaHei", 10), foreground="#666666"
        )
        self.status_label.pack(pady=(0, 15))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)

        self.retry_btn = ttk.Button(btn_frame, text=tr("retry"), command=self._retry)
        self.terminate_btn = ttk.Button(btn_frame, text=tr("terminate"), command=self._terminate)

        self.close_btn = ttk.Button(btn_frame, text=tr("continue_btn"), command=self._close)
        self.close_btn.pack(side=tk.RIGHT)

        self._start_time = time.time()
        self._progress = 0
        self._task_done = False
        self._closed = False
        threading.Thread(target=self._run_task, daemon=True).start()
        self._animate_progress()

        # Disable close button and window X while task is running
        self.close_btn.config(state=tk.DISABLED)
        self.dialog.protocol("WM_DELETE_WINDOW", self._prevent_close)

        self.dialog.mainloop()

        print(f"[Progress] Dialog closed: result={self.result}, message='{self.message}'")
        return self.result, self.message

    def _prevent_close(self):
        """Prevent window close while task is not completed"""
        if not self._task_done:
            print("[Progress] Close prevented: task not yet completed")
            return
        # Task completed, allow close, treat as interrupt of subsequent flow
        self._closed = True
        print("[Progress] Close allowed: task completed, marking as closed")
        self._close()

    def _animate_progress(self):
        if self._task_done:
            self.progress_bar['value'] = 100
            return

        elapsed = time.time() - self._start_time
        if elapsed < 2:
            target = int((elapsed / 2.0) * 90)
            if target > self._progress:
                self._progress = target
                self.progress_bar['value'] = self._progress
            self.dialog.after(50, self._animate_progress)
        else:
            if self._progress < 95:
                self._progress += 1
                self.progress_bar['value'] = self._progress
            self.dialog.after(200, self._animate_progress)

    def _run_task(self):
        print(f"[Progress] Task thread started: {self.title}")
        try:
            success, msg = self.task_func(*self.task_args)
            self.result = success
            self.message = msg
            print(f"[Progress] Task completed: success={success}, message='{msg}'")
        except Exception as e:
            self.result = False
            self.message = str(e)
            print(f"[Progress] Task failed with exception: {e}")

        self._task_done = True

        elapsed = time.time() - self._start_time
        if elapsed < 2:
            time.sleep(2 - elapsed)

        self.dialog.after(0, self._update_ui)

    def _update_ui(self):
        self.progress_bar['value'] = 100

        # Task completed, enable close button and window X
        self.close_btn.config(state=tk.NORMAL)
        self.dialog.protocol("WM_DELETE_WINDOW", self._close)

        if self.result:
            self.title_label.config(
                text=f"{self.title} - {tr('completed')}", foreground="green"
            )
            self.status_label.config(text=self.message, foreground="green")
            print(f"[Progress] UI updated: SUCCESS - {self.message}")

            if self.auto_close:
                # Auto close on success
                print("[Progress] Auto-close enabled, closing in 500ms")
                self.dialog.after(500, self._close)
        else:
            self.title_label.config(
                text=f"{self.title} - {tr('failed')}", foreground="red"
            )
            self.status_label.config(text=self.message, foreground="red")
            self.terminate_btn.pack(side=tk.LEFT, padx=(0, 5))
            self.retry_btn.pack(side=tk.RIGHT, padx=(5, 0))
            print(f"[Progress] UI updated: FAILED - {self.message}")

    def _retry(self):
        print("[Progress] Retry button clicked")
        self.retry_btn.pack_forget()
        self.terminate_btn.pack_forget()
        self.title_label.config(text=self.title, foreground="black")
        self.status_label.config(text=tr("retrying"), foreground="#666666")
        self._progress = 0
        self._task_done = False
        self.progress_bar['value'] = 0
        self._start_time = time.time()
        threading.Thread(target=self._run_task, daemon=True).start()
        self._animate_progress()

    def _terminate(self):
        print("[Progress] Terminate button clicked - exiting program")
        self.dialog.destroy()
        self.dialog.quit()
        sys.exit(1)

    def _close(self):
        self._running = False
        self.dialog.destroy()
        self.dialog.quit()


# ============================================================
# Backup & Restore
# ============================================================

def _verify_backup_integrity(temp_dir, archive_roots):
    """Verify that the backup in temp_dir matches the source directories.
    Checks that each expected subdirectory exists and has at least one file."""
    print(f"[Backup] Verifying backup integrity in: {temp_dir}")
    # Get source username for path translation to match snapshot paths
    source_username = load_config().get("source_username", "") if CONFIG_FILE.exists() else ""
    for root in archive_roots:
        rel = get_relative_to_c(root)
        if rel is None:
            continue
        # Translate path to match how it was stored in snapshot (using source username)
        translated_rel = _translate_snapshot_rel(rel, source_username)
        backup_path = temp_dir / translated_rel
        if not backup_path.exists():
            print(f"[Backup] Verification FAILED: {backup_path} does not exist")
            return False
        # Check that the directory is not empty
        items = list(os.scandir(backup_path))
        if not items:
            print(f"[Backup] Verification FAILED: {backup_path} is empty")
            return False
        print(f"[Backup]   Verified: {backup_path} ({len(items)} items)")
    print("[Backup] Backup integrity verification PASSED")
    return True


def do_backup(archive_roots):
    print(f"[Backup] Starting backup process with {len(archive_roots)} archive roots: {archive_roots}")
    try:
        if not archive_roots:
            print("[Backup] No archive roots provided, backup aborted")
            return False, tr("backup_no_roots")

        # Step 1: Clean up any leftover temp directory from a previous failed backup
        if SNAPSHOT_TEMP_DIR.exists():
            print(f"[Backup] Cleaning up leftover temp directory: {SNAPSHOT_TEMP_DIR}")
            shutil.rmtree(SNAPSHOT_TEMP_DIR)

        # Step 2: Copy to temp directory first
        print(f"[Backup] Copying to temp directory: {SNAPSHOT_TEMP_DIR}")
        copied_count = 0
        for root in archive_roots:
            src_path = Path(root)
            print(f"[Backup] Processing root: {root}")
            if not src_path.exists():
                print(f"[Backup] Source directory does not exist, skipping: {root}")
                continue

            rel = get_relative_to_c(root)
            if rel is None:
                print(f"[Backup] Cannot get relative path for: {root}, skipping")
                continue

            # Translate path to use source username for snapshot storage
            source_username = load_config().get("source_username", "") if CONFIG_FILE.exists() else ""
            translated_rel = _translate_snapshot_rel(rel, source_username)
            temp_dest = SNAPSHOT_TEMP_DIR / translated_rel
            # Ensure all parent directories exist before copying
            temp_dest.mkdir(parents=True, exist_ok=True)
            print(f"[Backup] Copying: {src_path} -> {temp_dest}")

            # Use \\?\ prefix to bypass Windows MAX_PATH (260 character) limit
            src_long = "\\\\?\\" + str(src_path.resolve())
            dst_long = "\\\\?\\" + str(temp_dest.resolve())
            shutil.copytree(src_long, dst_long, dirs_exist_ok=True)
            copied_count += 1
            print(f"[Backup] Successfully copied to temp: {src_path} -> {temp_dest}")

        if copied_count == 0:
            print("[Backup] No archive directories were backed up")
            # Clean up empty temp dir
            if SNAPSHOT_TEMP_DIR.exists():
                shutil.rmtree(SNAPSHOT_TEMP_DIR)
            return False, tr("backup_no_dirs")

        # Step 3: Verify integrity of the temp backup
        print("[Backup] Verifying backup integrity...")
        if not _verify_backup_integrity(SNAPSHOT_TEMP_DIR, archive_roots):
            print("[Backup] Backup verification FAILED, cleaning up temp directory")
            if SNAPSHOT_TEMP_DIR.exists():
                shutil.rmtree(SNAPSHOT_TEMP_DIR)
            return False, tr("backup_failed", error="Backup verification failed - source directories may have been modified during backup")

        # Step 4: Verification passed - atomically replace the old snapshot with the new one
        print("[Backup] Verification passed. Replacing old snapshot with new backup...")
        if SNAPSHOT_DIR.exists():
            print(f"[Backup] Removing old snapshot directory: {SNAPSHOT_DIR}")
            # Use \\?\ prefix to handle long paths
            snap_long = "\\\\?\\" + str(SNAPSHOT_DIR.resolve())
            shutil.rmtree(snap_long)

        print(f"[Backup] Renaming temp directory to snapshot: {SNAPSHOT_TEMP_DIR} -> {SNAPSHOT_DIR}")
        os.rename(str(SNAPSHOT_TEMP_DIR), str(SNAPSHOT_DIR))

        plural = "ies" if copied_count > 1 else "y"
        msg = tr("backup_success", count=copied_count, plural=plural)
        print(f"[Backup] {msg}")
        return True, msg

    except Exception as e:
        print(f"[Backup] Backup failed with exception: {e}")
        # Clean up temp directory on failure
        if SNAPSHOT_TEMP_DIR.exists():
            try:
                shutil.rmtree(SNAPSHOT_TEMP_DIR)
                print(f"[Backup] Cleaned up temp directory after failure: {SNAPSHOT_TEMP_DIR}")
            except:
                pass
        return False, tr("backup_failed", error=str(e))


def do_restore(archive_roots):
    print(f"[Restore] Starting restore process with {len(archive_roots)} archive roots: {archive_roots}")
    try:
        if not archive_roots:
            print("[Restore] No archive roots provided, restore aborted")
            return False, tr("restore_no_roots")

        if not SNAPSHOT_DIR.exists():
            print(f"[Restore] Snapshot directory does not exist: {SNAPSHOT_DIR}")
            return False, tr("restore_no_snapshot")

        # Get source username for path translation
        source_username = load_config().get("source_username", "") if CONFIG_FILE.exists() else ""
        print(f"[Restore] Source username from config: '{source_username}'")

        restored_count = 0
        for root in archive_roots:
            rel = get_relative_to_c(root)
            if rel is None:
                print(f"[Restore] Cannot get relative path for: {root}, skipping")
                continue

            # Translate the snapshot relative path from source username to current username.
            # The snapshot stores paths using the source username (e.g. 'Users\hello word\...'),
            # but on this machine the archive root path contains the current username.
            # We need to look up the snapshot using the translated path.
            translated_rel = _translate_snapshot_rel(rel, source_username)
            snapshot_root = SNAPSHOT_DIR / translated_rel
            print(f"[Restore] Processing root: {root}, snapshot path: {snapshot_root} (translated from '{rel}')")
            if not snapshot_root.exists():
                print(f"[Restore] Snapshot directory does not exist: {snapshot_root}")
                continue

            dest_root = Path(root)
            print(f"[Restore] Restoring: {snapshot_root} -> {dest_root}")

            if dest_root.exists():
                items = list(os.scandir(dest_root))
                print(f"[Restore] Destination exists, clearing {len(items)} items...")
                for item in items:
                    if item.is_dir():
                        shutil.rmtree(item.path)
                    else:
                        os.remove(item.path)
            else:
                dest_root.mkdir(parents=True, exist_ok=True)
                print(f"[Restore] Created destination directory: {dest_root}")

            # Use \\?\ prefix to bypass Windows MAX_PATH (260 character) limit
            src_long = "\\\\?\\" + str(snapshot_root.resolve())
            dst_long = "\\\\?\\" + str(dest_root.resolve())
            print(f"[Restore] Copying with long path prefix: {src_long} -> {dst_long}")
            shutil.copytree(src_long, dst_long, dirs_exist_ok=True)
            restored_count += 1
            print(f"[Restore] Successfully restored: {snapshot_root} -> {dest_root}")

        if restored_count > 0:
            plural = "ies" if restored_count > 1 else "y"
            msg = tr("restore_success", count=restored_count, plural=plural)
            print(f"[Restore] {msg}")
            return True, msg
        else:
            print("[Restore] No archive directories were restored")
            return False, tr("restore_no_dirs")

    except Exception as e:
        print(f"[Restore] Restore failed with exception: {e}")
        return False, tr("restore_failed", error=str(e))


# ============================================================
# Settings Dialog
# ============================================================

class SettingsDialog:
    """Settings dialog - auto save"""

    def __init__(self, config):
        self.config = config
        self.result = None

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("settings_window_title"))
        dialog.geometry("500x400")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 500, 400
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Title
        ttk.Label(main_frame, text=tr("settings_title"),
                  font=("Microsoft YaHei", 14, "bold")).pack(pady=(0, 15))

        # Application info
        info_frame = ttk.LabelFrame(main_frame, text=tr("managed_app"), padding=10)
        info_frame.pack(fill=tk.X, pady=(0, 15))

        game_name = os.path.basename(self.config.get("game_executable_path", "Unknown"))
        game_path = self.config.get("game_executable_path", "Unknown")
        ttk.Label(info_frame, text=tr("process_label", name=game_name),
                  font=("Microsoft YaHei", 10)).pack(anchor=tk.W)
        ttk.Label(info_frame, text=tr("path_label", path=game_path),
                  font=("Microsoft YaHei", 9), foreground="#666666").pack(anchor=tk.W)

        # Archive directories
        archive_roots = self.config.get("archive_root_paths", [])
        if archive_roots:
            ttk.Label(info_frame, text=tr("archive_dir_label", path=archive_roots[0]),
                      font=("Microsoft YaHei", 9), foreground="#0066cc").pack(anchor=tk.W)

        # Settings options
        options_frame = ttk.LabelFrame(main_frame, text=tr("behavior_options"), padding=10)
        options_frame.pack(fill=tk.X, pady=(0, 15))

        self.auto_backup_var = tk.BooleanVar(value=self.config.get("auto_backup", False))
        self.auto_restore_var = tk.BooleanVar(value=self.config.get("auto_restore", False))
        self.four_no_two_direct_var = tk.BooleanVar(value=self.config.get("four_no_two_direct", False))

        cb1 = ttk.Checkbutton(
            options_frame, text=tr("auto_backup"),
            variable=self.auto_backup_var,
            command=lambda: self._on_checkbox_change(dialog)
        )
        cb1.pack(anchor=tk.W, pady=3)

        cb2 = ttk.Checkbutton(
            options_frame, text=tr("auto_restore"),
            variable=self.auto_restore_var,
            command=lambda: self._on_checkbox_change(dialog)
        )
        cb2.pack(anchor=tk.W, pady=3)

        cb3 = ttk.Checkbutton(
            options_frame, text=tr("full_auto"),
            variable=self.four_no_two_direct_var,
            command=lambda: self._on_four_no_two_direct(dialog)
        )
        cb3.pack(anchor=tk.W, pady=3)

        # Tip
        ttk.Label(options_frame,
                  text=tr("settings_tip"),
                  font=("Microsoft YaHei", 8), foreground="#999999").pack(anchor=tk.W, pady=(5, 0))

        # Close button
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text=tr("close"),
                   command=dialog.destroy).pack(side=tk.RIGHT)

        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.mainloop()

    def _on_checkbox_change(self, dialog):
        """Auto save when checkbox changes"""
        print(f"[Settings] Checkbox changed: auto_backup={self.auto_backup_var.get()}, auto_restore={self.auto_restore_var.get()}")
        self.config["auto_backup"] = self.auto_backup_var.get()
        self.config["auto_restore"] = self.auto_restore_var.get()

        # If one is unchecked, Full Auto Mode is automatically unchecked
        if not self.auto_backup_var.get() or not self.auto_restore_var.get():
            self.four_no_two_direct_var.set(False)
            self.config["four_no_two_direct"] = False

        save_config(self.config)

    def _on_four_no_two_direct(self, dialog):
        """When Full Auto Mode is checked, auto-check dependencies"""
        print(f"[Settings] Full Auto Mode toggled: {self.four_no_two_direct_var.get()}")
        if self.four_no_two_direct_var.get():
            self.auto_backup_var.set(True)
            self.auto_restore_var.set(True)
            self.config["auto_backup"] = True
            self.config["auto_restore"] = True
            self.config["four_no_two_direct"] = True
        else:
            self.config["four_no_two_direct"] = False

        save_config(self.config)


# ============================================================
# GUI Dialogs
# ============================================================

class FirstRunDialog:
    """First run configuration dialog"""

    def __init__(self):
        self.selected_path = None
        self.result = None
        self.ignore_blacklist = False
        self.midway_attach = False
        self.skip_analysis = False

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("first_run_title"))
        dialog.geometry("550x440")
        dialog.resizable(False, False)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 550, 440
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("app_title"),
                  font=("Microsoft YaHei", 16, "bold")).pack(pady=(0, 10))

        ttk.Label(main_frame, text=tr("first_run_desc"), wraplength=480, justify="left").pack(pady=(0, 15))

        path_frame = ttk.LabelFrame(main_frame, text=tr("game_process"), padding=10)
        path_frame.pack(fill=tk.X, pady=(0, 15))

        self.path_var = tk.StringVar()
        # Auto-detect default executable in current directory
        default_exe = _find_default_exe()
        if default_exe:
            self.path_var.set(default_exe)
            print(f"[FirstRun] Pre-filled executable path: {default_exe}")
        path_entry = ttk.Entry(path_frame, textvariable=self.path_var, width=50)
        path_entry.pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)

        ttk.Button(path_frame, text=tr("browse"),
                   command=lambda: self._browse_file(dialog)).pack(side=tk.RIGHT)

        # Advanced options
        options_frame = ttk.LabelFrame(main_frame, text=tr("advanced_options"), padding=10)
        options_frame.pack(fill=tk.X, pady=(0, 10))

        self.ignore_blacklist_var = tk.BooleanVar(value=False)
        cb_frame1 = ttk.Frame(options_frame)
        cb_frame1.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(
            cb_frame1,
            text=tr("ignore_blacklist"),
            variable=self.ignore_blacklist_var
        ).pack(side=tk.LEFT)
        ttk.Label(
            cb_frame1,
            text=tr("ignore_blacklist_desc"),
            foreground="#666666",
            font=("Microsoft YaHei", 9)
        ).pack(side=tk.LEFT, padx=(5, 0))

        self.midway_attach_var = tk.BooleanVar(value=False)
        cb_frame2 = ttk.Frame(options_frame)
        cb_frame2.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(
            cb_frame2,
            text=tr("midway_attach"),
            variable=self.midway_attach_var
        ).pack(side=tk.LEFT)
        ttk.Label(
            cb_frame2,
            text=tr("midway_attach_desc"),
            foreground="#666666",
            font=("Microsoft YaHei", 9)
        ).pack(side=tk.LEFT, padx=(5, 0))

        self.skip_analysis_var = tk.BooleanVar(value=False)
        cb_frame3 = ttk.Frame(options_frame)
        cb_frame3.pack(fill=tk.X, pady=2)
        ttk.Checkbutton(
            cb_frame3,
            text=tr("skip_analysis"),
            variable=self.skip_analysis_var
        ).pack(side=tk.LEFT)
        ttk.Label(
            cb_frame3,
            text=tr("skip_analysis_desc"),
            foreground="#666666",
            font=("Microsoft YaHei", 9)
        ).pack(side=tk.LEFT, padx=(5, 0))

        self.info_label = ttk.Label(main_frame, text="", foreground="red")
        self.info_label.pack(pady=(0, 5))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 0))

        ttk.Button(btn_frame, text=tr("confirm_binding"),
                   command=lambda: self._confirm(dialog)).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text=tr("exit"),
                   command=lambda: self._cancel(dialog)).pack(side=tk.RIGHT)

        # Bottom left signature
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(bottom_frame, text=tr("by_hlbq"),
                  font=("Microsoft YaHei", 8), foreground="#999999").pack(side=tk.LEFT)

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._cancel(dialog))
        dialog.mainloop()
        return self.result

    def _browse_file(self, dialog):
        file_path = filedialog.askopenfilename(
            parent=dialog, title=tr("select_exe_error"),
            filetypes=[("Executable", "*.exe"), ("All Files", "*.*")]
        )
        if file_path:
            self.path_var.set(file_path)
            self.info_label.config(text="")

    def _confirm(self, dialog):
        path = self.path_var.get().strip()
        if not path:
            self.info_label.config(text=tr("select_exe_error"))
            return
        if not os.path.isfile(path):
            self.info_label.config(text=tr("file_not_exist"))
            return
        if not path.lower().endswith(".exe"):
            self.info_label.config(text=tr("select_exe_only"))
            return
        self.selected_path = path
        self.ignore_blacklist = self.ignore_blacklist_var.get()
        self.midway_attach = self.midway_attach_var.get()
        self.skip_analysis = self.skip_analysis_var.get()
        self.result = (path, self.ignore_blacklist, self.midway_attach, self.skip_analysis)
        print(f"[FirstRun] User confirmed: exe='{path}', ignore_blacklist={self.ignore_blacklist}, midway_attach={self.midway_attach}, skip_analysis={self.skip_analysis}")
        dialog.destroy()
        dialog.quit()

    def _cancel(self, dialog):
        print("[FirstRun] User cancelled first time setup")
        self.result = None
        dialog.destroy()
        dialog.quit()


class ArchiveRootBindDialog:
    """Archive root directory binding dialog"""

    def __init__(self, analyzed_roots):
        self.analyzed_roots = analyzed_roots
        self.selected_paths = []
        self.result = None

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("bind_title"))
        dialog.geometry("700x540")
        dialog.resizable(True, True)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 700, 540
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("bind_desc_title"),
                  font=("Microsoft YaHei", 14, "bold")).pack(pady=(0, 5))

        ttk.Label(main_frame,
                  text=tr("bind_desc"),
                  wraplength=640, justify="left").pack(pady=(0, 15))

        list_frame = ttk.LabelFrame(main_frame, text=tr("detected_dirs"), padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        canvas = tk.Canvas(list_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind("<Configure>",
                              lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.check_vars = []

        if not self.analyzed_roots:
            ttk.Label(scrollable_frame, text=tr("no_dirs_detected"),
                      foreground="gray").pack(pady=10)
        else:
            for i, root_info in enumerate(self.analyzed_roots):
                var = tk.BooleanVar(value=(i == 0))
                self.check_vars.append(var)

                frame = ttk.Frame(scrollable_frame)
                frame.pack(fill=tk.X, pady=2, padx=5)

                ttk.Checkbutton(frame, text="", variable=var).pack(side=tk.LEFT)
                ttk.Label(frame, text=root_info["name"],
                          font=("Microsoft YaHei", 11, "bold"), foreground="#0066cc").pack(side=tk.LEFT, padx=(5, 10))
                ttk.Label(frame, text=tr("occurrences", count=root_info['count']),
                          foreground="gray").pack(side=tk.LEFT)

        add_frame = ttk.Frame(main_frame)
        add_frame.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(add_frame, text=tr("add_manual"),
                   command=lambda: self._manual_add(dialog)).pack(side=tk.LEFT)
        ttk.Button(add_frame, text=tr("reset"),
                   command=lambda: self._reset(dialog)).pack(side=tk.LEFT, padx=(10, 0))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text=tr("confirm_binding_btn"),
                   command=lambda: self._confirm(dialog)).pack(side=tk.RIGHT, padx=(5, 0))
        ttk.Button(btn_frame, text=tr("skip_later"),
                   command=lambda: self._skip(dialog)).pack(side=tk.RIGHT)

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._skip(dialog))
        dialog.mainloop()
        return self.result

    def _reset(self, dialog):
        """Reset: clear Archive Manager folder, show popup and exit"""
        print("[BindDialog] Reset requested by user")
        if messagebox.askyesno(tr("confirm_reset_title"),
                               tr("confirm_reset_msg"),
                               parent=dialog):
            try:
                if ARCHIVE_MANAGER_DIR.exists():
                    shutil.rmtree(ARCHIVE_MANAGER_DIR)
                    print(f"[BindDialog] Archive Manager directory cleared: {ARCHIVE_MANAGER_DIR}")
                messagebox.showinfo(tr("cleared_title"),
                                    tr("cleared_msg"),
                                    parent=dialog)
                dialog.destroy()
                dialog.quit()
                sys.exit(0)
            except Exception as e:
                print(f"[BindDialog] Failed to clear: {e}")
                messagebox.showerror(tr("error"), tr("clear_failed", error=str(e)), parent=dialog)

    def _manual_add(self, dialog):
        dir_path = filedialog.askdirectory(parent=dialog, title=tr("add_manual"))
        if dir_path and is_c_drive_path(dir_path):
            self.analyzed_roots.append({
                "path": dir_path, "name": Path(dir_path).name,
                "count": 1, "level": 0
            })
            print(f"[BindDialog] Manually added directory: {dir_path}")
            messagebox.showinfo(tr("info"), tr("added_dir", path=dir_path))
            dialog.destroy()
            dialog.quit()
            self.show()
        elif dir_path:
            messagebox.showwarning(tr("warning"), tr("only_c_drive"))

    def _confirm(self, dialog):
        selected = []
        for i, var in enumerate(self.check_vars):
            if var.get() and i < len(self.analyzed_roots):
                selected.append(self.analyzed_roots[i]["path"])
        if not selected:
            messagebox.showwarning(tr("warning"), tr("select_at_least_one"))
            return
        self.selected_paths = selected
        self.result = selected
        print(f"[BindDialog] User confirmed binding: {selected}")
        dialog.destroy()
        dialog.quit()

    def _skip(self, dialog):
        print("[BindDialog] User skipped binding")
        self.result = []
        dialog.destroy()
        dialog.quit()


class StartupDialog:
    """Pre-launch dialog - 5 second countdown"""

    def __init__(self, config):
        self.config = config
        self.result = None

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("app_title"))
        dialog.geometry("500x230")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 500, 230
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("launch_game"),
                  font=("Microsoft YaHei", 26, "bold")).pack(pady=(0, 10))

        self.countdown_var = tk.StringVar(value=tr("launching_in", seconds=5))
        ttk.Label(main_frame, textvariable=self.countdown_var,
                  font=("Microsoft YaHei", 18), foreground="#666666").pack(pady=(0, 15))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        style = ttk.Style()
        style.configure("Big.TButton", padding=(30, 15))

        ttk.Button(btn_frame, text=tr("run_program"), style="Big.TButton",
                   command=lambda: self._run(dialog)).pack(side=tk.RIGHT, padx=(15, 15))
        ttk.Button(btn_frame, text=tr("open_settings"), style="Big.TButton",
                   command=lambda: self._settings(dialog)).pack(side=tk.LEFT, padx=(15, 0))

        self.countdown = 5
        self._start_countdown(dialog)

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._close(dialog))
        dialog.mainloop()
        return self.result

    def _start_countdown(self, dialog):
        if self.countdown > 0:
            self.countdown_var.set(tr("launching_in", seconds=self.countdown))
            print(f"[StartupDialog] Countdown: {self.countdown}")
            self.countdown -= 1
            dialog.after(1000, lambda: self._start_countdown(dialog))
        else:
            print("[StartupDialog] Countdown finished, auto-launching")
            self.result = "run"
            dialog.destroy()
            dialog.quit()

    def _run(self, dialog):
        print("[StartupDialog] User clicked Run")
        self.result = "run"
        dialog.destroy()
        dialog.quit()

    def _settings(self, dialog):
        print("[StartupDialog] User clicked Settings")
        self.result = "settings"
        dialog.destroy()
        dialog.quit()

    def _close(self, dialog):
        print("[StartupDialog] User closed dialog")
        self.result = None
        dialog.destroy()
        dialog.quit()


class ArchiveMissingDialog:
    """Archive directory missing prompt dialog"""

    def __init__(self, missing_roots):
        self.missing_roots = missing_roots
        self.result = None

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("missing_title"))
        dialog.geometry("500x230")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 500, 230
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("missing_title"),
                  font=("Microsoft YaHei", 14, "bold"), foreground="red").pack(pady=(0, 10))

        paths_text = ""
        for root in self.missing_roots:
            if len(root) > 60:
                display_root = root[:30] + "..." + root[-27:]
            else:
                display_root = root
            paths_text += f"  {display_root}\n"

        ttk.Label(main_frame, text=tr("missing_desc", paths=paths_text),
                  wraplength=440, justify="left").pack(pady=(0, 15))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        style = ttk.Style()
        style.configure("Big.TButton", padding=(30, 15))

        ttk.Button(btn_frame, text=tr("restore_and_run"), style="Big.TButton",
                   command=lambda: self._restore(dialog)).pack(side=tk.RIGHT, padx=(15, 15))
        ttk.Button(btn_frame, text=tr("run_directly"), style="Big.TButton",
                   command=lambda: self._direct(dialog)).pack(side=tk.LEFT, padx=(15, 0))

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._close(dialog))
        dialog.mainloop()
        return self.result

    def _restore(self, dialog):
        print("[ArchiveMissing] User chose Restore & Run")
        self.result = "restore"
        dialog.destroy()
        dialog.quit()

    def _direct(self, dialog):
        print("[ArchiveMissing] User chose Run Directly")
        self.result = "direct"
        dialog.destroy()
        dialog.quit()

    def _close(self, dialog):
        print("[ArchiveMissing] User closed dialog")
        self.result = None
        dialog.destroy()
        dialog.quit()


class SizeMismatchDialog:
    """Archive size mismatch prompt dialog - shown when C: drive size != snapshot size"""

    def __init__(self, live_size_str, snap_size_str):
        self.live_size_str = live_size_str
        self.snap_size_str = snap_size_str
        self.result = None

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("size_mismatch_title"))
        dialog.geometry("520x280")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 520, 280
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("size_mismatch_title"),
                  font=("Microsoft YaHei", 14, "bold"), foreground="orange").pack(pady=(0, 10))

        desc = tr("size_mismatch_desc",
                  live_size=self.live_size_str,
                  snap_size=self.snap_size_str)
        ttk.Label(main_frame, text=desc,
                  wraplength=460, justify="left").pack(pady=(0, 15))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        style = ttk.Style()
        style.configure("Big.TButton", padding=(20, 12))

        ttk.Button(btn_frame, text=tr("restore_and_run"), style="Big.TButton",
                   command=lambda: self._restore(dialog)).pack(side=tk.RIGHT, padx=(8, 8))
        ttk.Button(btn_frame, text=tr("run_directly"), style="Big.TButton",
                   command=lambda: self._direct(dialog)).pack(side=tk.RIGHT, padx=(8, 8))
        ttk.Button(btn_frame, text=tr("terminate_run"), style="Big.TButton",
                   command=lambda: self._terminate(dialog)).pack(side=tk.LEFT, padx=(8, 8))

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._close(dialog))
        dialog.mainloop()
        return self.result

    def _restore(self, dialog):
        print("[SizeMismatch] User chose Restore & Run")
        self.result = "restore"
        dialog.destroy()
        dialog.quit()

    def _direct(self, dialog):
        print("[SizeMismatch] User chose Run Directly")
        self.result = "direct"
        dialog.destroy()
        dialog.quit()

    def _terminate(self, dialog):
        print("[SizeMismatch] User chose Terminate")
        self.result = "terminate"
        dialog.destroy()
        dialog.quit()

    def _close(self, dialog):
        print("[SizeMismatch] User closed dialog")
        self.result = None
        dialog.destroy()
        dialog.quit()


# ============================================================
# Main Program Logic
# ============================================================

class GameArchiveManager:
    def __init__(self):
        self.config = None
        self.monitor = None
        self.game_process_name = ""
        self.game_exe_path = ""
        self.game_pid = None
        self.archive_bound = False

    def initialize(self):
        print("[Main] Initializing Game Archive Manager...")
        ARCHIVE_MANAGER_DIR.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"[Main] Directories ensured: {ARCHIVE_MANAGER_DIR}, {SNAPSHOT_DIR}")

        self.config = load_config()

        if self.config is None:
            print("[Main] No existing config, entering first time setup")
            return self._first_run_setup()
        else:
            self.game_process_name = self.config.get("game_process_name", "")
            self.game_exe_path = self.config.get("game_executable_path", "")
            self.archive_bound = bool(self.config.get("archive_root_paths", []))
            print(f"[Main] Config loaded: process='{self.game_process_name}', archive_bound={self.archive_bound}")
            return self._normal_startup()

    def _first_run_setup(self):
        print("[Main] Starting first time setup...")
        dialog = FirstRunDialog()
        result = dialog.show()

        if result is None:
            print("[Main] User cancelled first time setup")
            return False

        # result is now a tuple (exe_path, ignore_blacklist, midway_attach, skip_analysis)
        exe_path = result[0]
        ignore_blacklist = result[1]
        midway_attach = result[2]
        skip_analysis = result[3]
        process_name = os.path.basename(exe_path)
        print(f"[Main] First time setup result: exe='{exe_path}', process='{process_name}'")

        # Auto-detect language and save to config
        detected_lang = get_language()

        config = {
            "game_process_name": process_name,
            "game_executable_path": exe_path,
            "first_run_complete": True,
            "archive_root_paths": [],
            "last_backup_time": "",
            "exclude_paths": DEFAULT_EXCLUDE_PATHS,
            "auto_backup": False,
            "auto_restore": False,
            "four_no_two_direct": False,
            "ignore_blacklist": ignore_blacklist,
            "midway_attach": midway_attach,
            "skip_analysis": skip_analysis,
            "language": detected_lang,
            "source_username": _get_current_username(),
            "game_executable_fallback": True,
        }
        save_config(config)

        self.game_process_name = process_name
        self.game_exe_path = exe_path
        self.config = config

        messagebox.showinfo(
            tr("config_complete_title"),
            tr("config_complete_msg", process_name=process_name)
        )

        # Launch game directly after first binding
        self._launch_game()
        return True

    def _normal_startup(self):
        """Normal startup flow"""
        archive_roots = self.config.get("archive_root_paths", [])
        four_no_two = self.config.get("four_no_two_direct", False)
        auto_restore = self.config.get("auto_restore", False)
        source_username = self.config.get("source_username", "")

        print(f"[Main] Normal startup: archive_roots={archive_roots}, four_no_two={four_no_two}, auto_restore={auto_restore}")
        print(f"[Main] Source username from config: '{source_username}', current username: '{_get_current_username()}'")

        # Translate archive roots from source username to current username if needed
        if source_username and source_username != _get_current_username():
            translated_roots = []
            for root in archive_roots:
                translated = _translate_archive_root(root, source_username)
                translated_roots.append(translated)
            print(f"[Main] Translated archive roots: {translated_roots}")
            archive_roots = translated_roots
            # Update self.config in memory so subsequent operations (backup/restore) use translated paths
            # Do NOT save to config file - the config file should keep the original source paths
            # for cross-machine compatibility
            self.config["archive_root_paths"] = translated_roots
            print(f"[Main] Updated config in memory with translated archive roots (not saved to file)")

        if not archive_roots:
            print("[Main] No archive roots bound, launching game directly")
            return self._launch_game()

        # Check if main directories exist
        missing_roots = []
        for root in archive_roots:
            if not os.path.exists(root):
                missing_roots.append(root)
                print(f"[Main] Missing archive root: {root}")

        if missing_roots:
            print(f"[Main] {len(missing_roots)} archive root(s) missing")
            if four_no_two:
                # Full Auto Mode: auto restore, auto close, launch directly
                print("[Main] Full Auto Mode: auto-restoring...")
                progress = ProgressDialog(
                    tr("restoring_archive"), do_restore, [archive_roots],
                    auto_close=True
                )
                progress.show()
                if progress._closed:
                    return False
                print("[Main] Restore complete, launching game...")
                return self._launch_game()
            elif auto_restore:
                # Auto restore: show progress window, manual close, then launch
                print("[Main] Auto Restore mode: restoring...")
                progress = ProgressDialog(
                    tr("restoring_archive"), do_restore, [archive_roots],
                    auto_close=False
                )
                progress.show()
                if progress._closed:
                    return False
                print("[Main] Restore complete, launching game...")
                return self._launch_game()
            else:
                dialog = ArchiveMissingDialog(missing_roots)
                result = dialog.show()

                if result is None:
                    return False
                elif result == "restore":
                    print("[Main] User chose Restore & Run")
                    progress = ProgressDialog(tr("restoring_archive"), do_restore, [archive_roots])
                    progress.show()
                    if progress._closed:
                        return False
                    return self._launch_game()
                else:
                    print("[Main] User chose Run Directly")
                    return self._launch_game()
        else:
            # All archive roots exist on C: drive
            # Calculate and compare sizes before showing startup dialog
            print("[Main] All archive roots exist on C: drive. Checking size consistency...")

            # Calculate live size of all archive roots on C: drive
            live_total = 0
            for root in archive_roots:
                if os.path.exists(root):
                    size = _calculate_dir_size(root)
                    live_total += size
                    print(f"[SizeCheck] Live directory '{root}': {_format_size(size)}")

            # Calculate snapshot size from backup
            snap_total = 0
            if SNAPSHOT_DIR.exists():
                source_username = self.config.get("source_username", "")
                for root in archive_roots:
                    rel = get_relative_to_c(root)
                    if rel:
                        # Translate path to match how it was stored in snapshot (using source username)
                        translated_rel = _translate_snapshot_rel(rel, source_username)
                        snap_path = SNAPSHOT_DIR / translated_rel
                        if snap_path.exists():
                            size = _calculate_dir_size(str(snap_path))
                            snap_total += size
                            print(f"[SizeCheck] Snapshot directory '{snap_path}': {_format_size(size)}")

            live_str = _format_size(live_total)
            snap_str = _format_size(snap_total)
            print(f"[SizeCheck] Live total: {live_str}, Snapshot total: {snap_str}")

            if live_total != snap_total:
                print(f"[SizeCheck] Size MISMATCH detected! Live={live_str}, Snapshot={snap_str}")
                dialog = SizeMismatchDialog(live_str, snap_str)
                result = dialog.show()

                if result is None:
                    print("[SizeCheck] User closed SizeMismatch dialog, terminating")
                    return False
                elif result == "restore":
                    print("[SizeCheck] User chose Restore & Run")
                    progress = ProgressDialog(tr("restoring_archive"), do_restore, [archive_roots])
                    progress.show()
                    if progress._closed:
                        return False
                    return self._launch_game()
                elif result == "direct":
                    print("[SizeCheck] User chose Run Directly")
                    return self._launch_game()
                else:
                    print("[SizeCheck] User chose Terminate")
                    return False
            else:
                print(f"[SizeCheck] Sizes match ({live_str}). Proceeding to startup dialog.")

            if four_no_two:
                # Full Auto Mode: archives exist on C:, launch directly
                print("[Main] Full Auto Mode: archives exist, launching game directly")
                return self._launch_game()
            else:
                dialog = StartupDialog(self.config)
                result = dialog.show()

                if result is None:
                    return False
                elif result == "settings":
                    print("[Main] User opened settings")
                    SettingsDialog(self.config).show()
                    return False
                else:
                    return self._launch_game()

    def _launch_game(self):
        print(f"[Launch] Launching game: exe='{self.game_exe_path}'")
        if not self.game_exe_path or not os.path.isfile(self.game_exe_path):
            print(f"[Launch] Game executable not found: {self.game_exe_path}")
            # Try fallback: look for the same filename in the current tool directory
            fallback_enabled = self.config.get("game_executable_fallback", True)
            fallback_path = ""
            if fallback_enabled and self.game_exe_path:
                exe_name = os.path.basename(self.game_exe_path)
                candidate = TOOL_DIR / exe_name
                if candidate.is_file():
                    fallback_path = str(candidate)
                    print(f"[Launch] Fallback found: {fallback_path}")
                    # Update config in memory only - do NOT save to file
                    # The config file should keep the original source paths for cross-machine compatibility
                    self.game_exe_path = fallback_path
                    self.config["game_executable_path"] = fallback_path
                    print(f"[Launch] Config updated in memory with fallback path (not saved to file)")
            if not fallback_path:
                print(f"[Launch] No fallback found, showing error and reconfiguring")
                messagebox.showerror(
                    tr("launch_error_title"),
                    tr("launch_error_msg", path=self.game_exe_path)
                )
                if CONFIG_FILE.exists():
                    os.remove(CONFIG_FILE)
                    print("[Launch] Config file removed due to missing executable")
                return self._first_run_setup()

        try:
            process = subprocess.Popen(
                [self.game_exe_path],
                cwd=os.path.dirname(self.game_exe_path),
                shell=True
            )
            self.game_pid = process.pid
            print(f"[Launch] Game launched successfully, PID: {self.game_pid}")
        except Exception as e:
            print(f"[Launch] Failed to launch game: {e}")
            messagebox.showerror(
                tr("launch_failed_title"),
                tr("launch_failed_msg", error=str(e))
            )
            return False

        exclude_paths = self.config.get("exclude_paths", DEFAULT_EXCLUDE_PATHS)
        midway_attach = self.config.get("midway_attach", False)

        self.monitor = CDriveMonitor(exclude_paths=exclude_paths, midway_attach=midway_attach)
        self.monitor.start()
        print("[Launch] C: drive monitoring started")

        self._wait_for_game_exit()
        return True

    def _wait_for_game_exit(self):
        process_name = self.game_process_name
        print(f"[Monitor] Waiting for game process '{process_name}' to exit...")

        while True:
            pid = get_process_pid_by_name(process_name, verbose=False)
            if pid is None:
                break
            time.sleep(2)

        print(f"[Monitor] Game process '{process_name}' has exited")

        if self.monitor:
            self.monitor.stop()
            print("[Monitor] C: drive monitor stopped")

        archive_roots = self.config.get("archive_root_paths", [])

        if not self.archive_bound:
            new_paths = self.monitor.get_new_paths() if self.monitor else []
            print(f"[Monitor] Collected {len(new_paths)} new paths during game session")
            c_drive_paths = [p for p in new_paths if is_c_drive_path(p)]
            print(f"[Monitor] {len(c_drive_paths)} paths are on C: drive")
            if c_drive_paths:
                self._bind_archive_roots(c_drive_paths)
        else:
            print("[Monitor] Archive already bound, handling backup...")
            self._handle_backup()

    def _bind_archive_roots(self, paths):
        skip_analysis = self.config.get("skip_analysis", False)
        ignore_blacklist = self.config.get("ignore_blacklist", False)

        print(f"[Bind] Binding archive roots from {len(paths)} paths, skip_analysis={skip_analysis}")

        if skip_analysis:
            # Skip analysis: just deduplicate and list directly
            print("[Bind] Skip analysis mode: deduplicating and listing directly...")
            unique_paths = set()
            for p in paths:
                rel = get_relative_to_c(p)
                if rel:
                    unique_paths.add(str(rel))
            analyzed = []
            for up in sorted(unique_paths):
                full = "C:\\" + up
                analyzed.append({
                    "path": full,
                    "name": Path(full).name,
                    "count": 1,
                    "level": 0
                })
            print(f"[Bind] Deduplication complete, {len(analyzed)} directories")
        else:
            print("[Bind] Analyzing archive directories...")
            analyzed = analyze_paths(paths, ignore_blacklist=ignore_blacklist)
            print(f"[Bind] Analysis complete, found {len(analyzed)} candidate directories")
            for a in analyzed:
                print(f"[Bind]   - {a['path']} (occurrences: {a['count']})")

        dialog = ArchiveRootBindDialog(analyzed)
        selected = dialog.show()

        if selected is None:
            print("[Bind] User skipped archive directory binding.")
            return

        if selected:
            self.config["archive_root_paths"] = selected
            save_config(self.config)
            self.archive_bound = True
            print(f"[Bind] Archive roots bound: {selected}")
            self._handle_backup()
        else:
            print("[Bind] User did not select any archive directory.")

    def _handle_backup(self):
        """Handle backup flow"""
        archive_roots = self.config.get("archive_root_paths", [])
        auto_backup = self.config.get("auto_backup", False)
        four_no_two = self.config.get("four_no_two_direct", False)

        print(f"[Backup] Handling backup: auto_backup={auto_backup}, four_no_two={four_no_two}")

        if not archive_roots:
            print("[Backup] No archive roots bound, skipping backup.")
            return

        if four_no_two:
            # Full Auto Mode: backup directly, auto close
            print("[Backup] Full Auto Mode: backing up with auto-close...")
            progress = ProgressDialog(
                tr("backing_up_archive"), do_backup, [archive_roots],
                auto_close=True
            )
            progress.show()
            if progress.result:
                self.config["last_backup_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                print(f"[Backup] Backup completed, last_backup_time updated in memory: {self.config['last_backup_time']}")
        elif auto_backup:
            # Auto backup: backup directly, show window, manual close
            print("[Backup] Auto Backup mode: backing up...")
            progress = ProgressDialog(
                tr("backing_up_archive"), do_backup, [archive_roots],
                auto_close=False
            )
            progress.show()
            if progress.result:
                self.config["last_backup_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                print(f"[Backup] Backup completed, last_backup_time updated in memory: {self.config['last_backup_time']}")
        else:
            # Ask user whether to backup
            print("[Backup] Prompting user for backup confirmation...")
            dialog = BackupConfirmDialog(archive_roots)
            should_backup = dialog.show()

            if should_backup:
                print("[Backup] User confirmed backup")
                progress = ProgressDialog(tr("backing_up_archive"), do_backup, [archive_roots])
                progress.show()
                if progress.result:
                    self.config["last_backup_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    print(f"[Backup] Backup completed, last_backup_time updated in memory: {self.config['last_backup_time']}")
            else:
                print("[Backup] User declined backup")

    def run(self):
        print("[Main] Game Archive Manager starting...")
        if not self.initialize():
            print("[Main] Initialization incomplete, exiting")
            return

        if self.config and not self.config.get("first_run_complete", False):
            print("[Main] First run not completed, exiting")
            return

        print("[Main] Game Archive Manager finished.")


class BackupConfirmDialog:
    """Backup confirmation dialog"""

    def __init__(self, archive_roots):
        self.archive_roots = archive_roots
        self.result = False

    def show(self):
        dialog = tk.Tk()
        dialog.title(tr("backup_title"))
        dialog.geometry("500x230")
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        set_window_icon(dialog)

        dialog.update_idletasks()
        w, h = 500, 230
        x = (dialog.winfo_screenwidth() // 2) - (w // 2)
        y = (dialog.winfo_screenheight() // 2) - (h // 2)
        dialog.geometry(f"{w}x{h}+{x}+{y}")

        main_frame = ttk.Frame(dialog, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text=tr("backup_question"),
                  font=("Microsoft YaHei", 14, "bold")).pack(pady=(0, 10))

        ttk.Label(main_frame, text=tr("backup_desc"),
                  font=("Microsoft YaHei", 10), foreground="#666666",
                  wraplength=440, justify="center").pack(pady=(0, 20))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))

        style = ttk.Style()
        style.configure("Big.TButton", padding=(30, 15))

        ttk.Button(btn_frame, text=tr("backup_archive"), style="Big.TButton",
                   command=lambda: self._backup(dialog)).pack(side=tk.RIGHT, padx=(15, 15))
        ttk.Button(btn_frame, text=tr("dont_backup"), style="Big.TButton",
                   command=lambda: self._skip(dialog)).pack(side=tk.LEFT, padx=(15, 0))

        dialog.protocol("WM_DELETE_WINDOW", lambda: self._skip(dialog))
        dialog.mainloop()
        return self.result

    def _backup(self, dialog):
        print("[BackupConfirm] User chose to backup")
        self.result = True
        dialog.destroy()
        dialog.quit()

    def _skip(self, dialog):
        print("[BackupConfirm] User chose not to backup")
        self.result = False
        dialog.destroy()
        dialog.quit()


def main():
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
    except:
        is_admin = False

    if not is_admin:
        try:
            ctypes.windll.shell32.ShellExecuteW(
                None, "runas", sys.executable, " ".join(sys.argv), None, 1
            )
            sys.exit(0)
        except:
            pass

    print("=" * 50)
    print("Game Archive Manager")
    print("=" * 50)
    print()

    manager = GameArchiveManager()
    manager.run()

    print()
    print("Program exited.")


if __name__ == "__main__":
    main()
