# -*- coding: utf-8 -*-
"""
Dota Checker (бывший Dota 2 Companion, external) — без внедрения в игру и без чтения памяти.

Вкладки:
  Лобби      — все 10 игроков текущей катки (Steam Web API: твой сервер -> GetRealtimeStats),
               герой, ранг, винрейт, встречались ли раньше, стоимость инвентаря в $ (LZT).
  Инвентарь  — сканер любого Steam-профиля через lzt.market (Dota 2, CS2, TF2, Rust, Steam).
  Перевод    — ручной переводчик: пишешь по-русски — получаешь фразу на любом языке (в т.ч. китайском),
               вставляешь чужое сообщение — получаешь перевод на русский.
  Саундпад   — звуки в микрофон через виртуальный кабель (VB-Cable) + в наушники,
               глобальные горячие клавиши, не перехватывает мышь у Dota.
  Биндер     — фразы на клавиши/колесо мыши (пишет cfg Dota, клавиши работают в игре).

Запуск диагностики: python dota_companion.py --diag  (пишет diag.txt рядом с программой)
"""

import base64
import hashlib
import hmac
import json
import secrets
import subprocess
import os
from concurrent.futures import ThreadPoolExecutor
import queue
import re
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

APP_NAME = "Dota Checker"
APP_VERSION = "5.0"
APP_NOTES = "Dota Checker: новая иконка и живой логотип, вкладка «Мета» (герои по позициям, билды с минутами и прокачкой), редактор быстрых фраз, оверлеи тянутся за шапку"
SND_EXT = (".wav", ".mp3", ".ogg", ".flac")
HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))  # настройки и кэш
RES = HERE if os.path.exists(os.path.join(HERE, "ui.html")) else getattr(sys, "_MEIPASS", HERE)  # ui.html и иконки
CONFIG_PATH = os.path.join(HERE, "config.json")
PROFILE_PATH = os.path.join(HERE, "profile.json")   # локальный профиль: ник + хэш пароля
CACHE_PATH = os.path.join(HERE, "cache.json")
LOG_PATH = os.path.join(HERE, "companion.log")
SOUNDS_DIR = os.path.join(HERE, "sounds")
BACKUP_DIR = os.path.join(HERE, "backups")
HIST_PATH = os.path.join(HERE, "Игроки.txt")
MATCHES_PATH = os.path.join(HERE, "matches.json")
PROMPT_PATH = os.path.join(HERE, "translator_prompt.txt")
PROMPT_DEFAULT = os.path.join(RES if "RES" in globals() else HERE, "translator_prompt_default.txt")
APP_FILES = ("dota_companion.py", "ui.html", "skin.js", "overlay.html", "overlay_lobby.html", "translator.html", "quick.html", "overlay_theme.css", "ds.css", "coach.js", "logo.js", "translator_prompt.txt", "translator_prompt_default.txt")
KEEP_VERSIONS = 6                     # текущая + 5 прошлых
STEAM64_BASE = 76561197960265728
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DotaCompanion/2.1"

MEDALS = {1: "Рекрут", 2: "Страж", 3: "Рыцарь", 4: "Герой",
          5: "Легенда", 6: "Властелин", 7: "Божество", 8: "Титан"}
LZT_APPS = {"Dota 2": 570, "CS2": 730, "TF2": 440, "Rust": 252490, "Steam": 753, "PUBG": 578080}

DEFAULT_CONFIG = {
    "dota_path": "",
    "my_account_id": 0,
    "steam_api_key": "",       # https://steamcommunity.com/dev/apikey (бесплатно)
    "lzt_token": "",           # lzt.market -> Настройки -> API (scope market)
    "real_factor": 0.70,       # реальная цена продажи ≈ прайс × коэффициент (сторонние рынки дешевле прайса)
    "target_lang": "ru",
    "reply_lang": "en",
    "sounds_dir": "",          # папка с фразами (mp3/wav/ogg)
    "sound_device": "",        # выход в микрофон (CABLE Input)
    "monitor_device": "",      # твои наушники
    "voice_passthrough": True, # пускать мой микрофон в кабель (голос + фразы вместе)
    "voice_input": "",         # мой настоящий микрофон (пусто = системный по умолчанию)
    "voice_volume": 1.0,
    "sound_volume": 0.8,
    "monitor_volume": 0.5,
    "sound_hotkeys": {},       # имя файла -> "Ctrl+Num1"
    "stop_hotkey": "Ctrl+Num0",
    "ovl_keys": {"toggle": "F6", "play": "F7", "prev": "PageUp", "next": "PageDown"},   # оверлей саундпада
    "ovl_sel": "",             # выбранная в оверлее фраза
    "ovl_collapsed": False,
    "ovl_xy": None,
    "ovl_alpha": 1.0,         # непрозрачность оверлея (0.35…1)
    "lob_key": "F9",           # оверлей лобби: показать/скрыть
    "lob_alpha": 1.0,
    "lob_xy": None,
    "lob_collapsed": False,
    "lob_auto": True,          # показывать оверлей лобби сам, когда загрузился состав
    "pause_key": "Pause",      # пауза всех биндов саундпада
    "chat_pause": True,        # Enter в Dota открыл чат — бинды на буквах временно отключаются
    "ovl_oneshot": False,      # после «Сказать» выбор снимается
    "qt_key": "Alt+Y",
    "nick_tiers": {"on": True, "blue": 300, "orange": 500, "red": 1000, "gold": 3000},   # цвет ника по стоимости инвентаря, $         # быстрый перевод из буфера — работает и в полноэкранной Dota
    "tr_key": "Alt+T",         # мини-переводчик поверх игры
    "tr_lang": "zh-CN",        # на какой язык переводить свой ответ
    "ui_theme": "dark",
    "ui_bg": "aurora",
    "ui_lux": 0,
    "tr_style": "classic",
    "ui_custom": {},           # свой стиль: акцент, свечение, скругления, шрифт, часы, прозрачность панелей     # вид переводчика: classic / chat / compact / duo / book               # оформление «Люкс»: 0 — выкл, 1 — только стиль, 2 — стиль + HUD
    "buddy": True,             # помощник-чудик в окне программы
    "ai": {"provider": "off", "base": "", "key": "", "model": ""},   # нейросеть для перевода
    "coach_on": True,          # подсказки Капли в оверлее лобби
    "coach": {"bounty": True, "water": True, "power": True, "wisdom": True, "lotus": True, "daynight": False, "stack": False},            # [x, y] — где висит оверлей
    "binds": [],               # [{"key": "mwheelup", "channel": "say", "text": "gg"}]
}

_log_lock = threading.Lock()


def log(*parts):
    line = time.strftime("%H:%M:%S ") + " ".join(str(p) for p in parts)
    line = re.sub(r"(key=)[0-9A-Fa-f]{20,}", r"\1***", line)
    with _log_lock:
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


_SAVE_LOCK = threading.Lock()


def save_json(path, data):
    with _SAVE_LOCK:                     # два потока сразу писали config.json.tmp — WinError 32
        tmp = f"{path}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        for i in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:      # антивирус/индексатор держит файл — пробуем ещё
                time.sleep(0.1 * (i + 1))
        os.replace(tmp, path)


# ------------------------------------------------------------ версии и откат

def _md5(path):
    try:
        with open(path, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except OSError:
        return ""


def list_versions():
    out = []
    if not os.path.isdir(BACKUP_DIR):
        return out
    for d in sorted(os.listdir(BACKUP_DIR), reverse=True):
        dd = os.path.join(BACKUP_DIR, d)
        man = load_json(os.path.join(dd, "version.json"), None)
        if not os.path.isdir(dd) or not isinstance(man, dict) or not man.get("files"):
            continue
        out.append({"id": d, "label": man.get("label") or d, "version": man.get("version", ""), "files": man["files"]})
    return out


def current_sig():
    return {f: _md5(os.path.join(HERE, f)) for f in APP_FILES if os.path.exists(os.path.join(HERE, f))}


def snapshot_version(label=None):
    """При запуске: если файлы программы новые — сохраняем их копию в backups/. Храним последние 6."""
    sig = current_sig()
    if "dota_companion.py" not in sig:
        return None
    vers = list_versions()
    for v in vers:
        if v["files"] == sig:
            return v["id"]                       # такая версия уже сохранена (например, после отката)
    import shutil
    vid = time.strftime("%Y-%m-%d_%H-%M-%S")
    dd = os.path.join(BACKUP_DIR, vid)
    os.makedirs(dd, exist_ok=True)
    for f in sig:
        shutil.copy2(os.path.join(HERE, f), os.path.join(dd, f))
    save_json(os.path.join(dd, "version.json"), {"label": label or APP_NOTES, "version": APP_VERSION, "created": vid, "files": sig})
    for v in list_versions()[KEEP_VERSIONS:]:
        shutil.rmtree(os.path.join(BACKUP_DIR, v["id"]), ignore_errors=True)
    return vid


def rollback_to(vid):
    import shutil
    v = next((x for x in list_versions() if x["id"] == vid), None)
    if not v:
        raise RuntimeError("такой версии нет")
    snapshot_version()                           # на всякий случай сохраняем текущую
    src = os.path.join(BACKUP_DIR, vid)
    for f in APP_FILES:
        sp = os.path.join(src, f)
        if os.path.exists(sp):
            shutil.copy2(sp, os.path.join(HERE, f))
    return v


# ------------------------------------------------------------ история игроков

class PlayerHistory:
    """Все, с кем ты играл. Хранится обычным текстом в «Игроки.txt» — заметки можно править руками."""
    COLS = ("id", "name", "games", "with", "against", "first", "last", "match", "heroes", "note")

    def __init__(self, path):
        self.path, self.lock, self.data, self._mt = path, threading.RLock(), {}, 0
        self.load()

    @staticmethod
    def _clean(v):
        return str("" if v is None else v).replace("|", "/").replace("\n", " ").replace("\r", " ").strip()

    def load(self):
        with self.lock:
            try:
                mt = os.path.getmtime(self.path)
            except OSError:
                return
            if mt == self._mt:
                return
            d = {}
            try:
                with open(self.path, encoding="utf-8-sig") as f:
                    for line in f:
                        if not line.strip() or line.lstrip().startswith("#"):
                            continue
                        parts = [x.strip() for x in line.rstrip("\n").split(" | ")]
                        if not parts[0].isdigit():
                            continue
                        parts += [""] * (len(self.COLS) - len(parts))
                        r = dict(zip(self.COLS, parts))
                        for k in ("games", "with", "against"):
                            r[k] = int(r[k]) if str(r[k]).isdigit() else 0
                        d[int(r["id"])] = r
                self.data, self._mt = d, mt
            except Exception as e:
                log("history load", e)

    def save(self):
        with self.lock:
            rows = sorted(self.data.values(), key=lambda r: r.get("last", ""), reverse=True)
            head = ("# Dota Companion — игроки, с которыми ты уже играл. Файл обычный: заметку (последняя колонка) можно дописать руками.\n"
                    "# ID | ник | игр | вместе | против | первая встреча | последняя | последний матч | герои | заметка\n")
            body = "".join(" | ".join(self._clean(r.get(c, "")) for c in self.COLS) + "\n" for r in rows)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8-sig") as f:
                f.write(head + body)
            os.replace(tmp, self.path)
            try:
                self._mt = os.path.getmtime(self.path)
            except OSError:
                pass

    def get(self, acc):
        self.load()
        with self.lock:
            r = self.data.get(int(acc))
            return dict(r) if r else None

    def add_match(self, players, match_id, me):
        """Записывает всех из матча (кроме тебя). Один матч считается один раз."""
        now = time.strftime("%Y-%m-%d %H:%M")
        my_team = next((p["team"] for p in players if p["account_id"] == me), None)
        changed = False
        with self.lock:
            self.load()
            for p in players:
                acc = p.get("account_id")
                if not acc or acc == me:
                    continue
                r = self.data.get(acc) or {"id": str(acc), "name": "", "games": 0, "with": 0, "against": 0, "first": now,
                                           "last": "", "match": "", "heroes": "", "note": ""}
                if match_id and r.get("match") == str(match_id):
                    continue
                r["games"] += 1
                if my_team:
                    r["with" if p["team"] == my_team else "against"] += 1
                r.update(last=now, match=str(match_id or ""), name=self._clean(p.get("name")) or r["name"])
                self.data[acc] = r
                changed = True
            if changed:
                self.save()

    def set(self, acc, **kw):
        with self.lock:
            self.load()
            r = self.data.get(int(acc))
            if not r:
                return None
            for k, v in kw.items():
                if k == "hero":
                    hs = [h for h in r.get("heroes", "").split(", ") if h and h != v]
                    r["heroes"] = ", ".join(([v] + hs)[:5])
                elif k in ("name", "note"):
                    r[k] = self._clean(v)[:200]
            self.save()
            return dict(r)

    def stats(self):
        self.load()
        with self.lock:
            return {"players": len(self.data), "notes": sum(1 for r in self.data.values() if r.get("note")), "path": self.path}


def clip_set(text):
    """Текст в буфер обмена Windows."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    data = (str(text) + "\0").encode("utf-16-le")
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return False
    try:
        u.EmptyClipboard()
        h = k.GlobalAlloc(0x0002, len(data))
        ptr = k.GlobalLock(h)
        ctypes.memmove(ptr, data, len(data))
        k.GlobalUnlock(h)
        u.SetClipboardData(13, h)
        return True
    finally:
        u.CloseClipboard()


def dib_to_bmp(dib):
    """CF_DIB из буфера Windows → обычный .bmp (добавляем 14-байтовый заголовок файла)."""
    import struct
    if len(dib) < 40:
        raise RuntimeError("битая картинка в буфере")
    bi_size, _, _, _, bitcount, compression = struct.unpack_from("<IiiHHI", dib, 0)
    clr_used = struct.unpack_from("<I", dib, 32)[0]
    colors = clr_used or ((1 << bitcount) if bitcount <= 8 else 0)
    masks = 12 if compression == 3 and bi_size == 40 else 0
    off = 14 + bi_size + masks + 4 * colors
    return b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, off) + dib


def clip_text():
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = wintypes.HANDLE
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    if not u.IsClipboardFormatAvailable(13):
        return ""
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return ""
    try:
        h = u.GetClipboardData(13)
        if not h:
            return ""
        ptr = k.GlobalLock(h)
        try:
            return ctypes.wstring_at(ptr)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def dib_to_png(dib, max_side=1600):
    """Картинка из буфера (CF_DIB, 24/32 бита) → PNG без сторонних библиотек, с уменьшением до max_side."""
    import struct
    import zlib
    if len(dib) < 40:
        raise RuntimeError("битая картинка в буфере")
    bi_size, w, h, _, bpp, comp = struct.unpack_from("<IiiHHI", dib, 0)
    clr = struct.unpack_from("<I", dib, 32)[0]
    if bpp not in (24, 32) or comp not in (0, 3) or w <= 0 or h == 0:
        raise RuntimeError("такой формат картинки не поддерживается — сделай скриншот через Win+Shift+S")
    off = bi_size + (12 if comp == 3 and bi_size == 40 else 0) + 4 * clr
    bottom_up, h = h > 0, abs(h)
    stride = ((w * bpp + 31) // 32) * 4
    if len(dib) < off + stride * h:
        raise RuntimeError("картинка в буфере обрезана")
    k = max(1, -(-max(w, h) // max_side))
    ch = bpp // 8
    w2 = len(range(0, w, k))
    rows = []
    for y in range(0, h, k):
        src_y = (h - 1 - y) if bottom_up else y
        row = dib[off + src_y * stride: off + src_y * stride + w * ch]
        rgb = bytearray(w2 * 3)
        rgb[0::3] = row[2::ch][::k]
        rgb[1::3] = row[1::ch][::k]
        rgb[2::3] = row[0::ch][::k]
        rows.append(b"\x00" + bytes(rgb))
    h2 = len(rows)

    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w2, h2, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b"")
    return png


def clip_image_png():
    d = clip_image()
    dib = base64.b64decode(d.split(",", 1)[1])[14:]
    return "data:image/png;base64," + base64.b64encode(dib_to_png(dib)).decode()


def clip_image():
    """Картинка из буфера обмена (скриншот Win+Shift+S, «Копировать картинку» в браузере) → data:image/bmp."""
    if sys.platform != "win32":
        raise RuntimeError("только в Windows")
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = wintypes.HANDLE
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalSize.restype = ctypes.c_size_t
    k.GlobalSize.argtypes = [wintypes.HGLOBAL]
    if not u.IsClipboardFormatAvailable(8):
        raise RuntimeError("в буфере нет картинки — сделай скриншот: Win+Shift+S")
    for _ in range(10):
        if u.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        raise RuntimeError("буфер обмена занят другой программой")
    try:
        h = u.GetClipboardData(8)
        if not h:
            raise RuntimeError("в буфере нет картинки")
        n = k.GlobalSize(h)
        ptr = k.GlobalLock(h)
        try:
            dib = ctypes.string_at(ptr, n)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()
    return "data:image/bmp;base64," + base64.b64encode(dib_to_bmp(dib)).decode()


def foreground_exe():
    """Имя exe активного окна (dota2.exe и т.п.)."""
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    h = u.GetForegroundWindow()
    pid = wintypes.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    hp = k.OpenProcess(0x1000, False, pid.value)
    if not hp:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = wintypes.DWORD(520)
        if k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        k.CloseHandle(hp)


TYPING_VK = set(range(0x30, 0x3A)) | set(range(0x41, 0x5B)) | set(range(0x60, 0x70)) | {0x20, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0, 0xDB, 0xDC, 0xDD, 0xDE}


def is_typing_key(key):
    """Клавиша без Ctrl/Alt/Win, которая печатает символ — мешает писать в чат."""
    hk = parse_hotkey(key)
    return bool(hk) and not (hk[0] & (1 | 2 | 8)) and hk[1] in TYPING_VK


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(load_json(CONFIG_PATH, {}))
    return cfg


def acc_to_64(acc):
    return int(acc) + STEAM64_BASE


def to_acc(v):
    v = int(v)
    return v - STEAM64_BASE if v > STEAM64_BASE else v


def rank_name(tier, lb=None):
    if not tier:
        return "—"
    medal, stars = divmod(int(tier), 10)
    if medal == 8:
        return f"Титан #{lb}" if lb else "Титан"
    n = MEDALS.get(medal, "?")
    return f"{n} {stars}" if stars else n


GAME_MODES = {1: "All Pick", 2: "Captains Mode", 3: "Random Draft", 4: "Single Draft", 5: "All Random", 12: "Least Played", 16: "Captains Draft",
              18: "Ability Draft", 20: "All Random Deathmatch", 21: "1v1 Mid", 22: "All Pick", 23: "Турбо", 24: "Мутация", 25: "Coaches Challenge"}


class MatchLog:
    """Журнал последних матчей: итоги с OpenDota (не меняются — храним навсегда), снимок лобби (инвентари) и якорь MMR."""

    def __init__(self, path):
        self.path, self.lock = path, threading.RLock()
        self.data = load_json(path, {})
        for k, v in (("details", {}), ("snap", {}), ("anchor", None), ("step", 25), ("own", {})):
            self.data.setdefault(k, v)

    def save(self):
        with self.lock:
            det = self.data["details"]
            if len(det) > 60:                         # храним последние 60 матчей
                for k in sorted(det, key=lambda m: det[m].get("start_time") or 0)[:-60]:
                    det.pop(k, None)
                    self.data["snap"].pop(k, None)
            save_json(self.path, self.data)

    def snap_players(self, mid, players):
        """Снимок лобби этого матча: инвентари, ранги и ники, как их видела программа во время игры."""
        mid = str(mid or "")
        if not mid.isdigit() or not players:
            return False
        new = {str(p["account_id"]): {k: p.get(k) for k in ("inv", "inv_state", "inv_src", "rank", "name", "seen", "panel")} for p in players if p.get("account_id")}
        with self.lock:
            old = self.data["snap"].get(mid) or {}
            merged = dict(old)
            for acc, v in new.items():
                o = old.get(acc) or {}
                if v.get("inv") is None and o.get("inv") is not None:   # не затираем посчитанное ранее
                    v.update(inv=o["inv"], inv_state=o.get("inv_state"), inv_src=o.get("inv_src"))
                merged[acc] = v
            if merged == old:
                return False
            self.data["snap"][mid] = merged
            self.save()
            return True

    def add_own(self, mid, t=None):
        """Матч, который программа видела сама (лобби/лог Dota) — на случай, когда история профиля закрыта для OpenDota."""
        mid = str(mid or "")
        if not mid.isdigit():
            return False
        with self.lock:
            if mid in self.data["own"]:
                return False
            self.data["own"][mid] = {"t": t or time.time()}
            if len(self.data["own"]) > 200:
                for k in sorted(self.data["own"], key=lambda m: self.data["own"][m]["t"])[:-200]:
                    self.data["own"].pop(k, None)
        self.save()
        return True

    def set_inv(self, mid, acc, inv, state):
        with self.lock:
            sp = self.data["snap"].setdefault(str(mid), {})
            sp.setdefault(str(acc), {}).update(inv=inv, inv_state=state)
            self.save()


def now_ok(t):
    return bool(t) and time.time() - t < 3600 * 24


def trim_match(d):
    keep = ("account_id", "personaname", "hero_id", "player_slot", "kills", "deaths", "assists", "net_worth", "gold_per_min", "xp_per_min",
            "last_hits", "denies", "hero_damage", "tower_damage", "hero_healing", "level", "rank_tier", "party_id")
    return {"match_id": d.get("match_id"), "radiant_win": d.get("radiant_win"), "duration": d.get("duration"), "start_time": d.get("start_time"),
            "radiant_score": d.get("radiant_score"), "dire_score": d.get("dire_score"), "game_mode": d.get("game_mode"), "lobby_type": d.get("lobby_type"),
            "players": [{k: x.get(k) for k in keep} for x in d.get("players") or []]}


def mmr_series(matches, anchor, step):
    """MMR после каждого рейтингового матча. Dota не отдаёт MMR наружу, поэтому: ты один раз говоришь, сколько у тебя сейчас,
    а дальше победа = +step, поражение = −step (только рейтинговые игры). matches — от новых к старым."""
    out = {}
    if not anchor or anchor.get("mmr") is None:
        return out
    ranked = [m for m in matches if m.get("lobby_type") == 7 and m.get("win") is not None]
    if not ranked:
        return out
    ids = [str(m["match_id"]) for m in ranked]
    am = str(anchor.get("after") or "")
    if am in ids:
        i0 = ids.index(am)
    else:                                          # якорь поставлен после последней известной игры (или игра старше 15)
        at = anchor.get("time") or 0
        om = next((m for m in matches if str(m.get("match_id")) == am), None) if am else None
        if om:                                     # якорь на нерейтинговой игре — берём её время
            at = (om.get("start_time") or 0) + (om.get("duration") or 0)
        i0 = next((i for i, m in enumerate(ranked) if (m.get("start_time") or 0) + (m.get("duration") or 0) <= at), len(ranked))
    d = lambda m: step if m["win"] else -step
    if i0 < len(ranked):
        out[ids[i0]] = int(anchor["mmr"])
        cur = int(anchor["mmr"])
        for i in range(i0 - 1, -1, -1):                # игры после якоря (они новее) — прибавляем
            cur += d(ranked[i])
            out[ids[i]] = cur
        cur = int(anchor["mmr"])
        for i in range(i0 + 1, len(ranked)):           # игры до якоря — откатываем назад
            cur -= d(ranked[i - 1])
            out[ids[i]] = cur
    else:                                          # все 15 игр сыграны после того, как ты назвал MMR
        cur = int(anchor["mmr"])
        for i in range(len(ranked) - 1, -1, -1):
            cur += d(ranked[i])
            out[ids[i]] = cur
    return out


# ------------------------------------------------------------------ HTTP

class Limiter:
    def __init__(self, interval):
        self.interval, self.last, self.lock = interval, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            d = self.interval - (time.time() - self.last)
            if d > 0:
                time.sleep(d)
            self.last = time.time()


def _err_body(e):
    """Тело ответа с ошибкой — читаемым текстом (бывает сжатым или мусором)."""
    try:
        raw = e.read()[:4000]
    except Exception:
        return ""
    enc = (e.headers.get("Content-Encoding") or "").lower() if getattr(e, "headers", None) else ""
    try:
        if "gzip" in enc or raw[:2] == b"\x1f\x8b":
            import gzip
            raw = gzip.decompress(raw)
        elif "deflate" in enc:
            import zlib
            raw = zlib.decompress(raw)
    except Exception:
        pass
    txt = raw[:300].decode("utf-8", "replace")
    bad = sum(1 for ch in txt if ch == "\ufffd" or (ord(ch) < 32 and ch not in "\r\n\t"))
    return "" if not txt or bad > max(3, len(txt) // 10) else txt


def http_json(url, headers=None, timeout=20, retries=2, limiter=None):
    last = None
    for attempt in range(retries + 1):
        if limiter:
            limiter.wait()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            body = _err_body(e)
            last = f"HTTP {e.code}" + (f": {body}" if body else "")
            if e.code == 429:
                time.sleep(4 * (attempt + 1))
                continue
            if e.code in (400, 401, 403, 404):
                raise RuntimeError(last)
            time.sleep(1.5 * (attempt + 1))
        except Exception as e:
            last = repr(e)
            time.sleep(1.5)
    raise RuntimeError(last or "network error")


# ---------------------------------------------------------- картинки (герои, аватары) через локальный кэш

IMG_DIR = os.path.join(HERE, "img_cache")
IMG_HOSTS = ("steamstatic.com", "akamaihd.net", "steamcommunity.com", "opendota.com")
_CDN = ("cdn.akamai.steamstatic.com", "steamcdn-a.akamaihd.net", "cdn.cloudflare.steamstatic.com", "cdn.steamstatic.com")
_img_lock = threading.Lock()
_img_busy = {}


def img_get(url):
    """Картинка с CDN Steam: один раз скачали — дальше мгновенно с диска. Если один сервер Steam тормозит, пробуем другие."""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or not any(u.hostname and (u.hostname == h or u.hostname.endswith("." + h)) for h in IMG_HOSTS):
        raise RuntimeError("чужой адрес")
    key = hashlib.sha1(url.encode()).hexdigest()
    ext = ".png" if u.path.lower().endswith(".png") else ".jpg"
    fn = os.path.join(IMG_DIR, key + ext)
    if os.path.exists(fn) and os.path.getsize(fn) > 0:
        with open(fn, "rb") as f:
            return f.read(), ext
    with _img_lock:
        ev = _img_busy.get(key)
        mine = ev is None
        if mine:
            ev = _img_busy[key] = threading.Event()
    if not mine:                                   # ту же картинку уже качает другой запрос — ждём его
        ev.wait(20)
        if os.path.exists(fn):
            with open(fn, "rb") as f:
                return f.read(), ext
        raise RuntimeError("не скачалось")
    try:
        cands = [url]
        if "/apps/dota2/" in u.path:
            cands += [f"https://{h}{u.path}" for h in _CDN if h != u.hostname]
        last = None
        for c in cands:
            try:
                req = urllib.request.Request(c, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=8) as r:
                    data = r.read(4_000_000)
                if len(data) < 100:
                    raise RuntimeError("пустой ответ")
                os.makedirs(IMG_DIR, exist_ok=True)
                tmp = fn + f".{threading.get_ident()}.tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, fn)
                return data, ext
            except Exception as e:
                last = e
        raise RuntimeError(f"не скачалось: {last}")
    finally:
        with _img_lock:
            _img_busy.pop(key, None)
        ev.set()


# ---------------------------------------------------------- Steam / Dota пути

def parse_vdf(text):
    tokens = re.findall(r'"((?:[^"\\]|\\.)*)"|([{}])', text)
    root, stack, key, cur = {}, [], None, None
    cur = root
    for s, brace in tokens:
        if brace == "{":
            new = {}
            cur[key] = new
            stack.append(cur)
            cur, key = new, None
        elif brace == "}":
            cur = stack.pop() if stack else root
        elif key is None:
            key = s
        else:
            cur[key] = s.replace("\\\\", "\\")
            key = None
    return root


def find_steam_path():
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                return os.path.normpath(winreg.QueryValueEx(k, "SteamPath")[0])
        except Exception:
            pass
    for p in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
        if os.path.isdir(p):
            return p
    return None


def find_dota_path(steam):
    if not steam:
        return None
    libs = [steam]
    vdf = os.path.join(steam, "steamapps", "libraryfolders.vdf")
    if os.path.isfile(vdf):
        with open(vdf, encoding="utf-8", errors="replace") as f:
            for v in (parse_vdf(f.read()).get("libraryfolders") or {}).values():
                if isinstance(v, dict) and v.get("path"):
                    libs.append(v["path"])
    for lib in libs:
        p = os.path.join(lib, "steamapps", "common", "dota 2 beta", "game", "dota")
        if os.path.isdir(p):
            return os.path.normpath(p)
    return None


def find_my_account(steam):
    vdf = os.path.join(steam or "", "config", "loginusers.vdf")
    if not os.path.isfile(vdf):
        return 0
    with open(vdf, encoding="utf-8", errors="replace") as f:
        users = parse_vdf(f.read()).get("users", {})
    first = None
    for s64, info in users.items():
        if isinstance(info, dict):
            first = first or s64
            if str(info.get("MostRecent", info.get("mostrecent", "0"))) == "1":
                return to_acc(s64)
    return to_acc(first) if first else 0


def read_tail(path, max_bytes=200_000):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        return f.read().decode("utf-8", "replace")


def console_files(dp):
    """console.log + «оторванные» логи матча: во время игры Dota может продолжать писать в console.<ID матча>.log."""
    out = []
    try:
        for n in os.listdir(dp):
            if n == "console.log" or re.fullmatch(r"console\.\d+\.log", n):
                fp = os.path.join(dp, n)
                out.append((os.path.getmtime(fp), os.path.getsize(fp), fp))
    except OSError:
        pass
    return sorted(out)


def read_console(dp, max_bytes=3_000_000):
    """Хвост консоли Dota: если идёт «оторванный» лог матча — склеиваем хвост console.log и его."""
    fs = console_files(dp)
    if not fs:
        return "", None
    newest = fs[-1]
    text = read_tail(newest[2], max_bytes)
    base = os.path.join(dp, "console.log")
    if newest[2] != base and os.path.exists(base):
        text = read_tail(base, max_bytes // 2) + "\n" + text
    return text, newest


_ST_STAMP = re.compile(r"^\d\d/\d\d \d\d:\d\d:\d\d\s+")
_ST_TAG = re.compile(r"^\[[A-Za-z ]+\]\s?")
_ST_ROW = re.compile(r"^\s*(\d+)\s+(BOT|[\d:]+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(\d+)\s+'(.*)'\s*$")


def parse_status(text):
    """Последний вывод команды `status` из консоли Dota (между «----- Status -----» и «#end»).
    Даёт ники всех людей в матче и их слоты, твой слот и ID матча. SteamID там нет."""
    lines = text.splitlines()
    end = None
    for i in range(len(lines) - 1, -1, -1):
        if "#end" in lines[i]:
            end = i
        if "----- Status -----" in lines[i] and end is not None and end > i:
            block, start = lines[i + 1:end], i
            break
    else:
        return None
    r = {"own_slot": None, "humans": None, "bots": None, "match_id": "", "players": [], "line": start}
    for raw in block:
        l = _ST_TAG.sub("", _ST_STAMP.sub("", raw)).strip("\r")
        m = re.match(r"^\s*source\s*:\s*slot\s+(\d+)", l, re.I)
        if m:
            r["own_slot"] = int(m.group(1))
            continue
        m = re.match(r"^\s*players\s*:\s*(\d+)\s+humans?,\s*(\d+)\s+bots?", l, re.I)
        if m:
            r["humans"], r["bots"] = int(m.group(1)), int(m.group(2))
            continue
        m = re.search(r"Lobby MatchID:\s*(\d+)", l, re.I)
        if m:
            r["match_id"] = m.group(1)
            continue
        m = _ST_ROW.match(l)
        if m and m.group(2) != "BOT" and m.group(7).strip():
            r["players"].append({"slot": int(m.group(1)), "name": m.group(7), "state": m.group(5)})
    if not r["players"]:
        return None
    # слоты в status идут по порядку подключения, а не по командам (проверено на настоящем выводе) — команды не угадываем
    for p in r["players"]:
        p["team"] = "Unknown"
        p["me"] = r["own_slot"] is not None and p["slot"] == r["own_slot"]
        p["ally"] = None
    return r


# ---------------------------------------------------------------- -condebug в параметрах запуска Dota

_VDF_TOK = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')


def vdf_add_launch_option(text, flag="-condebug", appid="570"):
    """Дописывает flag в LaunchOptions игры в localconfig.vdf Steam. Возвращает (новый_текст, статус):
    already — уже есть; added — дописан; created — создан блок; notfound — структура не найдена."""
    stack, pending = [], None
    apps_open = app_open = None
    lo_span = lo_val = None
    target = ["software", "valve", "steam", "apps"]
    for m in _VDF_TOK.finditer(text):
        if m.group(2) == "{":
            stack.append((pending or "").lower())
            path = stack[-5:]
            if stack[-4:] == target and apps_open is None:
                apps_open = m.end()
            if path == target + [appid] and app_open is None:
                app_open = m.end()
            pending = None
        elif m.group(2) == "}":
            if stack:
                stack.pop()
            pending = None
        elif pending is None:
            pending = m.group(1)
        else:
            if pending.lower() == "launchoptions" and stack[-5:] == target + [appid] and lo_span is None:
                lo_span, lo_val = m.span(1), m.group(1)
            pending = None
    if lo_span is not None:
        if re.search(r"(^|\s)" + re.escape(flag) + r"(\s|$)", lo_val):
            return text, "already"
        new = (lo_val.rstrip() + " " + flag).strip()
        return text[:lo_span[0]] + new + text[lo_span[1]:], "added"
    if app_open is not None:
        return text[:app_open] + f'\n\t\t\t\t\t\t"LaunchOptions"\t\t"{flag}"' + text[app_open:], "added"
    if apps_open is not None:
        blk = f'\n\t\t\t\t\t"{appid}"\n\t\t\t\t\t{{\n\t\t\t\t\t\t"LaunchOptions"\t\t"{flag}"\n\t\t\t\t\t}}'
        return text[:apps_open] + blk + text[apps_open:], "created"
    return text, "notfound"


def _proc_running(image):
    if sys.platform != "win32":
        return False
    import subprocess
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=8, creationflags=0x08000000)
        return image.lower().encode() in r.stdout.lower()
    except Exception:
        return False


def _localconfigs(steam):
    ud = os.path.join(steam or "", "userdata")
    out = []
    if os.path.isdir(ud):
        for u in os.listdir(ud):
            f = os.path.join(ud, u, "config", "localconfig.vdf")
            if os.path.isfile(f):
                out.append(f)
    return out


def condebug_enabled(steam=None):
    """Есть ли -condebug в параметрах запуска Dota хотя бы у одного аккаунта Steam на этом ПК."""
    for f in _localconfigs(steam or find_steam_path()):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                if vdf_add_launch_option(fh.read())[1] == "already":
                    return True
        except OSError:
            pass
    return False


def fix_condebug(restart_steam=True):
    """Вписывает -condebug в параметры запуска Dota. Steam хранит их в localconfig.vdf и перезаписывает при выходе,
    поэтому на время правки Steam закрываем и потом запускаем снова. Делает резервную копию файла."""
    import subprocess
    steam = find_steam_path()
    if not steam:
        return {"ok": False, "msg": "Не нашёл Steam на этом компьютере"}
    files = _localconfigs(steam)
    if not files:
        return {"ok": False, "msg": "Не нашёл настройки Steam (userdata). Зайди в Steam хотя бы раз и повтори"}
    need = []
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            st = vdf_add_launch_option(fh.read())[1]
        if st in ("added", "created"):
            need.append(f)
    if not need:
        return {"ok": True, "msg": "-condebug уже включён", "changed": 0}
    if _proc_running("dota2.exe"):
        return {"ok": False, "msg": "Сначала закрой Dota 2, потом повтори"}
    steam_exe = os.path.join(steam, "steam.exe")
    was_running = _proc_running("steam.exe")
    if was_running:
        try:
            subprocess.Popen([steam_exe, "-shutdown"], creationflags=0x08000000)
        except Exception as e:
            return {"ok": False, "msg": f"Не получилось закрыть Steam: {e}. Закрой его сам и повтори"}
        for _ in range(60):
            time.sleep(0.5)
            if not _proc_running("steam.exe"):
                break
        else:
            return {"ok": False, "msg": "Steam не закрылся за 30 секунд. Закрой его сам (значок у часов → Выход) и повтори"}
        time.sleep(1.5)
    changed = 0
    for f in need:
        with open(f, encoding="utf-8", errors="replace", newline="") as fh:
            text = fh.read()
        new, st = vdf_add_launch_option(text)
        if st in ("added", "created"):
            try:
                with open(f + ".companion.bak", "w", encoding="utf-8", newline="") as fh:
                    fh.write(text)
                with open(f, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
                changed += 1
            except OSError as e:
                log("condebug", f, e)
    if was_running and restart_steam:
        try:
            subprocess.Popen([steam_exe], creationflags=0x08000000)
        except Exception:
            pass
    if not changed:
        return {"ok": False, "msg": "Не получилось записать настройки Steam"}
    return {"ok": True, "msg": "-condebug включён" + (" — Steam перезапущен" if was_running else ""), "changed": changed}


# --------------------------------------------------------------- данные

# ---------------------------------------------------------- мета: разбор ответов (чистые функции — их легко тестировать)

DEFAULT_PHRASES = ["Привет", "Удачи всем", "Спасибо за игру", "Го мид", "Нужны варды", "Купи варды", "Подожди меня", "Помоги мне",
                   "Извини", "Хорошая игра", "Пушим", "Го смок", "Дай танго", "Отступаем"]


def clean_phrases(items, limit=60):
    out, seen = [], set()
    for x in items or []:
        t = re.sub(r"\s+", " ", str(x or "")).strip()[:140]
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:limit]


POS_NAMES = {1: "Керри", 2: "Мид", 3: "Оффлейн", 4: "Саппорт 4", 5: "Саппорт 5"}


def _fnum(v, d=None):
    try:
        f = float(v)
        return f if f == f else d
    except (TypeError, ValueError):
        return d


def parse_d2pt_list(raw):
    """dota2protracker /api/heroes/list → топ героев на каждую позицию + список всех героев с их позициями."""
    if not isinstance(raw, list) or not raw:
        raise RuntimeError("D2PT: пустая мета")
    pos, heroes = {}, []
    for p in range(1, 6):
        tot = sum(int(h.get(f"pos {p} matches") or 0) for h in raw if isinstance(h, dict))
        floor = max(40, int(tot * 0.0035))           # отсекаем героев, которых почти не берут на эту роль
        rows = []
        for h in raw:
            if not isinstance(h, dict) or h.get("hero_id") is None:
                continue
            m = int(h.get(f"pos {p} matches") or 0)
            r = _fnum(h.get(f"pos {p} d2pt rating"))
            if m < floor or r is None:
                continue
            rows.append({"id": int(h["hero_id"]), "name": h.get("displayName") or h.get("npc") or "?", "npc": h.get("npc") or "",
                         "wr": round(100 * (_fnum(h.get(f"pos {p} winrate"), 0) or 0), 1), "m": m, "r": r})
        rows.sort(key=lambda x: (-x["r"], -x["wr"]))
        mx = max((x["m"] for x in rows), default=1) or 1
        for x in rows:
            x["pop"] = round(x["m"] / mx, 3)
        pos[str(p)] = rows[:30]
    for h in raw:
        if not isinstance(h, dict) or h.get("hero_id") is None:
            continue
        allm = int(h.get("all matches") or 0) or 1
        ps = sorted(((p, int(h.get(f"pos {p} matches") or 0)) for p in range(1, 6)), key=lambda t: -t[1])
        heroes.append({"id": int(h["hero_id"]), "name": h.get("displayName") or h.get("npc") or "?", "npc": h.get("npc") or "",
                       "pos": [p for p, m in ps if m >= max(25, allm * 0.12)] or [ps[0][0]],
                       "pm": {str(p): m for p, m in ps}})
    heroes.sort(key=lambda x: x["name"])
    return {"pos": pos, "heroes": heroes}


def _item(items, iid, **extra):
    v = items.get(str(iid)) or [f"#{iid}", "", 0]
    d = {"id": int(iid), "name": v[0], "key": v[1], "cost": v[2]}
    d.update(extra)
    return d


def parse_d2pt_build(ov, ab, items):
    """dota2protracker /api/hero/{id}/overview → старт, предметы с минутами, порядок скиллов."""
    b = (ov or {}).get("build") or {}
    if not b or not int(b.get("matches") or 0):
        return {"empty": True}
    start, order = {}, []
    for iid in b.get("starting_items") or []:
        if iid not in start:
            order.append(iid)
        start[iid] = start.get(iid, 0) + 1
    core = []
    for c in b.get("core_items") or []:
        if not isinstance(c, dict) or c.get("item_id") is None:
            continue
        mn = _fnum(c.get("avg_minute"))
        core.append(_item(items, c["item_id"], min=round(mn, 1) if mn is not None else None))
    core.sort(key=lambda x: (x["min"] is None, x["min"] or 0))
    seq = []
    for i, aid in enumerate(b.get("ability_sequence") or []):
        a = ab.get(str(aid)) or [str(aid), f"Способность {aid}", False, False]
        seq.append({"lvl": i + 1, "id": int(aid), "key": a[0], "name": a[1], "talent": bool(a[2]) or a[0].startswith("special_bonus")})
    rows, cnt = [], {}
    for x in seq:
        if x["talent"]:
            continue
        cnt[x["id"]] = cnt.get(x["id"], 0) + 1
        if x["id"] not in [r["id"] for r in rows]:
            rows.append({"id": x["id"], "key": x["key"], "name": x["name"], "first": x["lvl"]})
    ult = next((r["id"] for r in rows if r["first"] >= 6 and all(s["id"] != r["id"] or s["lvl"] in (6, 11, 12, 16, 18) for s in seq)), None)
    rows.sort(key=lambda r: (r["id"] == ult, r["id"]))
    for r in rows:
        r["ult"] = r["id"] == ult
        r["lv"] = [s["lvl"] for s in seq if s["id"] == r["id"]]
    prio = [r["name"] for r in sorted((r for r in rows if not r["ult"]), key=lambda r: (-cnt[r["id"]], r["first"]))]
    m, w = int(b.get("matches") or 0), int(b.get("wins") or 0)
    return {"matches": m, "wr": round(100 * w / m, 1) if m else None, "pick": _fnum(b.get("pick_rate")),
            "start": [_item(items, i, n=start[i]) for i in order], "core": core,
            "skills": seq, "rows": rows, "prio": prio, "few": m < 80}


_JUNK = {"tango", "clarity", "flask", "ward_observer", "ward_sentry", "tpscroll", "dust", "smoke_of_deceit", "enchanted_mango",
         "faerie_fire", "blood_grenade", "branches", "famango", "great_famango", "greater_famango", "ward_dispenser"}


def parse_od_popularity(raw, items):
    """Запасной вариант: OpenDota itemPopularity — какие предметы берут в начале, до 10, 10–25 и после 25 минут."""
    raw = raw or {}
    out, seen = [], set()
    stages = (("start_game_items", "Старт", None, 6), ("early_game_items", "До 10 мин", 8, 4),
              ("mid_game_items", "10–25 мин", 18, 4), ("late_game_items", "После 25 мин", 32, 4))
    start = []
    for key, label, mn, n in stages:
        d = raw.get(key) or {}
        best = sorted(d.items(), key=lambda kv: -int(kv[1] or 0))
        picked = 0
        for iid, cntv in best:
            it = _item(items, iid)
            if key == "start_game_items":
                start.append(dict(it, n=1))
                picked += 1
            elif it["key"] not in _JUNK and it["cost"] >= 400 and it["id"] not in seen:
                seen.add(it["id"])
                out.append(dict(it, min=None, stage=label, smin=mn))
                picked += 1
            if picked >= n:
                break
    return {"matches": None, "wr": None, "start": start, "core": out, "skills": [], "rows": [], "prio": [], "nopos": True}


class Services:
    """Все сетевые источники с лимитами и кэшем."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.cache = load_json(CACHE_PATH, {})
        now = time.time()   # чистим протухшее, чтобы cache.json не пух (инвентари LZT весили по 400 КБ и жили 8 дней)
        self.cache = {k: v for k, v in self.cache.items() if isinstance(v, dict) and now - v.get("t", 0) < self._ttl(k)}
        self._cache_lock, self._book_lock, self._books = threading.Lock(), threading.Lock(), {}
        self._cache_timer = None
        for k in [k for k in self.cache if k == "meta2" or k.startswith("mb3|")]:   # мета и билды — свежие при каждом запуске
            self.cache.pop(k, None)
        import atexit
        atexit.register(self._cache_flush)
        self.od_lim = Limiter(1.0)      # OpenDota ~60/мин
        self.lzt_lim = Limiter(1.2)     # LZT: лимит в ответах API — 300 запросов на окно
        self.steam_lim = Limiter(0.25)    # api.steampowered.com — щедрый лимит
        self.inv_lim = Limiter(1.6)       # steamcommunity.com/inventory — строгий
        self._inv_cache, self._inv_locks, self._lk = {}, {}, threading.Lock()
        self.market_lim = Limiter(3.2)  # Steam рынок банит частые запросы
        self.book_lim = Limiter(7)      # tastyrock: 10 полных прайсов в минуту
        self.d2pt_lim = Limiter(0.7)    # dota2protracker.com — мета и билды (их сайт кэширует ответы на 10 минут)
        self._d2pt_off, self._items = 0.0, None
        self._items_lock, self._items_fail = threading.Lock(), 0.0
        self._book_refresh = set()
        self.heroes = None

    def _cache_get(self, key, max_age):
        e = self.cache.get(key)
        if e and time.time() - e["t"] < max_age:
            return e["v"]
        return None

    @staticmethod
    def _ttl(key):
        """Сколько хранить запись на диске: инвентари LZT — 6 часов (дольше они всё равно не используются), остальное — 8 дней."""
        return 6 * 3600 if key.startswith("lzt|") else 8 * 86400

    def _cache_put(self, key, value):
        with self._cache_lock:
            self.cache[key] = {"t": time.time(), "v": value}
            if self._cache_timer is None:        # пишем на диск не на каждый ответ, а пачкой раз в несколько секунд — без подвисаний
                self._cache_timer = threading.Timer(4.0, self._cache_flush)
                self._cache_timer.daemon = True
                self._cache_timer.start()

    def _cache_flush(self):
        with self._cache_lock:
            self._cache_timer = None
            now = time.time()
            snap = {k: v for k, v in self.cache.items() if now - v.get("t", 0) < self._ttl(k)}
        try:
            data = json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
            tmp = CACHE_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(data)
            for i in range(5):
                try:
                    os.replace(tmp, CACHE_PATH)
                    break
                except PermissionError:
                    time.sleep(0.1 * (i + 1))
        except Exception as e:
            log("cache save", e)

    # Steam Web API
    def steam(self, path, _timeout=20, _retries=2, **params):
        key = self.cfg.get("steam_api_key", "").strip()
        if not key:
            raise RuntimeError("нет Steam API ключа (Настройки)")
        params["key"] = key
        return http_json(f"https://api.steampowered.com/{path}?{urllib.parse.urlencode(params)}",
                         timeout=_timeout, retries=_retries, limiter=self.steam_lim)

    def my_server(self, acc):
        d = self.steam("ISteamUser/GetPlayerSummaries/v2/", steamids=acc_to_64(acc))
        pl = ((d or {}).get("response") or {}).get("players") or []
        if not pl:
            return None, "профиль не найден"
        p = pl[0]
        if str(p.get("gameid", "")) != "570":
            return None, "не в Dota 2" if not p.get("gameid") else f"в игре {p.get('gameextrainfo', p.get('gameid'))}"
        srv = p.get("gameserversteamid")
        if not srv:
            return None, "в Dota, но не в матче (или профиль/статус скрыт)"
        return srv, "в матче"

    def match_details(self, match_id):
        """Итоги матча от Steam (появляются через пару минут после конца): герои, KDA, нетворс."""
        d = (self.steam("IDOTA2Match_570/GetMatchDetails/v1/", _timeout=15, _retries=1, match_id=match_id) or {}).get("result") or {}
        if d.get("error") or not d.get("players"):
            raise RuntimeError(d.get("error") or "итогов матча пока нет")
        return d

    def recent_matches(self, acc, limit=15):
        c = self._cache_get(f"rm|{acc}", 120)
        if c is not None:
            return c
        d = self.od(f"/players/{acc}/matches", _timeout=15, _retries=1, limit=limit) or []
        if isinstance(d, dict):
            raise RuntimeError(d.get("error") or "OpenDota не отдала матчи")
        self._cache_put(f"rm|{acc}", d)
        return d

    def od_request(self, match_id):
        """Попросить OpenDota забрать матч прямо сейчас (иначе она подхватывает его сама — бывает, через полчаса)."""
        req = urllib.request.Request(f"https://api.opendota.com/api/request/{int(match_id)}", data=b"", method="POST", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read()
        return True

    def od_refresh(self, acc):
        """Попросить OpenDota заново забрать историю игрока (после того как открыл доступ к данным матчей в Dota)."""
        if time.time() - getattr(self, "_od_ref_t", 0) < 600:
            return False
        self._od_ref_t = time.time()
        req = urllib.request.Request(f"https://api.opendota.com/api/players/{int(acc)}/refresh", data=b"", method="POST", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            r.read()
        return True

    def win_loss(self, acc):
        c = self._cache_get(f"wl|{acc}", 1800)
        if c is not None:
            return c
        d = self.od(f"/players/{acc}/wl", _timeout=12, _retries=0) or {}
        self._cache_put(f"wl|{acc}", d)
        return d

    def od_match(self, match_id):
        """Итоги матча с OpenDota — работает и когда у Steam GetMatchDetails отвечает ошибкой 500."""
        d = self.od(f"/matches/{match_id}", _timeout=15, _retries=0) or {}
        if d.get("error") or not d.get("players"):
            raise RuntimeError(d.get("error") or "OpenDota ещё не получила матч")
        return d

    def realtime(self, server_id):
        return self.steam("IDOTA2MatchStats_570/GetRealtimeStats/v1/", server_steam_id=server_id)

    # OpenDota
    def od(self, path, _timeout=15, _retries=1, **params):
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        return http_json(f"https://api.opendota.com/api{path}{q}", timeout=_timeout, retries=_retries, limiter=self.od_lim)

    def hero_info(self):
        """{id: (Локальное имя, short_name)}"""
        if self.heroes is None:
            cached = self._cache_get("heroes2", 7 * 86400)
            if not cached:
                try:
                    cached = {str(h["id"]): [h["localized_name"], h["name"].replace("npc_dota_hero_", "")]
                              for h in self.od("/heroes")}
                    self._cache_put("heroes2", cached)
                except Exception as e:
                    log("heroes", e)
                    return {}                 # список героев не скачался — попробуем снова при следующем обращении
            self.heroes = cached
        return self.heroes

    def hero_names(self):
        return {k: v[0] for k, v in self.hero_info().items()}

    # ------------------------------------------------ мета: dota2protracker.com (игры 7000+ MMR), запасной — OpenDota
    D2PT = "https://dota2protracker.com"

    def d2pt(self, path, timeout=14):
        if time.time() < self._d2pt_off:
            raise RuntimeError("D2PT недоступен — пробую позже")
        try:
            return http_json(self.D2PT + path, timeout=timeout, retries=1, limiter=self.d2pt_lim,
                             headers={"Referer": self.D2PT + "/", "Accept-Language": "ru,en;q=0.8"})
        except Exception:
            self._d2pt_off = time.time() + 300      # сайт не ответил — 5 минут не дёргаем, берём OpenDota
            raise

    def item_const(self):
        """{id: [название, ключ картинки, цена]} — OpenDota, запасной — сайт Dota 2 (Valve). Раз в неделю."""
        if self._items:
            return self._items
        with self._items_lock:                       # 6 билдов разом не должны 6 раз качать один и тот же список
            if self._items:
                return self._items
            c = self._cache_get("items1", 7 * 86400)
            if not c:
                if time.time() < self._items_fail:
                    raise RuntimeError("список предметов недоступен — повторю через минуту")
                try:
                    raw = self.od("/constants/items", _timeout=25)
                    c = {str(v["id"]): [v.get("dname") or k, k, int(v.get("cost") or 0)]
                         for k, v in (raw or {}).items() if isinstance(v, dict) and v.get("id") is not None}
                except Exception as e:
                    log("items const opendota", e)
                    c = {}
                if not c:
                    try:
                        raw = http_json("https://www.dota2.com/datafeed/itemlist?language=english", timeout=20, retries=1)
                        for it in ((raw or {}).get("result") or {}).get("data", {}).get("itemabilities") or []:
                            k = str(it.get("name") or "").replace("item_", "", 1)
                            if it.get("id") is not None and k:
                                c[str(it["id"])] = [it.get("name_english_loc") or it.get("name_loc") or k, k, 0]
                    except Exception as e:
                        log("items const valve", e)
                if not c:
                    self._items_fail = time.time() + 60
                    raise RuntimeError("не удалось скачать список предметов")
                self._cache_put("items1", c)
            self._items = c
            return c

    def d2pt_abilities(self, hero_id):
        key = f"ab1|{hero_id}"
        c = self._cache_get(key, 7 * 86400)
        if c is None:
            raw = self.d2pt(f"/api/abilities?hero_id={int(hero_id)}")
            c = {str(a["ability_id"]): [a.get("name") or "", a.get("displayName") or a.get("name") or "",
                                        bool(a.get("isTalent")), bool(a.get("isInnate"))]
                 for a in raw or [] if isinstance(a, dict) and a.get("ability_id") is not None}
            self._cache_put(key, c)
        return c

    def meta_list(self, force=False):
        c = None if force else self._cache_get("meta2", 3600)
        if c:
            return c
        try:
            res = parse_d2pt_list(self.d2pt("/api/heroes/list"))
            res["src"] = "D2PT"
        except Exception as e:
            log("meta d2pt", e)
            old = self.cache.get("meta2")
            if old and time.time() - old["t"] < 3 * 86400:     # вчерашняя мета лучше, чем никакой
                return dict(old["v"], stale=True)
            res = self._meta_od()
            res["t"] = time.time()
            return res                                   # запасной вариант не кэшируем — в следующий раз снова попробуем D2PT
        res["t"] = time.time()
        self._cache_put("meta2", res)
        return res

    def _meta_od(self):
        """Запасной вариант: OpenDota /heroStats — без разбивки по позициям, только винрейт на высоких рангах."""
        rows = self.od("/heroStats", _timeout=25) or []
        heroes, allp = [], []
        for h in rows:
            m = sum(int(h.get(f"{b}_pick") or 0) for b in (7, 8))
            w = sum(int(h.get(f"{b}_win") or 0) for b in (7, 8))
            npc = (h.get("name") or "").replace("npc_dota_hero_", "")
            heroes.append({"id": h.get("id"), "name": h.get("localized_name") or npc, "npc": npc, "pos": []})
            if m >= 200:
                allp.append({"id": h.get("id"), "name": h.get("localized_name") or npc, "npc": npc,
                             "wr": round(100 * w / m, 1), "m": m, "r": None})
        allp.sort(key=lambda x: (-x["wr"], -x["m"]))
        return {"src": "OpenDota", "nopos": True, "pos": {"0": allp[:30]}, "heroes": heroes}

    def meta_build(self, hero_id, pos):
        hero_id, pos = int(hero_id), int(pos)
        if not 1 <= pos <= 5:
            raise ValueError("позиция 1–5")
        key = f"mb3|{hero_id}|{pos}"
        c = self._cache_get(key, 3 * 3600)
        if c:
            return c
        try:
            items = self.item_const()
        except Exception as e:
            log("items const", e)
            items = {}
        try:
            ov = self.d2pt(f"/api/hero/{hero_id}/overview?position=pos%20{pos}")
            try:
                ab = self.d2pt_abilities(hero_id)
            except Exception as e:
                log("d2pt abilities", e)
                ab = {}
            res = parse_d2pt_build(ov, ab, items)
            res["src"] = "D2PT"
            if not res.get("empty"):
                try:                                    # D2PT даёт кор до ~25 минуты — поздние предметы добираем из OpenDota
                    pop = self._cache_get(f"ip1|{hero_id}", 86400)
                    if pop is None:
                        pop = self.od(f"/heroes/{hero_id}/itemPopularity") or {}
                        self._cache_put(f"ip1|{hero_id}", pop)
                    have = {c["id"] for c in res["core"]}
                    late = parse_od_popularity({"late_game_items": pop.get("late_game_items") or {}}, items)["core"]
                    last = max([c["min"] or 0 for c in res["core"]] + [24])
                    add = [dict(c, min=None, smin=round(last + 8 + 5 * i), stage="поздняя игра", late=True)
                           for i, c in enumerate([c for c in late if c["id"] not in have and c["cost"] >= 1500][:4])]
                    res["core"] += add
                except Exception as e:
                    log("late items", e)
        except Exception as e:
            log("meta build d2pt", e)
            res = parse_od_popularity(self.od(f"/heroes/{hero_id}/itemPopularity"), items)
            res["src"] = "OpenDota"
            if items:
                self._cache_put(key, res)
            return res
        if not res.get("empty") and items:            # без названий предметов («#75») не кэшируем — в следующий раз подтянем нормально
            self._cache_put(key, res)
        return res

    def summaries(self, s64s):
        """Аватары и ники из Steam (до 100 за раз)."""
        res = {}
        ids = [str(x) for x in s64s if x]
        for i in range(0, len(ids), 100):
            d = self.steam("ISteamUser/GetPlayerSummaries/v2/", steamids=",".join(ids[i:i + 100]))
            for p in ((d or {}).get("response") or {}).get("players") or []:
                rn = re.sub(r"\s+", "", str(p.get("realname") or ""))
                res[p["steamid"]] = {"name": p.get("personaname", ""), "avatar": p.get("avatarfull") or p.get("avatarmedium", ""),
                                     "url": p.get("profileurl", ""), "visible": p.get("communityvisibilitystate") == 3,
                                     # свой SteamID в поле «Настоящее имя» — так продавцы подтверждают аккаунт на маркетплейсах
                                     "panel": bool(rn) and p["steamid"] in rn}
        return res

    def hours(self, s64):
        """Часы в Steam: всего за 2 недели (все игры) и в Dota 2 — за 2 недели и за всё время."""
        c = self._cache_get(f"hrs|{s64}", 1800)
        if c:
            return c
        d = (self.steam("IPlayerService/GetRecentlyPlayedGames/v1/", _timeout=12, _retries=1, steamid=s64, count=0) or {}).get("response") or {}
        if "total_count" not in d:
            res = {"hidden": True}
        else:
            games = d.get("games") or []
            tot = sum(g.get("playtime_2weeks", 0) for g in games)
            dota = next((g for g in games if g.get("appid") == 570), {})
            top = max(games, key=lambda g: g.get("playtime_2weeks", 0)) if games else {}
            res = {"hidden": False, "h2w": round(tot / 60, 1), "dota2w": round(dota.get("playtime_2weeks", 0) / 60, 1),
                   "top": top.get("name", "") if top and top.get("appid") != 570 else "", "dota_all": None}
            try:
                o = (self.steam("IPlayerService/GetOwnedGames/v1/", _timeout=12, _retries=1, steamid=s64,
                                include_played_free_games=1, **{"appids_filter[0]": 570}) or {}).get("response") or {}
                g = next((g for g in o.get("games") or [] if g.get("appid") == 570), None)
                if g:
                    res["dota_all"] = round(g.get("playtime_forever", 0) / 60)
            except Exception as e:
                log("owned", s64, e)
        self._cache_put(f"hrs|{s64}", res)
        return res

    def player_rank(self, acc):
        """Только ранг и имя (один запрос) — чтобы ранги в лобби появлялись быстро."""
        c = self._cache_get(f"od|{acc}", 3600) or self._cache_get(f"odr|{acc}", 3600)
        if c:
            return c
        prof = self.od(f"/players/{acc}") or {}
        p = prof.get("profile") or {}
        res = {"name": p.get("personaname") or "", "rank": rank_name(prof.get("rank_tier"), prof.get("leaderboard_rank")),
               "_prof": prof}
        self._cache_put(f"odr|{acc}", res)
        return res

    def player_heroes(self, acc):
        """Любимые герои игрока за полгода (OpenDota, открытые данные): топ-3 по числу игр."""
        return self.player_heroes_full(acc)["top"]

    def player_heroes_full(self, acc):
        """Один запрос вместо трёх: список героев игрока даёт и любимых героев, и общее число игр с винрейтом."""
        c = self._cache_get(f"oh2|{acc}", 6 * 3600)
        if c is not None:
            return c
        d = self.od(f"/players/{acc}/heroes", _timeout=12, _retries=0) or []
        names = self.hero_info()
        top = []
        for h in sorted(d, key=lambda x: -(x.get("games") or 0))[:3]:
            g = h.get("games") or 0
            if g < 3:
                continue
            nm = (names.get(str(h.get("hero_id"))) or ["", ""])
            top.append({"hero": nm[0], "img": HERO_IMG.format(nm[1]) if nm[1] else "", "games": g, "wr": round(100 * (h.get("win") or 0) / g)})
        games = sum(h.get("games") or 0 for h in d)
        wins = sum(h.get("win") or 0 for h in d)
        res = {"top": top, "matches": games, "winrate": round(100 * wins / games, 1) if games else None}
        self._cache_put(f"oh2|{acc}", res)
        return res

    def player(self, acc):
        key = f"od|{acc}"
        c = self._cache_get(key, 3600)
        if c:
            return c
        r = self._cache_get(f"odr|{acc}", 3600)
        prof = (r or {}).get("_prof") or self.od(f"/players/{acc}") or {}
        wl = self.od(f"/players/{acc}/wl") or {}
        rec = self.od(f"/players/{acc}/wl", date=30) or {}
        p = prof.get("profile") or {}
        w, l = wl.get("win", 0), wl.get("lose", 0)
        rw, rl = rec.get("win", 0), rec.get("lose", 0)
        res = {"name": p.get("personaname") or "", "hidden": not p or (w + l == 0),
               "rank": rank_name(prof.get("rank_tier"), prof.get("leaderboard_rank")),
               "matches": w + l, "winrate": round(100 * w / (w + l), 1) if w + l else None,
               "recent": f"{rw}-{rl}" if rw + rl else "—"}
        self._cache_put(key, res)
        return res

    def peers(self, my_acc):
        key = f"peers|{my_acc}"
        c = self._cache_get(key, 1800)
        if c is None:
            c = {str(p["account_id"]): [p.get("with_games", 0), p.get("against_games", 0)]
                 for p in (self.od(f"/players/{my_acc}/peers", _timeout=12, _retries=0) or [])}
            self._cache_put(key, c)
        return c

    # Бесплатный режим: инвентарь Steam + цены Торговой площадки (медленнее, ~1 цена / 3 с)
    def _resolve64(self, link):
        s = str(link).strip().rstrip("/")
        m = re.search(r"(\d{17})", s)
        if m:
            return m.group(1)
        m = re.search(r"steamcommunity\.com/id/([^/?#]+)", s)
        if m:
            d = self.steam("ISteamUser/ResolveVanityURL/v1/", _timeout=12, _retries=1, vanityurl=m.group(1))
            sid = ((d or {}).get("response") or {}).get("steamid")
            if sid:
                return sid
        if s.isdigit():
            return str(acc_to_64(to_acc(s)))
        raise RuntimeError("не понял ссылку на профиль")

    def steam_price_usd(self, name, app_id):
        key = f"sp|{app_id}|{name}"
        c = self._cache_get(key, 24 * 3600)
        if c is not None:
            return c
        d = http_json("https://steamcommunity.com/market/priceoverview/?" + urllib.parse.urlencode(
            {"appid": app_id, "currency": 1, "market_hash_name": name}), retries=0, timeout=12, limiter=self.market_lim)
        p = 0.0
        for k in ("lowest_price", "median_price"):
            v = (d or {}).get(k)
            if v:
                try:
                    p = float(re.sub(r"[^\d.]", "", v.replace(",", "")))
                    break
                except ValueError:
                    pass
        self._cache_put(key, p)
        return p

    def price_book(self, app_id):
        """Цены Steam на ВСЕ предметы игры одним файлом (tastyrock.com, бесплатно), кэш 1 час.
        Есть прайс на диске (даже старый) — отдаём сразу, свежий качаем в фоне: проверка не ждёт сервис цен."""
        bk = self._books.get(app_id)
        if bk and time.time() - bk[0] < 3600:
            return bk[1]
        if not bk:
            disk = load_json(os.path.join(HERE, f"prices_{app_id}.json"), None)
            if disk and disk.get("p"):
                bk = (disk.get("t", 0), disk["p"])
                self._books[app_id] = bk
        if bk and bk[1]:
            if time.time() - bk[0] >= 3600 and app_id not in self._book_refresh:
                self._book_refresh.add(app_id)

                def bg():
                    try:
                        with self._book_lock:
                            self._price_book(app_id, force=True)
                    finally:
                        self._book_refresh.discard(app_id)
                threading.Thread(target=bg, daemon=True).start()
            return bk[1]
        with self._book_lock:
            return self._price_book(app_id)

    def _price_book(self, app_id, force=False):
        bk = self._books.get(app_id)
        if bk and time.time() - bk[0] < 3600:
            return bk[1]
        path = os.path.join(HERE, f"prices_{app_id}.json")
        disk = load_json(path, None)
        if disk and not force and time.time() - disk.get("t", 0) < 3600:
            self._books[app_id] = (disk["t"], disk["p"])
            return disk["p"]
        book = {}
        try:
            d = http_json(f"https://tastyrock.com/api/public/prices/{app_id}", timeout=25, retries=1, limiter=self.book_lim)
            rows = d
            if isinstance(d, dict):
                rows = d.get("items") or d.get("prices") or d.get("data") or d
            if isinstance(rows, dict):  # {name: {...}} или {name: cents}
                rows = [dict(v, market_hash_name=k) if isinstance(v, dict) else {"market_hash_name": k, "price_cents": v}
                        for k, v in rows.items() if k not in ("generated_at", "appid")]
            for r in rows or []:
                if not isinstance(r, dict):
                    continue
                name = r.get("market_hash_name") or r.get("name")
                cents = r.get("price_cents") or r.get("median_cents")
                if name and cents:
                    book[name] = round(float(cents) / 100, 2)
            try:
                save_json(os.path.join(HERE, "pricebook_debug.json"),
                          {"type": type(d).__name__, "keys": list(d.keys())[:20] if isinstance(d, dict) else None,
                           "sample": (rows[:3] if isinstance(rows, list) else None), "parsed": len(book)})
            except Exception:
                pass
        except Exception as e:
            log("pricebook", app_id, e)
        if book:
            save_json(path, {"t": time.time(), "p": book})
            self._books[app_id] = (time.time(), book)
        elif disk:
            return disk["p"]   # старый прайс лучше, чем ничего
        return book

    def steam_inventory_api(self, s64, app_id, ctx, say=None):
        """Запасной путь: IEconService/GetInventoryItemsWithDescriptions с ключом Steam Web API."""
        assets, descs, start = [], [], None
        for page in range(20):
            if page and say:
                say(f"Скачиваю инвентарь через Web API… страница {page + 1}")
            params = dict(steamid=s64, appid=app_id, contextid=ctx, get_descriptions="true", language="english", count=2000)
            if start:
                params["start_assetid"] = start
            try:
                d = self.steam("IEconService/GetInventoryItemsWithDescriptions/v1/", _timeout=15, _retries=1, **params)
            except RuntimeError as e:
                if re.search(r"HTTP (401|403)", str(e)):
                    raise RuntimeError("Steam не отдал инвентарь (HTTP 401): инвентарь закрыт или Steam ограничил запросы с этого IP — подожди 10–30 минут")
                raise
            r = (d or {}).get("response") or {}
            if not r.get("assets"):
                if not assets:
                    raise RuntimeError("инвентарь скрыт или пуст (403)")
                break
            assets += r["assets"]
            descs += r.get("descriptions", [])
            if not r.get("more_items") or not r.get("last_assetid"):
                break
            start = r["last_assetid"]
        return assets, descs

    def steam_inventory(self, s64, app_id, say=None):
        """Сначала официальный Web API (если есть ключ), потом сайт Steam. Ошибки — понятным текстом."""
        ctx = 6 if app_id == 753 else 2
        ways = ([("api", self.steam_inventory_api)] if self.cfg.get("steam_api_key", "").strip() else []) + [("web", self.steam_inventory_web)]
        errs = []
        for i, (nm, fn) in enumerate(ways):
            if say and i:
                say("Пробую другой способ…")
            try:
                return fn(s64, app_id, ctx, say)
            except RuntimeError as e:
                if "скрыт или пуст" in str(e):
                    raise
                log("inventory", nm, e)
                errs.append(str(e))
        txt = " ".join(errs)
        if all(re.search(r"timed out|URLError|Connection|10060|10061|10054|getaddrinfo|network", x, re.I) for x in errs):
            raise RuntimeError("Steam не отвечает: похоже, у тебя закрыт доступ к Steam (провайдер или сеть). Включи VPN или попробуй позже")
        if re.search(r"429", txt):
            raise RuntimeError("Steam просит подождать (429): слишком много запросов. Подожди 10–30 минут")
        if re.search(r"401|403", txt):
            raise RuntimeError("Steam не отдал инвентарь (HTTP 401): инвентарь закрыт или Steam ограничил запросы с этого IP — подожди 10–30 минут")
        raise RuntimeError(errs[-1] if errs else "не удалось получить инвентарь")

    def steam_inventory_web(self, s64, app_id, ctx, say=None):
        assets, descs, start = [], [], None
        for page in range(20):  # до 40 000 предметов
            if say:
                say("Скачиваю инвентарь из Steam…" if page == 0 else f"Скачиваю инвентарь… страница {page + 1}")
            d = None
            err = None
            for cnt in (2000, 500):
                url = f"https://steamcommunity.com/inventory/{s64}/{app_id}/{ctx}?l=english&count={cnt}"
                if start:
                    url += f"&start_assetid={start}"
                try:
                    d = http_json(url, limiter=self.inv_lim, timeout=15, retries=1, headers={
                        "Referer": f"https://steamcommunity.com/profiles/{s64}/inventory/",
                        "Accept-Language": "en-US,en;q=0.9"})
                    err = None
                    break
                except RuntimeError as e:
                    err = e
                    if not re.search(r"HTTP (400|401)", str(e)):
                        raise
            if err is not None:
                raise RuntimeError("Steam не отдал инвентарь (HTTP 401): закрытый инвентарь или лимит запросов с твоего IP")
            if not d or not d.get("assets"):
                if not assets:
                    raise RuntimeError("инвентарь скрыт или пуст (403)")
                break
            assets += d["assets"]
            descs += d.get("descriptions", [])
            if not d.get("more_items") or not d.get("last_assetid"):
                break
            start = d["last_assetid"]
        return assets, descs

    def inventory_free(self, link, app_id=570, say=None):
        if say:
            say("Подключаюсь к Steam…")
        s64 = self._resolve64(link)
        if say:
            say("Скачиваю инвентарь…")
        assets, descs = self.steam_inventory(s64, app_id, say)
        if say:
            say("Считаю стоимость…")
        desc, by_class = {}, {}
        for x in descs:
            desc[(str(x.get("classid")), str(x.get("instanceid", "0")))] = x
            by_class.setdefault(str(x.get("classid")), x)
        groups, total_count = {}, 0
        for a in assets:
            n = int(a.get("amount", 1))
            total_count += n
            cid, iid = str(a.get("classid")), str(a.get("instanceid", "0"))
            x = desc.get((cid, iid)) or by_class.get(cid) or {}
            name = x.get("market_hash_name") or x.get("name") or "?"
            g = groups.setdefault(name, {"title": x.get("name", name), "count": 0, "tradable_count": 0,
                                         "type": x.get("type", ""),
                                         "icon": ITEM_IMG.format(x["icon_url"]) if x.get("icon_url") else "",
                                         "color": x.get("name_color", ""), "marketable": False, "price": 0.0})
            g["count"] += n
            if int(x.get("tradable") or 0) == 1:
                g["tradable_count"] += n
            if int(x.get("marketable") or 0) == 1:
                g["marketable"] = True
        book = self.price_book(app_id)
        # цена: прайс-лист на всю игру; чего в нём нет — спрашиваем Steam по одному
        missing = []
        for name, g in groups.items():
            p = book.get(name)
            if p:
                g["price"] = p
            elif g["marketable"]:
                missing.append(name)
        # обычно таких единицы; дорогие запросы к Steam ограничиваем, чтобы проверка шла секунды
        unpriced = 0
        for i, name in enumerate(missing):
            if i >= 10:
                unpriced = len(missing) - 10
                break
            if say:
                say(f"Ищу цену в Steam · {i + 1} из {min(len(missing), 10)}")
            try:
                groups[name]["price"] = self.steam_price_usd(name, app_id)
            except Exception as e:
                log("price", name, e)
                if re.search(r"HTTP (429|401|403)", str(e)):   # рынок закрылся — дальше не ждём
                    unpriced = len(missing) - i
                    break
        items = sorted(groups.values(), key=lambda x: (-x["price"] * x["tradable_count"], -x["price"] * x["count"]))
        sellable = sum(1 for g in groups.values() if g["marketable"])
        tradable_total = round(sum(i["price"] * i["tradable_count"] for i in items), 2)
        full_total = round(sum(i["price"] * i["count"] for i in items), 2)
        return {"total": tradable_total, "total_all": full_total, "locked": round(full_total - tradable_total, 2),
                "tradable_items": sum(i["tradable_count"] for i in items), "count": total_count,
                "marketable": sellable, "currency": "USD", "items": items, "approx": False,
                "priced_from_book": len(groups) - len(missing), "priced_from_steam": min(len(missing), 10),
                "unpriced": unpriced, "steam64": s64, "checked_at": time.time()}

    # LZT (если есть платный доступ к Market API), иначе — бесплатный режим Steam
    def inventory(self, link, app_id=570, currency="usd", ignore_cache=False, say=None):
        """Кэш 15 минут + один запрос на игрока одновременно (лобби и ручная проверка не дублируются)."""
        m = re.search(r"\d{17}", str(link))
        key = (m.group(0) if m else str(link).strip().rstrip("/").lower(), app_id)
        with self._lk:
            lock = self._inv_locks.setdefault(key, threading.Lock())
        if not lock.acquire(timeout=90):
            raise RuntimeError("этот инвентарь уже проверяется — подожди минуту")
        try:
            c = self._inv_cache.get(key)
            if c and not ignore_cache and time.time() - c[0] < 900:
                return c[1]
            res = self._inventory_raw(link, app_id, currency, ignore_cache, say)
            self._inv_cache[key] = (time.time(), res)
            return res
        finally:
            lock.release()

    def _inventory_raw(self, link, app_id=570, currency="usd", ignore_cache=False, say=None):
        token = self.cfg.get("lzt_token", "").strip() or shared_lzt()
        if not token:
            return dict(self.inventory_free(link, app_id, say), src="steam")
        if say:
            say("Спрашиваю LZT Market…")
        key = f"lzt|{link}|{app_id}|{currency}"
        if not ignore_cache:
            c = self._cache_get(key, 6 * 3600)
            if c:
                return dict(c, src=c.get("src") or "lzt")
        params = {"link": str(link), "app_id": app_id, "currency": currency}
        if ignore_cache:
            params["ignore_cache"] = "true"
        try:
            d = http_json("https://api.lzt.market/steam-value?" + urllib.parse.urlencode(params),
                          headers={"Authorization": f"Bearer {token}"}, limiter=self.lzt_lim, timeout=40)
        except RuntimeError as e:
            # LZT иногда считает инвентарь «скрытым», хотя в Steam он открыт, или просто не отвечает — пробуем Steam напрямую
            if not re.search(r"HTTP (403|404|429|5\d\d)|скрыт|timed out|timeout", str(e), re.I):
                raise
            log("inv lzt → steam", str(e)[:80])
            try:
                return dict(self.inventory_free(link, app_id, say), src="steam")
            except Exception as e2:
                lz = "скрыт" in str(e) or "403" in str(e)
                raise RuntimeError(f"{e2}" + (" · LZT: скрыт" if lz else "")) from e
        data = (d or {}).get("data") or {}
        items = data.get("items") or {}
        if isinstance(items, dict):
            items = list(items.values())
        res = {"total": float(data.get("totalValue") or 0), "count": int(data.get("itemCount") or 0),
               "marketable": int(data.get("marketableItemCount") or 0),
               "currency": data.get("currency") or currency.upper(),
               "src": "lzt",
               "items": sorted(({"title": i.get("title") or i.get("market_hash_name", "?"),
                                 "price": float(i.get("price") or 0), "count": int(i.get("count") or 1),
                                 "type": i.get("type", ""), "tradable": i.get("tradable", 0),
                                 "icon": item_icon(i.get("image_url") or i.get("icon_url")), "marketable": bool(i.get("marketable")),
                                 "color": rarity_color(i.get("type", "")), "hash": i.get("market_hash_name") or ""}
                                for i in items), key=lambda x: -x["price"] * x["count"])}
        self._cache_put(key, res)
        return res


LOBBY_RUN_RE = re.compile(r"LOBBY STATE RUN: lobby (\d+): Player AccountID (\d+) connecting to MatchID (\d+) at ServerID \[A:1:(\d+):(\d+)\]")
SDR_RE = re.compile(r"server steamid:(\d{17})")
STATE_RE = re.compile(r"entering state 'DOTA_GAMERULES_STATE_(\w+)'")
PHASE_RU = {"closed": "Dota не запущена", "starting": "Dota запускается", "menu": "В меню Dota", "searching": "Идёт поиск игры",
            "ready": "Игра найдена", "match": "В матче", "post": "Матч закончился", "unknown": "Проверяю…"}
STATE_RU = {"INIT": "подготовка матча", "WAIT_FOR_PLAYERS_TO_LOAD": "загрузка игроков", "HERO_SELECTION": "выбор героев",
            "STRATEGY_TIME": "стратегия", "TEAM_SHOWCASE": "показ команд", "WAIT_FOR_MAP_TO_LOAD": "загрузка карты",
            "PRE_GAME": "подготовка", "GAME_IN_PROGRESS": "игра идёт", "POST_GAME": "игра окончена", "DISCONNECT": "отключение"}
LOG_TS_RE = re.compile(r"^(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d) ")
# строки console.log, которые вообще интересны — остальное пропускаем без разбора
LOG_KEYS = ("FindingMatch", "k_EMsgGCReadyUp", "<Lobby:", "LOBBY STATE RUN", "entering state 'DOTA_GAMERULES", "Host activate:",
            "Source2Shutdown", "MainLoop returning", "server steamid:", "Steam AppId(", "k_EMsgGCPracticeLobby")


def _log_ts(line):
    """Время строки лога (в логе нет года) -> секунды с эпохи, по местному времени."""
    m = LOG_TS_RE.match(line.lstrip("\ufeff"))
    if not m:
        return None
    mo, d, h, mi, sec = (int(x) for x in m.groups())
    now = time.time()
    year = time.localtime(now).tm_year
    try:
        t = time.mktime((year, mo, d, h, mi, sec, 0, 0, -1))
        if t > now + 86400:          # лог за декабрь, а сейчас январь
            t = time.mktime((year - 1, mo, d, h, mi, sec, 0, 0, -1))
        return t
    except (ValueError, OverflowError):
        return None


def analyze_log(text):
    """Что делает Dota по console.log (-condebug): читаем события по порядку.
    phase: closed (Dota закрылась) · menu · searching (идёт поиск) · ready (игра найдена, принятие) ·
           match (подключились к матчу, stage — выбор героев/игра идёт/…) · post (матч закончился).
    since — когда началась эта фаза; accepted — принял ли ты игру; match — данные матча (id, сервер, стадия)."""
    phase, since, match, accepted, sdr, booting = "menu", None, None, False, None, False
    practice = False                      # кастомное лобби (своё 1 на 1 и т.п.)
    for line in text.splitlines():
        if not any(k in line for k in LOG_KEYS):
            continue
        if "Source2Shutdown" in line or "MainLoop returning" in line or "Host activate: Quitting" in line:
            phase, since, match, booting = "closed", _log_ts(line), None, False
        elif "Steam AppId(" in line:
            booting = True                # начало нового сеанса Dota: пока не дошла до меню — идёт загрузка
        elif "Host activate: Idle" in line:
            booting = False
            if phase in ("closed", "match", "post"):
                phase, since, practice = "menu", _log_ts(line), False
        elif "k_EMsgGCPracticeLobby" in line:
            practice = True                 # создаёт/заходит в кастомное лобби — это не найденная игра
            if phase in ("searching", "ready"):
                phase, since = "menu", _log_ts(line)
        elif "(k_EMsgGCStartFindingMatch)" in line:
            phase, since, accepted, practice = "searching", _log_ts(line), False, False
        elif "StopFindingMatch)" in line:
            if phase in ("searching", "ready"):
                phase, since = "menu", _log_ts(line)
        elif "(k_EMsgGCReadyUpStatus)" in line:
            if phase in ("menu", "searching"):
                phase, since = "ready", _log_ts(line)
        elif "(k_EMsgGCReadyUp)" in line:
            accepted = True
        elif "CGCSOCacheSubscribedJob(owner=<Lobby:" in line:
            if phase in ("menu", "searching") and not practice:
                phase, since = "ready", _log_ts(line)
        elif "CGCSOCacheUnsubscribedJob(owner=<Lobby:" in line:
            if phase == "ready":      # кто-то не принял игру: принявших Dota сама вернёт в поиск
                phase, since = ("searching" if accepted else "menu"), _log_ts(line)
        elif "server steamid:" in line:
            m = SDR_RE.search(line)
            if m:
                sdr = m.group(1)
                if match and phase == "match":
                    match["server"] = sdr
        elif "LOBBY STATE RUN:" in line:
            m = LOBBY_RUN_RE.search(line)
            if m:
                server = sdr or str((1 << 56) | (4 << 52) | (int(m.group(5)) << 32) | int(m.group(4)))
                match = {"lobby": m.group(1), "account": int(m.group(2)), "match_id": m.group(3), "server": server,
                         "stage": "", "stage_ru": "", "practice": practice}
                phase, since, sdr = "match", _log_ts(line), None
        elif "entering state 'DOTA_GAMERULES" in line:
            m = STATE_RE.search(line)
            if m and match:
                st = m.group(1)
                match["stage"], match["stage_ru"] = st, STATE_RU.get(st, st.lower().replace("_", " "))
                if st == "GAME_IN_PROGRESS" and not match.get("horn"):
                    match["horn"] = _log_ts(line)      # горн: 0:00 на часах игры
                elif st == "PRE_GAME" and not match.get("pre"):
                    match["pre"] = _log_ts(line)
                if st in ("POST_GAME", "DISCONNECT"):
                    phase, since = "post", _log_ts(line)
    if booting and phase == "menu":
        phase = "starting"
    return {"phase": phase, "since": since, "accepted": accepted,
            "match": dict(match) if match and phase in ("match", "post") else None}


def decide_phase(info, running, log_age, now=None):
    """Склеивает сигналы: есть ли процесс dota2.exe (running: True/False/None — не знаю),
    что говорит лог (info) и как давно он менялся (сек). Возвращает итоговую фазу."""
    now = now or time.time()
    if running is False:
        return "closed"                  # процесса нет — какой бы матч ни был в логе, Dota не запущена
    ph = info["phase"]
    if ph == "starting":
        return "starting"
    if ph == "closed":
        if running and (log_age is None or log_age > 10):
            return "starting"            # процесс уже есть, а в логе ещё прошлый сеанс — Dota запускается
        return "closed"
    if running is None and ph in ("searching", "ready", "match") and log_age is not None and log_age > 20 * 60:
        return "closed"                  # процесс проверить нельзя, а лог 20 минут молчит — Dota, скорее всего, закрыта
    if ph == "ready" and info.get("since") and now - info["since"] > 120:
        return "searching" if info.get("accepted") else "menu"     # проверка принятия так не длится — значит, она сорвалась
    return ph


def dota_running():
    """True/False — запущен ли dota2.exe; None — проверить не удалось (не Windows или tasklist недоступен)."""
    if sys.platform != "win32":
        return None
    try:
        import subprocess
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq dota2.exe", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=8, creationflags=0x08000000)   # CREATE_NO_WINDOW
        return b"dota2.exe" in r.stdout.lower()
    except Exception as e:
        log("tasklist", e)
        return None


HERO_IMG = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/{}.png"
ITEM_IMG = "https://community.akamai.steamstatic.com/economy/image/{}/128fx128f"


def item_icon(v):
    """LZT отдаёт иконку голым хэшем Steam — превращаем в полный адрес картинки."""
    v = str(v or "").strip()
    if not v:
        return ""
    if v.startswith("//"):
        return "https:" + v
    if v.startswith("http"):
        return v
    return ITEM_IMG.format(v)


RARITY = [("arcana", "ADE55C"), ("immortal", "E4AE39"), ("legendary", "D32CE6"), ("mythical", "8847FF"), ("rare", "4B69FF"),
          ("uncommon", "5E98D9"), ("common", "B0C3D9"), ("ancient", "EB4B4B"), ("seasonal", "FFF34F"),
          ("contraband", "E4AE39"), ("extraordinary", "EB4B4B"), ("covert", "EB4B4B"), ("classified", "D32CE6"),
          ("restricted", "8847FF"), ("mil-spec", "4B69FF"), ("industrial", "5E98D9"), ("consumer", "B0C3D9")]


def rarity_color(t):
    t = str(t or "").lower()
    return next((c for k, c in RARITY if k in t), "")


def parse_realtime(d, heroes):
    """GetRealtimeStats -> список игроков. heroes: {id: [имя, short]} или {id: имя}."""
    out = []
    for t in (d or {}).get("teams") or []:
        num = t.get("team_number")
        side = "Radiant" if num == 2 else "Dire" if num == 3 else str(num)
        for p in t.get("players") or []:
            h = heroes.get(str(p.get("heroid"))) if p.get("heroid") else None
            name, short = (h if isinstance(h, list) else [h, ""]) if h else ["", ""]
            out.append({"account_id": int(p.get("accountid") or 0), "team": side,
                        "slot": p.get("playerid"), "name": p.get("name", ""), "hero": name or "",
                        "hero_img": HERO_IMG.format(short) if short else "",
                        "nw": p.get("net_worth"), "kda": f"{p.get('kill_count', 0)}/{p.get('death_count', 0)}/{p.get('assists_count', 0)}"})
    return out


# ------------------------------------------------------------ перевод нейросетью

AI_PRESETS = {
    "lmstudio":   {"name": "LM Studio (на твоём ПК)", "base": "http://127.0.0.1:1234/v1", "key": False, "pick": ["qwen", "deepseek", "glm", "gemma", "llama"],
                   "hint": "Бесплатно и без интернета: в LM Studio скачай модель (лучше Qwen) и включи Local Server"},
    "gemini":     {"name": "Google Gemini", "base": "https://generativelanguage.googleapis.com/v1beta/openai", "key": True, "pick": ["flash", "gemini"],
                   "hint": "Бесплатный ключ: aistudio.google.com → Get API key", "url": "https://aistudio.google.com/apikey"},
    "groq":       {"name": "Groq", "base": "https://api.groq.com/openai/v1", "key": True, "pick": ["qwen", "kimi", "llama-3.3-70b", "llama"],
                   "hint": "Бесплатный ключ: console.groq.com → API Keys", "url": "https://console.groq.com/keys"},
    "openrouter": {"name": "OpenRouter", "base": "https://openrouter.ai/api/v1", "key": True,
                   "pick": ["deepseek/deepseek-v4.1-flash", "deepseek/deepseek-v4", "qwen/qwen4-35b", "deepseek", "qwen"],
                   "hint": "Ключ: openrouter.ai → Keys. Платные модели тратят баланс OpenRouter, бесплатные помечены :free", "url": "https://openrouter.ai/keys"},
    "claude":     {"name": "Claude (Anthropic API, платно)", "base": "https://api.anthropic.com/v1", "key": True, "pick": ["haiku", "sonnet"],
                   "hint": "Ключ: console.anthropic.com → API Keys. Это платный API, не подписка claude.ai", "url": "https://console.anthropic.com/settings/keys"},
    "custom":     {"name": "Своя (OpenAI-совместимая)", "base": "", "key": True, "pick": [], "hint": "Любой сервер с /v1/chat/completions"},
}


import http.client as _hc
import ssl as _ssl


class _FastConn(_hc.HTTPSConnection):
    """Соединение с нейросетью: на подключение и TLS-рукопожатие — 10 секунд, на сам ответ — сколько нужно."""
    def connect(self):
        long_t = self.timeout
        self.timeout = 10 if not long_t else min(10, long_t)
        try:
            super().connect()
        except (OSError, _ssl.SSLError) as e:
            raise ConnectionError("соединение не установилось: %s" % e)
        self.sock.settimeout(long_t)
        self.timeout = long_t


class _FastHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_FastConn, req, context=self._context)


_AI_OPENER = urllib.request.build_opener(_FastHandler())


def _ai_req(base, path, key, body=None, timeout=30):
    url = base.rstrip("/") + path
    h = {"User-Agent": UA, "Content-Type": "application/json"}
    if key:
        h["Authorization"] = "Bearer " + key
        if "anthropic.com" in base:
            h["x-api-key"] = key
            h["anthropic-version"] = "2023-06-01"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    try:
        raw = None
        for n in range(3):        # соединение с сервисом бывает «залипает» на рукопожатии — ждём 10 с и пробуем заново
            try:
                with _AI_OPENER.open(req, timeout=timeout) as r:
                    raw = r.read().decode("utf-8", "replace")
                break
            except urllib.error.HTTPError:
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                msg = str(getattr(e, "reason", e))
                if n == 2 or not re.search(r"соединение|handshake|reset|EOF|aborted|10054|10060|temporarily", msg, re.I):
                    raise urllib.error.URLError(getattr(e, "reason", e))
                log("ai retry", n + 1, msg[:80])
        try:
            return json.loads(raw)
        except ValueError:
            raise RuntimeError("непонятный ответ нейросети (не JSON) — проверь адрес сервиса в настройках")
    except urllib.error.HTTPError as e:
        b = _err_body(e)
        raise RuntimeError(f"нейросеть ответила HTTP {e.code}" + (f": {b[:160]}" if b else ""))
    except urllib.error.URLError as e:
        raise RuntimeError("нейросеть недоступна: " + str(getattr(e, "reason", e))[:120])


_NOTHINK = {}      # модель -> принимает ли выключатель «рассуждений»


def ai_chat(base, key, body, timeout=25):
    """Запрос к нейросети. Qwen и похожие по умолчанию сначала «думают» — это 5–15 секунд и лишние деньги,
    а для перевода не нужно: просим ответить сразу. Если сервис такой параметр не знает — повторяем без него."""
    model = str(body.get("model") or "")
    want = bool(re.search(r"qwen|qwq|glm|hunyuan", model, re.I)) and _NOTHINK.get(model) is not False
    b = dict(body, enable_thinking=False) if want else body
    try:
        d = _ai_req(base, "/chat/completions", key, b, timeout=timeout)
        if want:
            _NOTHINK[model] = True
    except RuntimeError as e:
        if want and "HTTP 400" in str(e):
            _NOTHINK[model] = False
            d = _ai_req(base, "/chat/completions", key, body, timeout=timeout)
        else:
            raise
    try:
        msg = d["choices"][0]["message"]
    except Exception:
        raise RuntimeError("непонятный ответ нейросети")
    out = msg.get("content")
    if isinstance(out, list):
        out = "".join(x.get("text", "") for x in out if isinstance(x, dict))
    out = re.sub(r"<think>.*?</think>", "", out or "", flags=re.S).strip()
    if not out:
        if msg.get("reasoning_content") or msg.get("reasoning"):
            raise RuntimeError("модель всё время «думала» и не успела ответить — выбери модель без рассуждений (Flash / Instruct)")
        raise RuntimeError("нейросеть прислала пустой ответ")
    return out


def ai_models(cfg_ai):
    p = AI_PRESETS.get(cfg_ai.get("provider"), AI_PRESETS["custom"])
    base = cfg_ai.get("base") or p["base"]
    d = _ai_req(base, "/models", cfg_ai.get("key"), timeout=12)
    ids = [m.get("id") for m in (d.get("data") or d.get("models") or []) if m.get("id")]
    ids = [i.replace("models/", "") for i in ids]
    if p.get("free_only"):
        ids = [i for i in ids if i.endswith(":free")]
    ids = [i for i in ids if not re.search(r"embed|whisper|tts|guard|vision-only|image|audio|moderation|:batch$", i, re.I)]
    return sorted(set(ids))


_VCACHE = {}


def ai_vision_pick(cfg_ai):
    """Модель, которая видит картинки. OpenRouter сам пишет, что модель принимает image, — беру недорогую из хороших семейств."""
    a = cfg_ai
    if a.get("vmodel"):
        return a["vmodel"]
    prov = a.get("provider")
    key = (prov, a.get("base"), a.get("model"))
    if key in _VCACHE and time.time() - _VCACHE[key][1] < 3600:
        return _VCACHE[key][0]
    pick = a.get("model") or ""
    if prov == "openrouter":
        try:
            d = _ai_req(a.get("base") or AI_PRESETS["openrouter"]["base"], "/models", a.get("key"), timeout=15)
            vis = []
            for m in d.get("data") or []:
                arch = m.get("architecture") or {}
                mid = m.get("id", "")
                if "image" not in (arch.get("input_modalities") or []) or "text" not in (arch.get("output_modalities") or ["text"]):
                    continue
                if re.search(r":free$|:batch$|:tee$|image-preview|banana", mid):
                    continue
                pr = m.get("pricing") or {}
                try:
                    cost = float(pr.get("prompt") or 0) + 4 * float(pr.get("completion") or 0)
                except ValueError:
                    continue
                vis.append((mid, cost))
            ids = [v[0] for v in vis]
            if pick in ids:                                 # основная модель сама видит картинки — её и берём
                pass
            else:
                fam = ["google/gemini", "qwen/qwen", "deepseek/", "openai/gpt", "mistralai/"]
                good = [v for v in vis if any(v[0].startswith(f) for f in fam) and v[1] > 0]
                good.sort(key=lambda v: ("flash" not in v[0] and "lite" not in v[0] and "mini" not in v[0], v[1]))
                pick = good[0][0] if good else (min(vis, key=lambda v: v[1])[0] if vis else pick)
        except Exception as e:
            log("vision pick", e)
    _VCACHE[key] = (pick, time.time())
    return pick


def parse_table(text):
    """«| Китайский | Перевод |» → список строк (правило твоего промпта для скриншотов). Шапку таблицы пропускаем."""
    rows = []
    lines = [x.strip() for x in str(text or "").splitlines()]
    sep = re.compile(r"^\|[\s:|-]+\|$")
    for i, line in enumerate(lines):
        if not line.startswith("|") or sep.match(line):
            continue
        if i + 1 < len(lines) and sep.match(lines[i + 1]):
            continue                                   # строка над |---| — это шапка
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 2 and not cells[1].lower().startswith("перевод"):
            rows.append({"src": cells[0], "tr": cells[1].strip("«»\" ")})
    return rows


def ai_translate_image(cfg, data_url):
    a = dict(cfg.get("ai") or {})
    if (a.get("provider") or "off") == "off":
        raise RuntimeError("Переводчик работает по твоим правилам через нейросеть — подключи её: Настройки → Нейросеть")
    p = AI_PRESETS.get(a["provider"], AI_PRESETS["custom"])
    if p["key"] and not a.get("key"):
        raise RuntimeError("нет ключа для " + p["name"])
    model = ai_vision_pick(a) or a.get("model")
    if not model:
        raise RuntimeError("нет модели, которая видит картинки")
    body = {"model": model, "temperature": 0.2, "max_tokens": 1500,
            "messages": [{"role": "system", "content": ai_prompt()},
                         {"role": "user", "content": [{"type": "image_url", "image_url": {"url": data_url}}]}]}
    t0 = time.time()
    out = ai_chat(a.get("base") or p["base"], a.get("key"), body, timeout=60)
    rows = parse_table(out)
    r = {"rows": rows, "model": model, "ms": int((time.time() - t0) * 1000)}
    if not rows:
        r.update(parse_ai(out))
    return r


def ai_pick(ids, provider):
    for w in AI_PRESETS.get(provider, {}).get("pick", []):
        for i in ids:
            if w in i.lower():
                return i
    return ids[0] if ids else ""


GENERIC_PROMPT = ("Ты переводчик игрового чата Dota 2. Переводи живо и коротко, как пишут игроки, а не дословно. "
                  "Ответ: сначала перевод в блоке ``` для копирования (только перевод), затем строка **Перевод:** «смысл по-русски», "
                  "затем при необходимости **Другие варианты:** списком «- **вариант** — «перевод»». Без разбора по частям.")


def ai_prompt():
    for path in (PROMPT_PATH, os.path.join(HERE, "translator_prompt_default.txt")):
        try:
            with open(path, encoding="utf-8") as f:
                t = f.read().strip()
                if t:
                    return t
        except OSError:
            pass
    return GENERIC_PROMPT


LANG_RU = {"zh-CN": "китайский", "zh-TW": "китайский (традиционный)", "en": "английский", "ru": "русский", "uk": "украинский",
           "es": "испанский", "pt": "португальский", "de": "немецкий", "tr": "турецкий", "ko": "корейский", "ja": "японский",
           "vi": "вьетнамский", "th": "тайский", "pl": "польский", "fr": "французский"}


def parse_ai(text):
    """Ответ по правилам промпта: блок ``` — перевод для копирования, «Перевод:» — смысл, «Другие варианты» — список."""
    t = str(text or "").strip()
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()        # рассуждения локальных моделей
    blk = re.search(r"```[a-zA-Z-]*\n?(.*?)```", t, re.S)
    main = (blk.group(1) if blk else "").strip()
    rest = (t[:blk.start()] + t[blk.end():]) if blk else t
    mean = ""
    m = re.search(r"Перевод:\**\s*«([^»]+)»", rest) or re.search(r"Перевод:\**\s*(.+)", rest)
    if m:
        mean = m.group(1).strip().strip("«»\"")
    variants = []
    for v in re.finditer(r"^\s*[-•*]\s+\**([^*\n]+?)\**\s*[—–-]+\s*«?([^»\n]+)»?\s*$", rest, re.M):
        a, b = v.group(1).strip(), v.group(2).strip()
        if a and not a.lower().startswith("другие"):
            variants.append({"text": a, "mean": b})
    if not main and not variants:                  # модель ответила таблицей «Китайский | Перевод» (правило для скриншотов)
        rows = parse_table(rest)
        if rows:
            main, mean = rows[0]["src"], mean or rows[0]["tr"]
            variants = [{"text": x["src"], "mean": x["tr"]} for x in rows[1:]]
    if not main:                                   # модель не дала блок — берём первую содержательную строку
        lines = [x for x in rest.splitlines() if x.strip() and "Перевод:" not in x and not x.strip().startswith(("-", "*", "#"))]
        main = lines[0].strip() if lines else t
    clean = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", main).strip()   # ***ники*** — без звёздочек, их копируем в чат
    return {"main": main, "copy": clean, "mean": mean, "variants": variants[:6], "raw": t}


TR_TONES = {"polite": "Тон этого ответа: вежливо и дружелюбно.",
            "rude": "Тон этого ответа: дерзко и по-игровому, с подколкой, но без мата и оскорблений.",
            "short": "Тон этого ответа: максимально коротко, как пишут в спешке во время файта.",
            "fun": "Тон этого ответа: с юмором, как мем из игрового чата."}
TR_STYLES = ("classic", "chat", "compact", "duo", "book", "assist")
SKIN_DEF = {"accent": "auto", "glow": 55, "radius": "soft", "font": "wide", "grid": True, "clock": True, "sec": False,
            "date": False, "weather": False,
            "round": False, "hudbar": True, "hudfloat": True, "glass": 70}
SKIN_ENUM = {"accent": ("auto", "white", "ice", "violet", "gold", "mint", "rose"), "radius": ("soft", "round", "sharp"),
             "font": ("thin", "regular", "wide")}


def skin_clean(c):
    out = dict(SKIN_DEF)
    for k, v in (c or {}).items():
        if k not in SKIN_DEF:
            continue
        d = SKIN_DEF[k]
        if k in SKIN_ENUM:
            if v in SKIN_ENUM[k]:
                out[k] = v
        elif isinstance(d, bool):
            out[k] = bool(v)
        else:
            try:
                out[k] = max(0, min(100, int(float(v))))
            except (TypeError, ValueError):
                pass
    return out


ASSIST_ACTIONS = ("page", "lux", "theme", "skin", "tr_style", "lobby_overlay", "soundpad", "translator", "pb_add", "phrase_add", "copy", "bg", "weather_city")


def assist_prompt(core):
    c = core.cfg
    sk = skin_clean(c.get("ui_custom"))
    keys = {"оверлей лобби": c.get("lob_key") or "не задана", "окно перевода": c.get("tr_key") or "Alt+T",
            "быстрый перевод": c.get("qt_key") or "Alt+Y", "пауза биндов": c.get("pause_key") or "не задана"}
    now = {"оформление": ["Акрил", "Люкс", "Люкс + HUD"][max(0, min(2, int(c.get("ui_lux", 0) or 0)))], "тема": c.get("ui_theme", "dark"),
           "фон": c.get("ui_bg", "aurora"), "вид переводчика": c.get("tr_style", "classic"), "свой стиль": sk, "клавиши": keys,
           "фраз в разговорнике": len(c.get("phrasebook") or []), "быстрых фраз": len(c.get("phrases") or [])}
    return ("Ты — встроенный помощник программы Dota Checker (Windows-помощник для Dota 2). Отвечай по-русски, коротко и по делу, "
            "как друг-геймер. Объясняй, где что находится в программе, и сам меняешь настройки, если тебя просят.\n\n"
            "ЧТО УМЕЕТ ПРОГРАММА (вкладки сверху, Ctrl+1…8):\n"
            "1 Лобби — игроки текущей катки: ранги (OpenDota), винрейт, стоимость инвентаря, цвет ника по цене инвентаря (синий/оранжевый/красный/золотой), "
            "оверлей лобби поверх Dota (клавиша, прозрачность, «сам в начале матча»), файл Игроки.txt с заметками о знакомых.\n"
            "2 Матчи — последние игры, MMR (задаётся один раз, дальше считается сам), подробности матча.\n"
            "3 Мета — сильные герои по позициям (D2PT, 7000+ MMR), сортировка по винрейту/пикам, билд: стартовые предметы, предметы по минутам, прокачка. Обновляется при каждом запуске.\n"
            "4 Инвентарь — стоимость инвентаря любого Steam-профиля (Dota 2, CS2, TF2, Rust, PUBG, Steam).\n"
            "5 Переводчик — перевод на китайский по правилам пользователя (промпт в Настройки → Нейросеть), виды: Классика, Чат, Компакт, Две колонки, Разговорник, Помощник (ты). "
            "Разговорник — свои фразы по-русски с переводом, хранятся всегда. Перевод картинок: Ctrl+V скриншота.\n"
            "6 Саундпад — фразы в микрофон через VB-Cable по горячим клавишам, оверлей саундпада (F6/F7 по умолчанию).\n"
            "7 Бинды — фраза в чат Dota по кнопке или колесу мыши, с переводом перед записью, «Записать в Dota».\n"
            "8 Настройки — Профиль, Ключи и цены (Steam API ключ, LZT), Игра и вид (папка Dota, цвета ников, -condebug, фон, тема, Оформление: Акрил/Люкс/Люкс+HUD, "
            "Свой стиль: акцент, свечение, плотность панелей, скругления, заголовки, часы, секунды, дата, погода, сетка, круглые углы окон, HUD-панели), Нейросеть, В игре, Версии, Помощь.\n"
            "Ctrl+K — поиск по программе. Ctrl+Shift+L — переключить оформление. Капля — маленький помощник в углу.\n"
            "Программа не читает память игры и не делает ничего запрещённого — только Steam/OpenDota/D2PT и файлы Dota.\n\n"
            "ТЕКУЩИЕ НАСТРОЙКИ: " + json.dumps(now, ensure_ascii=False) + "\n\n"
            "КАК МЕНЯТЬ НАСТРОЙКИ: если пользователь просит что-то включить/выключить/открыть/добавить — сделай это, добавив В КОНЦЕ ответа блок\n"
            "```actions\n[{\"do\":\"...\", ...}]\n```\nДоступно только это:\n"
            "{\"do\":\"page\",\"v\":\"lobby|matches|meta|inv|chat|sound|binds|settings\"} — открыть вкладку;\n"
            "{\"do\":\"lux\",\"v\":0|1|2} — Акрил/Люкс/Люкс+HUD;  {\"do\":\"theme\",\"v\":\"dark|light\"};  {\"do\":\"bg\",\"v\":\"aurora|photo\"};\n"
            "{\"do\":\"skin\",\"v\":{…}} — свой стиль, ключи: accent(auto|white|ice|violet|gold|mint|rose), glow(0-100), glass(0-100), radius(sharp|soft|round), "
            "font(thin|regular|wide), clock, sec, date, weather, grid, round, hudbar, hudfloat (true/false);\n"
            "{\"do\":\"tr_style\",\"v\":\"classic|chat|compact|duo|book|assist\"};\n"
            "{\"do\":\"lobby_overlay\"} / {\"do\":\"soundpad\"} / {\"do\":\"translator\"} — показать/скрыть окно поверх игры;\n"
            "{\"do\":\"pb_add\",\"v\":\"фраза по-русски\"} — перевести и сохранить в разговорник;  {\"do\":\"phrase_add\",\"v\":\"текст\"} — быстрая фраза переводчика;\n"
            "{\"do\":\"copy\",\"v\":\"текст\"} — скопировать в буфер;  {\"do\":\"weather_city\",\"v\":\"город\"} — город для погоды.\n"
            "Не выдумывай функций, которых нет в списке. Если чего-то не умеешь — честно скажи и подскажи, где это сделать руками. "
            "Ключи (Steam, LZT, нейросети) никогда не проси прислать в чат — их вставляют сами в Настройки → Ключи.")



def win_round(h, radius):
    """Скруглённые углы окна поверх игры средствами Windows 11 (DWM) — только внешний вид, на перетаскивание и клики не влияет.
    radius=0 — прямые углы. На Windows 10 просто ничего не меняется."""
    import ctypes
    try:
        pref = ctypes.c_int(2 if radius else 1)            # DWMWCP_ROUND / DWMWCP_DONOTROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 33, ctypes.byref(pref), 4)
        return True
    except Exception:
        return False


def ai_translate(cfg, text, target, tone=None):
    """Перевод нейросетью. Для китайского — твои правила из translator_prompt.txt, для остальных языков — общий игровой промпт."""
    a = dict(cfg.get("ai") or {})
    prov = a.get("provider") or "off"
    if prov == "off":
        raise RuntimeError("нейросеть не настроена")
    p = AI_PRESETS.get(prov, AI_PRESETS["custom"])
    base = a.get("base") or p["base"]
    if p["key"] and not a.get("key"):
        raise RuntimeError("нет ключа для " + p["name"])
    model = a.get("model") or ""
    if not model:
        model = ai_pick(ai_models(a), prov)
        if not model:
            raise RuntimeError("в " + p["name"] + " нет загруженной модели")
    sys_p = ai_prompt()          # только твои правила из translator_prompt.txt — ничего от себя не добавляю
    if tone in TR_TONES:         # тон добавляется только если ты сам его выбрал
        sys_p += "\n\n" + TR_TONES[tone]
    user = text
    body = {"model": model, "temperature": 0.4, "max_tokens": 700,
            "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user}]}
    t0 = time.time()
    out = ai_chat(base, a.get("key"), body, timeout=40 if prov == "lmstudio" else 25)
    r = parse_ai(out)
    r.update(model=model, provider=prov, ms=int((time.time() - t0) * 1000))
    return r


def translate(text, target="ru", source="auto"):
    url = ("https://translate.googleapis.com/translate_a/single?client=gtx&dt=t&"
           + urllib.parse.urlencode({"sl": source, "tl": target, "q": text}))
    d = http_json(url, timeout=10)
    if not d or not d[0]:
        raise RuntimeError("пустой ответ переводчика")
    return "".join(x[0] for x in d[0] if x and x[0]), (d[2] if len(d) > 2 else "?")


# -------------------------------------------------------------- горячие клавиши

VK = {**{f"F{i}": 0x6F + i for i in range(1, 25)},
      **{f"NUM{i}": 0x60 + i for i in range(10)},
      **{str(i): 0x30 + i for i in range(10)},
      **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
      "INSERT": 0x2D, "DELETE": 0x2E, "HOME": 0x24, "END": 0x23, "PAGEUP": 0x21, "PAGEDOWN": 0x22,
      "PAUSE": 0x13, "NUM*": 0x6A, "NUM+": 0x6B, "NUM-": 0x6D, "NUM/": 0x6F, "NUM.": 0x6E,
      "XBUTTON1": None, "XBUTTON2": None}
MODS = {"ALT": 1, "CTRL": 2, "SHIFT": 4, "WIN": 8}


def parse_hotkey(s):
    if not s:
        return None
    mods, vk = 0, None
    for part in s.replace(" ", "").upper().split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif VK.get(part):
            vk = VK[part]
        else:
            return None
    return (mods | 0x4000, vk) if vk else None  # 0x4000 = MOD_NOREPEAT


class HotkeyThread(threading.Thread):
    """Глобальные хоткеи через RegisterHotKey — не перехватывают мышь и не мешают игре."""

    def __init__(self, on_hotkey, on_key=None):
        super().__init__(daemon=True)
        self.on_hotkey = on_hotkey
        self.on_key = on_key            # Enter / Esc — для паузы биндов, пока открыт чат
        self.q = queue.Queue()
        self.tid = None
        self._hook = self._proc = None
        self.failed = []                 # клавиши, которые заняла другая программа

    def set_keys(self, mapping):  # {"Ctrl+Num1": callback_id}
        self.q.put(mapping)
        if self.tid:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0400, 0, 0)

    def run(self):
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes
        u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
        self.tid = k32.GetCurrentThreadId()
        msg = wintypes.MSG()
        u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        ids = {}
        if self.on_key:
            try:
                LRESULT = ctypes.c_ssize_t
                PROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
                u32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
                u32.CallNextHookEx.restype = LRESULT
                u32.SetWindowsHookExW.argtypes = [ctypes.c_int, PROC, ctypes.c_void_p, wintypes.DWORD]
                u32.SetWindowsHookExW.restype = ctypes.c_void_p
                k32.GetModuleHandleW.restype = ctypes.c_void_p

                def proc(code, wp, lp, _u=u32):
                    try:
                        if code == 0 and wp in (0x100, 0x104):        # только смотрим, ничего не блокируем
                            vk = ctypes.cast(lp, ctypes.POINTER(wintypes.DWORD))[0]
                            if vk in (0x0D, 0x1B):
                                self.q.put(("key", vk))
                                _u.PostThreadMessageW(self.tid, 0x0400, 0, 0)
                    except Exception:
                        pass
                    return _u.CallNextHookEx(None, code, wp, lp)
                self._proc = PROC(proc)
                self._hook = u32.SetWindowsHookExW(13, self._proc, k32.GetModuleHandleW(None), 0)
            except Exception as e:
                log("kbd hook", e)
        while True:
            try:
                mapping = self.q.get_nowait()
                if isinstance(mapping, tuple):
                    try:
                        self.on_key(mapping[1])
                    except Exception as e:
                        log("on_key", e)
                    continue
                for i in list(ids):
                    u32.UnregisterHotKey(None, i)
                ids.clear()
                n = 1
                failed = []
                for key, cid in mapping.items():
                    hk = parse_hotkey(key)
                    if hk and u32.RegisterHotKey(None, n, hk[0], hk[1]):
                        ids[n] = cid
                        n += 1
                    elif hk:
                        failed.append(key)
                        log("hotkey busy", key)
                self.failed = failed
            except queue.Empty:
                pass
            if not self.q.empty():
                continue
            if u32.GetMessageW(ctypes.byref(msg), None, 0, 0) <= 0:
                break
            if msg.message == 0x0312 and msg.wParam in ids:  # WM_HOTKEY
                self.on_hotkey(ids[msg.wParam])


# ---------------------------------------------------------------- саундпад

class SoundPad:
    def __init__(self):
        self.ok = False
        self.err = ""
        self.playing = []
        self.voice = None
        self.gain = 1.0
        self._audio = {}              # путь -> (mtime, данные, частота): mp3 декодируется один раз
        self._alock = threading.Lock()
        try:
            import sounddevice as sd
            import soundfile as sf
            import numpy as np
            self.sd, self.sf, self.np = sd, sf, np
            self.ok = True
        except Exception as e:
            self.err = f"{e.__class__.__name__}: {e}"

    def _mme(self):
        apis = self.sd.query_hostapis()
        return next((i for i, a in enumerate(apis) if a["name"] == "MME"), None)

    def outputs(self):
        if not self.ok:
            return []
        mme = self._mme()
        return [d["name"] for d in self.sd.query_devices()
                if d["max_output_channels"] > 0 and (mme is None or d["hostapi"] == mme)]

    def inputs(self):
        if not self.ok:
            return []
        mme = self._mme()
        return [d["name"] for d in self.sd.query_devices()
                if d["max_input_channels"] > 0 and (mme is None or d["hostapi"] == mme) and "CABLE" not in d["name"]]

    def default_output(self):
        try:
            return self.sd.query_devices(self.sd.default.device[1])["name"]
        except Exception:
            return ""

    def _in_index(self, name):
        mme = self._mme()
        for i, d in enumerate(self.sd.query_devices()):
            if d["max_input_channels"] > 0 and (mme is None or d["hostapi"] == mme) and (d["name"] == name or (not name and i == self.sd.default.device[0])):
                return i
        return None

    def _index(self, name):
        if not name:
            return None
        mme = self._mme()
        for i, d in enumerate(self.sd.query_devices()):
            if d["name"] == name and d["max_output_channels"] > 0 and (mme is None or d["hostapi"] == mme):
                return i
        return None

    # --- голос: микрофон -> CABLE Input, чтобы в Dota был и голос, и фразы
    def running(self):
        return self.voice is not None

    def set_gain(self, vol):
        self.gain = float(vol)       # громкость голоса меняется на лету, без перезапуска потока

    def start_passthrough(self, in_name, out_name, vol=1.0):
        self.stop_passthrough()
        if not self.ok:
            return "нет библиотек"
        oi, ii = self._index(out_name), self._in_index(in_name)
        if oi is None or ii is None:
            return "нет устройства"
        np = self.np
        self.gain = float(vol)

        def cb(indata, outdata, frames, t, status):
            x = indata * self.gain
            outdata[:] = np.clip(np.repeat(x[:, :1], 2, axis=1) if x.shape[1] == 1 else x[:, :2], -1, 1)
        try:
            self.voice = self.sd.Stream(device=(ii, oi), channels=(1, 2), samplerate=48000, dtype="float32",
                                        latency="low", callback=cb)
            self.voice.start()
            return "ok"
        except Exception as e:
            log("passthrough", e)
            self.voice = None
            return f"ошибка: {e}"

    def stop_passthrough(self):
        v, self.voice = self.voice, None
        if v:
            try:
                v.stop()
                v.close()
            except Exception:
                pass

    # --- фразы
    def load(self, path):
        """Декодированная фраза из памяти; первый раз читаем с диска."""
        mt = os.path.getmtime(path)
        with self._alock:
            c = self._audio.get(path)
            if c and c[0] == mt:
                return c[1], c[2]
        data, sr = self.sf.read(path, dtype="float32", always_2d=True)
        if data.shape[1] == 1:
            data = self.np.repeat(data, 2, axis=1)
        data = self.np.ascontiguousarray(data[:, :2])
        if data.nbytes < 150_000_000:
            with self._alock:
                if len(self._audio) >= 64:
                    self._audio.pop(next(iter(self._audio)))
                self._audio[path] = (mt, data, sr)
        return data, sr

    def preload(self, paths):
        for p in paths:
            try:
                if os.path.getsize(p) < 3_000_000:
                    self.load(p)
            except Exception as e:
                log("preload", p, e)

    def stop(self):
        evs, self.playing = self.playing, []
        for ev in evs:
            ev.set()

    def play(self, path, mic_dev, mon_dev, mic_vol, mon_vol):
        """Запускает фразу, возвращает её длительность в секундах."""
        if not self.ok:
            raise RuntimeError("саундпад недоступен: " + self.err)
        self.stop()
        data, sr = self.load(path)
        stop = threading.Event()
        self.playing.append(stop)
        targets = []
        mi = self._index(mic_dev)
        if mi is not None:
            targets.append((mi, mic_vol))
        if mon_dev and mon_dev != mic_dev:
            mo = self._index(mon_dev)
            if mo is not None and mon_vol > 0:
                targets.append((mo, mon_vol))
        if not targets:
            targets.append((None, mic_vol))

        def worker(dev, vol):
            try:
                with self.sd.OutputStream(samplerate=sr, channels=2, dtype="float32", device=dev) as st:
                    block = 2048
                    for i in range(0, len(data), block):
                        if stop.is_set():
                            break
                        st.write(self.np.clip(data[i:i + block] * vol, -1, 1))
            except Exception as e:
                log("sound", dev, e)
        for dev, vol in targets:
            threading.Thread(target=worker, args=(dev, vol), daemon=True).start()
        return len(data) / float(sr)


# ---------------------------------------------------------------- биндер

BIND_FILE = "companion_binds.cfg"


def write_binds(dota_path, binds):
    cfg_dir = os.path.join(dota_path, "cfg")
    os.makedirs(cfg_dir, exist_ok=True)
    lines = ["// создано Dota 2 Companion — не редактируй вручную"]
    for b in binds:
        key = re.sub(r"[^a-z0-9_]", "", str(b.get("key", "")).lower())
        text = " ".join(str(b.get("text", "")).replace('"', "'").replace(";", ",").split())   # без переводов строк
        if not key or not text:
            continue
        cmd = "say_team" if b.get("channel") == "team" else "say"
        lines.append(f'bind "{key}" "{cmd} {text}"')
    with open(os.path.join(cfg_dir, BIND_FILE), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    auto = os.path.join(cfg_dir, "autoexec.cfg")
    existing = ""
    if os.path.isfile(auto):
        with open(auto, encoding="utf-8", errors="replace") as f:
            existing = f.read()
    if "exec companion_binds" not in existing:
        with open(auto, "a", encoding="utf-8") as f:
            f.write(("\n" if existing and not existing.endswith("\n") else "") + "exec companion_binds\n")


# ------------------------------------------------------------------ ядро

class Core:
    """Состояние программы; методы api_* вызываются из интерфейса."""

    def __init__(self):
        self.cfg = load_config()
        self.profile = load_json(PROFILE_PATH, {})
        self.authed = bool(self.profile.get("hash") and self.profile.get("remember"))
        self._auth_fail = 0
        steam = find_steam_path()
        if not self.cfg["dota_path"] or not os.path.isdir(self.cfg["dota_path"]):
            self.cfg["dota_path"] = find_dota_path(steam) or ""
        if not self.cfg["my_account_id"]:
            self.cfg["my_account_id"] = find_my_account(steam)
        save_json(CONFIG_PATH, self.cfg)
        if not self.cfg.get("sounds_dir") or not os.path.isdir(self.cfg["sounds_dir"]):
            pak = os.path.join(os.path.expanduser("~"), "Desktop", "пак")
            self.cfg["sounds_dir"] = pak if os.path.isdir(pak) else SOUNDS_DIR
            save_json(CONFIG_PATH, self.cfg)
        self.svc = Services(self.cfg)
        threading.Thread(target=lambda: (self.svc.price_book(570), self.svc.hero_info()), daemon=True).start()
        self.sound = SoundPad()
        self.lock = threading.Lock()
        self.status = "Готово"
        self.lobby = {"phase": "unknown", "stage": "", "stage_ru": "", "since": None, "state": "Проверяю…", "note": "",
                      "match": None, "players": []}
        self.server_id = None
        self._wake, self._check_lock = threading.Event(), threading.Lock()
        self._proc, self._my_srv, self._rt_next, self._starting, self._gen = (0.0, None), (0.0, None), 0.0, 0.0, 0
        self._rt_note, self._roster_busy = "", False
        self.jobs = {}                 # job-id -> текст «что сейчас делаю» для индикатора проверки
        self.now = None                # {"name", "until"} — какая фраза играет сейчас
        self.ovl_win, self.ovl_factory, self._ovl_visible = None, None, False
        self._ovl_lock, self._ovl_t = threading.RLock(), 0.0
        self._drag_lock = threading.Lock()
        self.lob_win, self.lob_factory, self._lob_visible, self._lob_t, self._live_next = None, None, False, 0.0, 0.0
        self._live_fail, self._md_done, self._md_next, self._md_busy, self._md_try = 0, set(), 0.0, False, 0
        self._md_req = set()
        self.hist = PlayerHistory(HIST_PATH)
        self.mlog = MatchLog(MATCHES_PATH)
        if not self.mlog.data.get("seeded"):
            try:                                        # матчи, которые уже записаны в «Игроки.txt»
                self.hist.load()
                for r in list(self.hist.data.values()):
                    if str(r.get("match") or "").isdigit():
                        try:
                            t = time.mktime(time.strptime(r.get("last") or "", "%Y-%m-%d %H:%M"))
                        except ValueError:
                            t = 0
                        self.mlog.data["own"].setdefault(str(r["match"]), {"t": t})
                self.mlog.data["seeded"] = True
                self.mlog.save()
            except Exception as e:
                log("match seed", e)
        self._ml_fail = {}
        self._ml_busy, self._ml_inv = False, set()
        self.binds_paused, self.chat_open, self._chat_t = False, False, 0.0
        self.rosh_t = 0.0
        self.clock_adj, self._clock_mid = 0, None
        self.tr_win, self.tr_factory, self._tr_visible, self._tr_prev = None, None, False, 0
        self.qt_factory, self.qt_win, self._qt_visible, self._qt_busy = None, None, False, False
        self.qt = {"state": "idle", "t": 0, "kind": "", "src": "", "res": None, "err": ""}
        threading.Thread(target=self._keep_on_top, daemon=True).start()
        threading.Thread(target=self._prewarm_heroes, daemon=True).start()
        if "rosh_key" in self.cfg:                  # таймер Рошана убран из программы — клавишу освобождаем
            self.cfg.pop("rosh_key", None)
            self.cfg.setdefault("qt_key", "Alt+Y")
            try:
                save_json(CONFIG_PATH, self.cfg)
            except Exception:
                pass
        if not self.cfg.get("buddy_v2"):          # новая Капля — включаем один раз, дальше как выберешь
            self.cfg.update(buddy_v2=True, buddy=True)
            try:
                save_json(CONFIG_PATH, self.cfg)
            except Exception:
                pass
        if not self.cfg.get("alpha_v2"):          # полупрозрачность WebView2 на части ПК даёт «просвечивание» — по умолчанию сплошные
            self.cfg.update(alpha_v2=True, ovl_alpha=1.0, lob_alpha=1.0)
            try:
                save_json(CONFIG_PATH, self.cfg)
            except Exception:
                pass
        self._voice_sig = None
        self._log_sig, self._log_info = None, None
        self.hotkeys = HotkeyThread(self._hotkey, self._on_key)
        self.hotkeys.start()
        self._apply_hotkeys()
        self.voice_state = "выкл"
        self._voice_apply()
        if self.sound.ok:
            threading.Thread(target=self._preload_sounds, daemon=True).start()
        threading.Thread(target=self._lobby_loop, daemon=True).start()

    def _preload_sounds(self):
        try:
            d = self._sdir()
            self.sound.preload([os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(SND_EXT)])
        except Exception as e:
            log("preload", e)

    def _targets(self):
        """(куда играть фразы для микрофона Dota, куда — себе в наушники, все выходы)."""
        outs = self.sound.outputs() if self.sound.ok else []
        mic = self.cfg["sound_device"] or next((o for o in outs if "CABLE Input" in o), "")
        mon = self.cfg["monitor_device"] or (self.sound.default_output() if self.sound.ok else "")
        if mon and "CABLE" in mon:
            mon = ""
        return mic, mon, outs

    def _cable(self):
        return self._targets()[0]

    def _voice_apply(self):
        if not self.sound.ok:
            self.voice_state = "нет библиотек"
            return
        cable = self._cable()
        want = bool(self.cfg.get("voice_passthrough") and cable and "CABLE" in cable)
        vol = float(self.cfg.get("voice_volume", 1.0))
        sig = (want, cable, self.cfg.get("voice_input", ""))
        if want and sig == self._voice_sig and self.sound.running():
            self.sound.set_gain(vol)         # поменялась только громкость — поток не трогаем, щелчков нет
            return
        self._voice_sig = sig
        if want:
            r = self.sound.start_passthrough(self.cfg.get("voice_input", ""), cable, vol)
            self.voice_state = "вкл" if r == "ok" else r
        else:
            self.sound.stop_passthrough()
            self.voice_state = "выкл" if cable else "нет VB-Cable"

    # ---------- общее
    def api_state(self):
        with self.lock:
            n = self.now
            play = {"name": n["name"], "left": round(n["until"] - time.time(), 2)} if n and n["until"] > time.time() else None
            return {"status": self.status, "lobby": self.lobby, "playing": play,
                    "has_key": bool(self.cfg.get("steam_api_key")),
                    "has_lzt": bool(self.cfg.get("lzt_token") or shared_lzt()), "me": self.cfg.get("my_account_id")}

    def set_status(self, s):
        with self.lock:
            self.status = s

    def api_open_url(self, url):
        url = str(url)
        if not url.startswith(("https://", "http://")):
            return False
        if sys.platform == "win32":
            try:
                os.startfile(url)          # самый надёжный способ в Windows — браузер по умолчанию
                return True
            except OSError as e:
                log("open_url startfile", e)
        if not webbrowser.open(url):
            raise RuntimeError("не удалось открыть браузер")
        return True

    # ---------- лобби
    def _lobby_loop(self):
        while True:
            try:
                self._lobby_check()
            except Exception:
                log("lobby", traceback.format_exc())
            self._wake.wait(2.0)         # состояние обновляем каждые ~2 секунды
            self._wake.clear()

    def _set_lobby(self, **kw):
        with self.lock:
            self.lobby.update(kw)

    def api_lobby_refresh(self):
        self.server_id = None
        self._gen += 1                       # прежняя загрузка инвентарей остановится, начнётся новая
        self._log_sig, self._rt_next, self._proc, self._my_srv = None, 0.0, (0.0, None), (0.0, None)
        self._wake.set()
        return True

    def _dota_running(self):
        t, v = self._proc
        if time.time() - t < 2.5:
            return v
        v = dota_running()
        self._proc = (time.time(), v)
        return v

    def _phase_from_steam(self, running, me, key, now):
        """Лога нет (не включён -condebug) — определяем грубо: процесс + Steam."""
        hint = "Включи -condebug в параметрах запуска Dota — тогда статус (поиск, принятие игры) будет точным"
        if running is False:
            return "closed", None, None, ""
        if not key or not me:
            return ("menu" if running else "unknown"), None, None, hint
        t, cached = self._my_srv
        if cached is None or now - t > 10:
            try:
                cached = self.svc.my_server(me)
            except Exception as e:
                cached = (None, f"Steam: {e}")
            self._my_srv = (now, cached)
        srv, st = cached
        if srv:
            return "match", None, {"lobby": "", "account": me, "match_id": "", "server": srv, "stage": "", "stage_ru": ""}, ""
        if st.startswith("в игре"):
            return "closed", None, None, "Сейчас запущена другая игра"
        if st.startswith("не в Dota"):
            return ("menu" if running else "closed"), None, None, hint
        if st.startswith("в Dota"):
            return "menu", None, None, hint
        return "unknown", None, None, st

    def _lobby_check(self):
        if not self._check_lock.acquire(blocking=False):
            return
        try:
            self._lobby_check_inner()
        finally:
            self._check_lock.release()

    def _lobby_check_inner(self):
        now = time.time()
        me, key = self.cfg.get("my_account_id"), self.cfg.get("steam_api_key")
        running = self._dota_running()
        info, age, dp = None, None, self.cfg.get("dota_path") or ""
        newest = console_files(dp)[-1] if dp else None
        if newest:
            try:
                age, sig = now - newest[0], (newest[0], newest[1], newest[2])
                if sig != self._log_sig:      # лог не менялся — не разбираем 3 МБ заново
                    text, _ = read_console(dp)
                    self._log_info, self._log_sig = analyze_log(text), sig
                    try:
                        st = parse_status(text)
                        # status из этого матча: его ID совпал или он введён после подключения к матчу
                        mid_now = ((self._log_info or {}).get("match") or {}).get("match_id") or ""
                        conn = text.rfind("connecting to MatchID")
                        if st and (st["match_id"] == mid_now or (not st["match_id"] and conn >= 0 and text.count("\n", 0, conn) < st["line"])):
                            self._status = dict(st, mid=mid_now, at=now)
                    except Exception as e:
                        log("status parse", e)
                info = self._log_info
            except Exception as e:
                log("console parse", e)
        note, match, phase = "", None, None
        if info is not None:
            phase = decide_phase(info, running, age, now)
            if phase == "starting":
                self._starting = self._starting or now
                if now - self._starting > 75:      # процесс есть, а лог молчит — -condebug не включён
                    phase, info = None, None
            else:
                self._starting = 0.0
        if info is not None and phase:
            since = info["since"] if phase == info["phase"] else None
            match = info["match"] if phase in ("match", "post") else None
        else:
            phase, since, match, note = self._phase_from_steam(running, me, key, now)
        stage_ru = match["stage_ru"] if match else ""
        note = note or (self._rt_note if phase == "match" else "")
        if match and match.get("match_id") != self._clock_mid:
            self._clock_mid, self.clock_adj = match.get("match_id"), 0
        self._set_lobby(phase=phase, since=since, stage=match["stage"] if match else "", stage_ru=stage_ru, note=note,
                        horn=(match or {}).get("horn"), pre=(match or {}).get("pre"),
                        state=PHASE_RU.get(phase, phase) + (f" · {stage_ru}" if phase == "match" and stage_ru else ""))
        try:
            if phase == "match" and match and match.get("match_id"):
                self.mlog.add_own(match["match_id"])
            self.mlog.snap_players(self.lobby.get("match"), self.lobby.get("players") or [])
        except Exception as e:
            log("match snap", e)
        if phase != "match" or not match:
            self._post_fill(now)
            return                            # состав прошлого матча остаётся на экране до следующей катки
        mid, srv = match["match_id"], match["server"]
        if (mid and str(self.lobby.get("match") or "") != mid) or (self.server_id and srv != self.server_id):
            self._gen += 1                    # новая катка — прошлых игроков убираем, их загрузку останавливаем
            self.server_id, self._rt_next, self._rt_note, self._rt_fail = None, 0.0, "", 0
            self._md_try, self._md_next, self._live_fail = 0, 0.0, 0
            self._set_lobby(match=mid or None, players=[], note="", winner="")
        st = getattr(self, "_status", None)
        if st and st.get("mid") == mid and mid and not (self.lobby.get("players") or []):
            self._status_roster(st, mid, me)
        if match.get("practice"):
            self._match_note("Это кастомное лобби: для таких игр Steam не отдаёт список игроков. В обычных, рейтинговых и турбо-играх всё загрузится само")
            return
        if not key:
            self._match_note("Нужен Steam API ключ — вкладка «Настройки»")
            return
        if not me:
            self._match_note("Не найден твой Steam ID — укажи в Настройках")
            return
        if srv == self.server_id:
            if now >= self._live_next and not self._roster_busy and self.lobby.get("players"):
                self._live_next = now + (3 if self._drafting() else 15)
                threading.Thread(target=self._live, args=(srv, self._gen), daemon=True).start()
            return
        if now < self._rt_next or self._roster_busy:
            return
        self._roster_busy = True              # список игроков тянем в отдельном потоке — слежение за Dota не стоит
        threading.Thread(target=self._roster, args=(srv, mid, me, self._gen), daemon=True).start()

    def _match_note(self, text):
        self._rt_note = text
        self._set_lobby(note=text)

    def _roster(self, srv, mid, me, gen):
        players = None
        try:
            try:
                rt = self.svc.realtime(srv)
            except Exception as e:
                started = self.lobby.get("stage") in ("GAME_IN_PROGRESS", "POST_GAME", "")
                if not started:                   # Steam отдаёт список только после горна — до него просто ждём
                    self._rt_next = time.time() + 3
                    self._match_note("Steam отдаёт список игроков после начала игры (горна) — как только начнётся, загружу сам")
                else:
                    self._rt_fail = getattr(self, "_rt_fail", 0) + 1
                    self._rt_next = time.time() + min(20, 3 + 2 * self._rt_fail)
                    self._match_note("Steam ещё не отдал список игроков — жду" if self._rt_fail < 10 else
                                     "Steam не отдаёт список игроков этого матча. Проверяю раз в 20 секунд")
                log("realtime", srv, e)
                return
            players = parse_realtime(rt, self.svc.hero_info())
            if len([p for p in players if p["account_id"]]) < 2:
                self._rt_next = time.time() + 4
                self._match_note("Жду, пока Steam покажет игроков (после выбора героев)…")
                return
            if gen != self._gen:
                return                        # пока ждали Steam, началась другая катка
            rt_mid = ((rt or {}).get("match") or {}).get("matchid", "")
            my_team = next((p["team"] for p in players if p["account_id"] == me), None)
            for p in players:
                p.update({"s64": str(acc_to_64(p["account_id"])) if p["account_id"] else "", "me": p["account_id"] == me,
                          "ally": (p["team"] == my_team) if my_team else None, "avatar": "", "rank": "…", "winrate": None,
                          "matches": None, "recent": "", "met": "", "inv": None, "inv_state": "…",
                          "h2w": None, "dota2w": None, "dota_all": None, "hrs_state": "…"})
            for p in players:
                if p["account_id"] and p["account_id"] != me:
                    r = self.hist.get(p["account_id"])
                    p["seen"] = {"games": r["games"], "with": r["with"], "against": r["against"], "last": r["last"],
                                 "note": r.get("note", ""), "heroes": r.get("heroes", "")} if r else None
            try:
                self.hist.add_match(players, mid or rt_mid, me)
            except Exception as e:
                log("history", e)
            self.server_id, self._rt_note, self._rt_fail = srv, "", 0
            self._live_next, self._live_fail, self._md_try, self._md_next = time.time() + (3 if self._drafting() else 10), 0, 0, time.time() + 60
            self._set_lobby(note="", match=mid or rt_mid, players=players)
            if self.cfg.get("lob_auto") and self.lob_factory is not None and not self._lob_visible:
                threading.Thread(target=lambda: self._safe(self.api_lobovl_toggle, True), daemon=True).start()
        except Exception:
            log("roster", traceback.format_exc())
            self._rt_next = time.time() + 6
            return
        finally:
            self._roster_busy = False
        self._lobby_fill(players, srv, gen)

    def _drafting(self):
        return self.lobby.get("stage") in ("HERO_SELECTION", "STRATEGY_TIME", "TEAM_SHOWCASE", "WAIT_FOR_MAP_TO_LOAD", "PRE_GAME")

    def _live(self, srv, gen):
        """Раз в 15 с во время катки: герои (если Steam отдал их позже), KDA, нетворс."""
        try:
            fresh = parse_realtime(self.svc.realtime(srv), self.svc.hero_info())
            self._live_fail = 0
        except Exception as e:
            self._live_fail += 1
            # Steam часто отвечает 400 — спрашиваем всю катку, без отказа. Пока идёт выбор героев — каждые 3 с:
            # на китайских серверах Steam отдаёт состав только в эти минуты, важно поймать момент, когда все уже выбрали
            self._live_next = time.time() + (3 if self._drafting() else min(40, 15 + 5 * self._live_fail))
            if self._live_fail in (1, 8, 50):
                log("live", f"попытка {self._live_fail}:", str(e)[:80])
            return
        if gen != self._gen:
            return
        for f in fresh:
            if not f["account_id"]:
                continue
            kw = {"nw": f["nw"], "kda": f["kda"]}
            if f["hero"]:
                kw.update(hero=f["hero"], hero_img=f["hero_img"])
            self._upd(f["account_id"], **kw)

    def _post_fill(self, now):
        """После матча (или если Steam так и не показал героев) берём героев и KDA из итогов матча."""
        L = self.lobby
        pl, mid = L.get("players") or [], str(L.get("match") or "")
        if not mid.isdigit() or mid in self._md_done or now < self._md_next or self._md_busy:
            return
        if not pl and L.get("phase") == "match":
            return
        if pl and all(p.get("hero") for p in pl) and L.get("phase") != "post" and not any(p.get("from_status") for p in pl):
            self._md_done.add(mid)
            return
        self._md_busy, gen = True, self._gen

        def work():
            try:
                try:
                    d = self.svc.od_match(mid)
                except Exception as e1:
                    if "404" in str(e1) and mid not in self._md_req:      # OpenDota ещё не знает матч — просим забрать его сейчас
                        self._md_req.add(mid)
                        self._safe(self.svc.od_request, mid)
                    try:
                        d = self.svc.match_details(mid)
                    except Exception as e2:
                        raise RuntimeError(f"OpenDota: {str(e1)[:60]}; Steam: {str(e2)[:60]}")
                heroes = self.svc.hero_info()
                cur = self.lobby.get("players") or []
                if gen == self._gen and (not cur or all(p.get("from_status") for p in cur)):
                    self._set_lobby(players=[])
                    self._roster_from_match(d, mid, heroes, gen)   # Steam за всю катку так и не дал состав — берём из итогов
                for x in d["players"]:
                    acc = x.get("account_id")
                    if not acc or acc == 4294967295:
                        continue
                    h = heroes.get(str(x.get("hero_id"))) or ["", ""]
                    kw = {"kda": f'{x.get("kills", 0)}/{x.get("deaths", 0)}/{x.get("assists", 0)}', "nw": x.get("net_worth") or x.get("gold")}
                    if h[0]:
                        kw.update(hero=h[0], hero_img=HERO_IMG.format(h[1]))
                    if gen == self._gen:
                        self._upd(acc, **kw)
                win = d.get("radiant_win")
                if win is not None and gen == self._gen:
                    self._set_lobby(winner="Radiant" if win else "Dire")
                self._md_done.add(mid)
            except Exception as e:
                self._md_try += 1
                self._md_next = time.time() + min(150, 20 * self._md_try)
                if self._md_try >= 40:
                    self._md_done.add(mid)
                if self._md_try in (1, 10, 40):
                    log("match details", mid, str(e)[:80])
            finally:
                self._md_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _status_roster(self, st, mid, me):
        """Состав по команде `status`: ники и команды. SteamID там нет — находим знакомых по нику в «Игроки.txt»,
        для них подтянутся ранги и инвентари. Если позже Steam отдаст состав — он заменит этот."""
        self.hist.load()
        by_name = {}
        for r in self.hist.data.values():
            by_name.setdefault(PlayerHistory._clean(r.get("name")).casefold(), []).append(r)
        players, used = [], set()
        for x in st["players"]:
            acc = 0
            if x.get("me") and me:
                acc = me
            else:
                c = by_name.get(PlayerHistory._clean(x["name"]).casefold()) or []
                if len(c) == 1 and str(c[0]["id"]).isdigit() and int(c[0]["id"]) not in used:
                    acc = int(c[0]["id"])
            if acc:
                used.add(acc)
            players.append({"account_id": acc, "team": x["team"], "slot": x["slot"], "name": x["name"], "hero": "", "hero_img": "", "nw": None, "kda": "",
                            "s64": str(acc_to_64(acc)) if acc else "", "me": bool(x.get("me")) or (bool(me) and acc == me),
                            "ally": x.get("ally"), "avatar": "", "rank": "…" if acc else "—", "winrate": None, "matches": None, "recent": "",
                            "met": "", "inv": None, "inv_state": "…" if acc else "нет SteamID", "h2w": None, "dota2w": None, "dota_all": None,
                            "hrs_state": "…" if acc else "", "from_status": True})
        for p in players:
            if p["account_id"] and not p["me"]:
                r = self.hist.get(p["account_id"])
                p["seen"] = {"games": r["games"], "with": r["with"], "against": r["against"], "last": r["last"],
                             "note": r.get("note", ""), "heroes": r.get("heroes", "")} if r else None
        self._set_lobby(players=players, note="Состав из команды status: ники точные, а команды status не показывает. Ранги и инвентари — у тех, кого программа знает по «Игроки.txt»; остальные подтянутся, когда Steam отдаст состав или после матча")
        log("status roster", len(players), "игроков, знакомых:", len(used))
        known = [p for p in players if p["account_id"]]
        if known:
            threading.Thread(target=self._lobby_fill, args=(known, None, self._gen), daemon=True).start()

    def api_status_bind(self, key="F8"):
        """Повесить `status` на клавишу в autoexec.cfg Dota — нажал в игре, и состав сразу у программы."""
        dp = self.cfg.get("dota_path") or ""
        if not dp or not os.path.isdir(dp):
            raise RuntimeError("не найдена папка Dota — укажи её в Настройках")
        key = str(key or "F8").strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{1,12}", key):
            raise RuntimeError("клавиша — например F8")
        cfgdir = os.path.join(dp, "cfg")
        os.makedirs(cfgdir, exist_ok=True)
        fn = os.path.join(cfgdir, "autoexec.cfg")
        try:
            with open(fn, encoding="utf-8", errors="replace") as f:
                old = f.read()
        except OSError:
            old = ""
        line = f'bind "{key}" "status"'
        lines = [x for x in old.splitlines() if not re.match(r'^\s*bind\s+"?[^"\s]+"?\s+"?status"?\s*$', x, re.I)]
        lines.append(line + "   // Dota 2 Companion: состав матча по команде status")
        with open(fn, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).strip("\n") + "\n")
        return {"ok": True, "key": key, "file": fn}

    def _roster_from_match(self, d, mid, heroes, gen):
        me = self.cfg.get("my_account_id")
        players = []
        for x in d.get("players") or []:
            acc = x.get("account_id") or 0
            if acc == 4294967295:
                acc = 0
            slot = x.get("player_slot") or 0
            players.append({"account_id": int(acc), "team": "Dire" if slot >= 128 else "Radiant", "slot": slot, "name": x.get("personaname") or "",
                            "hero": "", "hero_img": "", "nw": None, "kda": ""})
        if len([p for p in players if p["account_id"]]) < 2:
            return
        my_team = next((p["team"] for p in players if p["account_id"] == me), None)
        for p in players:
            p.update({"s64": str(acc_to_64(p["account_id"])) if p["account_id"] else "", "me": p["account_id"] == me,
                      "ally": (p["team"] == my_team) if my_team else None, "avatar": "", "rank": "…", "winrate": None,
                      "matches": None, "recent": "", "met": "", "inv": None, "inv_state": "…",
                      "h2w": None, "dota2w": None, "dota_all": None, "hrs_state": "…"})
            if p["account_id"] and p["account_id"] != me:
                r = self.hist.get(p["account_id"])
                p["seen"] = {"games": r["games"], "with": r["with"], "against": r["against"], "last": r["last"],
                             "note": r.get("note", ""), "heroes": r.get("heroes", "")} if r else None
        try:
            self.hist.add_match(players, mid, me)
        except Exception as e:
            log("history", e)
        self._set_lobby(players=players, note="")
        threading.Thread(target=self._lobby_fill, args=(players, None, gen), daemon=True).start()

    def _safe(self, fn, *a):
        try:
            return fn(*a)
        except Exception:
            log("safe", traceback.format_exc())

    def _upd(self, acc, **kw):
        with self.lock:
            for p in self.lobby["players"]:
                if p["account_id"] == acc:
                    newhero = kw.get("hero") and kw.get("hero") != p.get("hero")
                    p.update(kw)
                    if newhero and not p.get("me"):
                        threading.Thread(target=lambda a=acc, h=kw["hero"]: self._safe(lambda: self.hist.set(a, hero=h)), daemon=True).start()

    def _lobby_fill(self, players, srv, gen):
        """Порядок: аватары/ники → ранги всех (быстро) → винрейты; параллельно инвентари по 3 сразу; общие игры — в конце."""
        me = self.cfg.get("my_account_id")
        accs = sorted([p["account_id"] for p in players if p["account_id"]], key=lambda a: a != me)
        s64 = {p["account_id"]: p["s64"] for p in players}
        alive = lambda: self._gen == gen
        try:
            sm = self.svc.summaries([p["s64"] for p in players])
            for p in players:
                info = sm.get(p["s64"])
                if info:
                    self._upd(p["account_id"], avatar=info["avatar"], name=info["name"] or p["name"], profile=info["url"], panel=info.get("panel", False))
        except Exception as e:
            log("summaries", e)

        def stats():
            for acc in accs:                      # проход 1: ранги
                if not alive():
                    return
                try:
                    self._upd(acc, rank=self.svc.player_rank(acc)["rank"])
                except Exception as e:
                    log("od rank", acc, e)
                    self._upd(acc, rank="нет данных")
            myteam0 = next((p["team"] for p in players if p["account_id"] == me), None)
            order0 = sorted(accs, key=lambda a: (a == me, next((p["team"] == myteam0 for p in players if p["account_id"] == a), True)))
            for acc in order0:                    # проход 2: одним запросом — винрейт, число игр и любимые герои (сначала соперники)
                if not alive():
                    return
                try:
                    st = self.svc.player_heroes_full(acc)
                    kw = {"winrate": st["winrate"], "matches": st["matches"] or None}
                    if acc != me:
                        kw["top_heroes"] = st["top"]
                    if not st["matches"]:
                        cur = next((p.get("rank") for p in self.lobby.get("players") or [] if p["account_id"] == acc), "")
                        if cur in ("—", "нет данных"):
                            kw["rank"] = "скрыт"
                    self._upd(acc, **kw)
                except Exception as e:
                    log("od", acc, str(e)[:80])
            try:                                  # проход 3: с кем уже играл (тяжёлый запрос — последним)
                peers = self.svc.peers(me) if me else {}
                for acc in accs:
                    self._upd(acc, met="это ты" if acc == me else ("вместе {} · против {}".format(*peers[str(acc)]) if str(acc) in peers else "впервые"))
            except Exception as e:
                log("peers", e)

        def one_inv(acc):
            for attempt in range(3):          # лимит Steam (429) или обрыв сети — ждём и пробуем ещё, а не пишем сразу «ошибка»
                if not alive():
                    return
                try:
                    inv = self.svc.inventory(s64[acc], 570, "usd")
                    lk = inv.get("locked") or 0
                    self._upd(acc, inv=round(inv["total"], 2), inv_src=inv.get("src") or "",
                              inv_state=f"{inv.get('tradable_items', inv['count'])} в трейд" + (f" · +${lk:,.0f} в блоке" if lk >= 1 else ""))
                    return
                except Exception as e:
                    msg = str(e)
                    log("inv", acc, f"попытка {attempt + 1}: {msg[:160]}")
                    hidden = ("403" in msg or "скрыт" in msg) and "429" not in msg
                    if hidden:
                        self._upd(acc, inv_state="скрыт в Steam" + (" и LZT" if "LZT" in msg else ""), inv_src="")
                        return
                    if attempt < 2:
                        self._upd(acc, inv_state="Steam просит подождать — повторю" if "429" in msg else "повторяю…")
                        time.sleep(25 + attempt * 35)
                    else:
                        self._upd(acc, inv_state="не загрузилось (" + ("лимит Steam" if "429" in msg else "сеть") + ")")

        def hours():
            for p in players:
                if not alive():
                    return
                if not p.get("s64"):
                    continue
                try:
                    h = self.svc.hours(p["s64"])
                    if h.get("hidden"):
                        self._upd(p["account_id"], hrs_state="скрыто")
                    else:
                        self._upd(p["account_id"], h2w=h["h2w"], dota2w=h["dota2w"], dota_all=h.get("dota_all"),
                                  top_game=h.get("top", ""), hrs_state="")
                except Exception as e:
                    log("hours", p["s64"], e)
                    self._upd(p["account_id"], hrs_state="нет данных")

        t1 = threading.Thread(target=stats, daemon=True)
        t1.start()
        t2 = threading.Thread(target=hours, daemon=True)
        t2.start()
        with ThreadPoolExecutor(max_workers=3) as ex:
            list(ex.map(one_inv, accs))
        t1.join()
        t2.join()
        self.set_status("Лобби загружено")

    # ---------- инвентарь
    def _profile(self, s64):
        try:
            return self.svc.summaries([s64]).get(s64, {})
        except Exception:
            return {}

    def api_job(self, job):
        return self.jobs.get(str(job), "")

    def api_inventory(self, link, app="Dota 2", fresh=False, job=""):
        raw = str(link).strip()
        if not raw:
            raise RuntimeError("вставь ссылку или SteamID")
        if raw.isdigit():
            raw = str(acc_to_64(to_acc(raw)))
        job = str(job or "")
        say = (lambda t: self.jobs.__setitem__(job, t)) if job else None
        have_key = bool(self.cfg.get("steam_api_key"))
        m = re.search(r"\d{17}", raw)
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            fut = pool.submit(self._profile, m.group(0)) if (m and have_key) else None   # аватар грузим параллельно
            box = {}

            def work():
                try:
                    box["r"] = self.svc.inventory(raw, LZT_APPS.get(app, 570), "usd", ignore_cache=bool(fresh), say=say)
                except Exception as e:
                    box["e"] = e
            th = threading.Thread(target=work, daemon=True)
            th.start()
            th.join(120)   # что бы ни случилось с сетью — дольше двух минут не крутим загрузку
            if th.is_alive():
                raise RuntimeError("Steam не отвечает: похоже, у тебя закрыт доступ к Steam (провайдер или сеть). Включи VPN или попробуй позже")
            if "e" in box:
                raise box["e"]
            inv = box["r"]
            for it in inv.get("items") or []:
                it["icon"] = item_icon(it.get("icon"))
                if not it.get("color"):
                    it["color"] = rarity_color(it.get("type"))
            prof = fut.result(timeout=20) if fut else (self._profile(inv["steam64"]) if (have_key and inv.get("steam64")) else {})
        finally:
            pool.shutdown(wait=False)
            if job:
                self.jobs.pop(job, None)
        inv = dict(inv)
        inv["profile"] = prof
        inv["source"] = "lzt.market" if (self.cfg.get("lzt_token") or shared_lzt()) else "Steam Market"
        try:
            rf = float(self.cfg.get("real_factor", 0.70))
        except Exception:
            rf = 0.70
        rf = min(max(rf, 0.1), 1.0)
        inv["real_factor"] = rf
        inv["real"] = round(float(inv.get("total", 0)) * rf, 2)
        return inv

    # ---------- переводчик (ручной)
    def _smart_tr(self, text, lang, tone=None):
        """Сначала нейросеть (если настроена), при сбое — обычный быстрый переводчик."""
        # переводчик работает только по твоему промпту — без нейросети и без запасного Google
        if (self.cfg.get("ai") or {}).get("provider", "off") == "off":
            raise RuntimeError("Переводчик работает по твоим правилам через нейросеть — подключи её: Настройки → Нейросеть")
        a = self.cfg.get("ai") or {}
        ck = "tr2|" + hashlib.md5(f"{a.get('provider')}|{a.get('model')}|{lang}|{tone or ''}|{text.strip().lower()}|{len(ai_prompt())}".encode("utf-8")).hexdigest()
        hit = self.svc._cache_get(ck, 30 * 86400)
        if hit:                                     # ту же фразу уже переводили — ответ мгновенно, без нейросети
            return dict(hit, cached=True)
        try:
            r = ai_translate(self.cfg, text, lang, tone if tone in TR_TONES else None)
        except Exception as e:
            log("ai", str(e)[:160])
            raise RuntimeError(str(e)[:200])
        src = "zh-CN" if re.search(r"[\u4e00-\u9fff]", text) else ("ru" if re.search(r"[а-яё]", text, re.I) else "?")
        res = {"tr": r["copy"], "main": r["main"], "mean": r["mean"], "variants": r["variants"], "src": src,
               "ai": {"model": r["model"], "provider": r["provider"], "ms": r["ms"]}}
        if res["tr"]:
            self.svc._cache_put(ck, res)
        return res

    def api_pb(self, add=None, remove=None, move=None, items=None, save=None, use=None, pin=None, tone=None):
        """Разговорник: свои фразы по-русски → китайский перевод, хранится всегда (config.json)."""
        pb = [x for x in (self.cfg.get("phrasebook") or []) if isinstance(x, dict) and x.get("zh")]
        if add:
            ru = re.sub(r"\s+", " ", str(add)).strip()[:300]
            if not ru:
                raise RuntimeError("пустая фраза")
            r = self._smart_tr(ru, "zh-CN", tone)
            zh = (r.get("tr") or r.get("main") or "").strip()
            if not zh:
                raise RuntimeError("нейросеть не вернула перевод")
            pb = [x for x in pb if x.get("ru", "").lower() != ru.lower()]
            pb.insert(0, {"ru": ru, "zh": zh, "mean": (r.get("mean") or "").strip()[:300], "t": int(time.time())})
        if isinstance(save, dict) and str(save.get("zh") or "").strip():          # готовая пара из чата — без повторного перевода
            ru = re.sub(r"\s+", " ", str(save.get("ru") or "")).strip()[:300]
            zh = str(save["zh"]).strip()[:300]
            pb = [x for x in pb if x.get("zh") != zh]
            pb.insert(0, {"ru": ru, "zh": zh, "mean": str(save.get("mean") or "")[:300], "t": int(time.time())})
        if use is not None and 0 <= int(use) < len(pb):
            pb[int(use)]["n"] = int(pb[int(use)].get("n") or 0) + 1
        if pin is not None and 0 <= int(pin) < len(pb):
            pb[int(pin)]["pin"] = not pb[int(pin)].get("pin")
        if remove is not None:
            pb = [x for i, x in enumerate(pb) if i != int(remove)]
        if isinstance(items, list):
            pb = [x for x in items if isinstance(x, dict) and x.get("zh")][:300]
        if add or remove is not None or isinstance(items, list) or isinstance(save, dict) or use is not None or pin is not None:
            self.cfg["phrasebook"] = pb[:300]
            self._ovl_save()
        return {"items": pb}

    def api_translate(self, text, lang="en", tone=None):
        text = str(text).strip()[:1000]
        if not text:
            raise RuntimeError("пустой текст")
        return self._smart_tr(text, lang or "en", tone)

    # ---------- погода (Open-Meteo, без ключей). Своё место — в weather_place.txt рядом с программой (широта, долгота),
    # в интерфейсе нигде не показывается. Иначе — город, который ввёл сам.
    WX_CODES = {0: ("Ясно", "sun"), 1: ("Почти ясно", "sun"), 2: ("Облачно", "cloud-sun"), 3: ("Пасмурно", "cloud"), 45: ("Туман", "fog"), 48: ("Туман", "fog"),
                51: ("Морось", "drizzle"), 53: ("Морось", "drizzle"), 55: ("Морось", "drizzle"), 56: ("Ледяная морось", "drizzle"), 57: ("Ледяная морось", "drizzle"),
                61: ("Дождь", "rain"), 63: ("Дождь", "rain"), 65: ("Ливень", "rain"), 66: ("Ледяной дождь", "rain"), 67: ("Ледяной дождь", "rain"),
                71: ("Снег", "snow"), 73: ("Снег", "snow"), 75: ("Сильный снег", "snow"), 77: ("Снежная крупа", "snow"),
                80: ("Ливень", "rain"), 81: ("Ливень", "rain"), 82: ("Ливень", "rain"), 85: ("Снегопад", "snow"), 86: ("Снегопад", "snow"),
                95: ("Гроза", "storm"), 96: ("Гроза", "storm"), 99: ("Гроза", "storm")}

    def _wx_place(self):
        w = self.cfg.get("weather") or {}
        if w.get("lat") is not None and w.get("lon") is not None:
            return float(w["lat"]), float(w["lon"])
        f = os.path.join(HERE, "weather_place.txt")
        if os.path.exists(f):
            try:
                nums = re.findall(r"-?\d+(?:\.\d+)?", open(f, encoding="utf-8").read())
                return float(nums[0]), float(nums[1])
            except Exception as e:
                log("weather place", e)
        return None

    def api_weather(self, refresh=False):
        pl = self._wx_place()
        if not pl:
            return {"need_city": True}
        key = "wx|%.3f|%.3f" % pl
        if not refresh:
            hit = self.svc._cache_get(key, 600)
            if hit:
                return hit
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&current=temperature_2m,apparent_temperature,weather_code,"
               "wind_speed_10m,is_day,relative_humidity_2m&wind_speed_unit=ms&timezone=auto" % pl)
        try:
            d = http_json(url, timeout=10, retries=1).get("current") or {}
        except Exception as e:
            old = self.svc._cache_get(key, 6 * 3600)
            if old:
                return dict(old, stale=True)
            raise RuntimeError("погода недоступна: %s" % e)
        code = int(d.get("weather_code") or 0)
        name, icon = self.WX_CODES.get(code, ("—", "cloud"))
        if icon == "sun" and not d.get("is_day", 1):
            icon = "moon"
        r = {"t": round(float(d.get("temperature_2m") or 0)), "feels": round(float(d.get("apparent_temperature") or 0)),
             "wind": round(float(d.get("wind_speed_10m") or 0)), "hum": d.get("relative_humidity_2m"), "text": name, "icon": icon, "at": int(time.time())}
        self.svc._cache_put(key, r)
        return r

    def api_weather_city(self, city=""):
        """Город для погоды (для тех, у кого нет weather_place.txt). Пусто — вернуть своё место."""
        city = str(city or "").strip()[:80]
        if not city:
            self.cfg.pop("weather", None)
            self._ovl_save()
            return {"ok": True, "city": ""}
        d = http_json("https://geocoding-api.open-meteo.com/v1/search?count=1&language=ru&name=" + urllib.parse.quote(city), timeout=10, retries=1)
        res = (d or {}).get("results") or []
        if not res:
            raise RuntimeError("не нашёл такой город")
        g = res[0]
        self.cfg["weather"] = {"lat": g["latitude"], "lon": g["longitude"], "city": g.get("name", city)}
        self._ovl_save()
        return {"ok": True, "city": g.get("name", city)}

    def api_weather_info(self):
        w = self.cfg.get("weather") or {}
        return {"city": w.get("city", ""), "has_place": bool(self._wx_place())}

    # ---------- голосовой ввод: системная диктовка Windows (Win+H) в поле, где стоит курсор
    def api_dictate(self):
        if sys.platform != "win32":
            raise RuntimeError("диктовка есть только в Windows")
        import ctypes
        u = ctypes.windll.user32
        u.keybd_event(0x5B, 0, 0, 0)
        u.keybd_event(0x48, 0, 0, 0)
        u.keybd_event(0x48, 0, 2, 0)
        u.keybd_event(0x5B, 0, 2, 0)
        return {"ok": True}

    # ---------- помощник: чат с нейросетью, которая знает программу и может её настраивать
    def api_assist(self, messages=None):
        a = dict(self.cfg.get("ai") or {})
        prov = a.get("provider") or "off"
        if prov == "off":
            raise RuntimeError("подключи нейросеть: Настройки → Нейросеть")
        p = AI_PRESETS.get(prov, AI_PRESETS["custom"])
        if p["key"] and not a.get("key"):
            raise RuntimeError("нет ключа для " + p["name"])
        model = a.get("model") or ai_pick(ai_models(a), prov)
        msgs = []
        for m in (messages or [])[-14:]:
            if isinstance(m, dict) and m.get("role") in ("user", "assistant") and str(m.get("content") or "").strip():
                msgs.append({"role": m["role"], "content": str(m["content"])[:2000]})
        if not msgs or msgs[-1]["role"] != "user":
            raise RuntimeError("пустое сообщение")
        body = {"model": model, "temperature": 0.3, "max_tokens": 900,
                "messages": [{"role": "system", "content": assist_prompt(self)}] + msgs}
        t0 = time.time()
        out = ai_chat(a.get("base") or p["base"], a.get("key"), body, timeout=60 if prov == "lmstudio" else 40)
        acts = []
        mm = re.search(r"```actions?\s*(\[.*?\])\s*```", out, re.S)
        if mm:
            try:
                acts = [x for x in json.loads(mm.group(1)) if isinstance(x, dict) and x.get("do") in ASSIST_ACTIONS][:8]
            except Exception:
                acts = []
            out = (out[:mm.start()] + out[mm.end():]).strip()
        return {"text": out, "actions": acts, "model": model, "ms": int((time.time() - t0) * 1000)}

    # ---------- нейросеть: настройки
    def api_ai_state(self):
        a = dict(DEFAULT_CONFIG["ai"], **(self.cfg.get("ai") or {}))
        prompt = ai_prompt()
        return {"provider": a["provider"], "base": a.get("base", ""), "model": a.get("model", ""), "has_key": bool(a.get("key")), "vmodel": a.get("vmodel", ""),
                "presets": {k: {kk: v[kk] for kk in ("name", "base", "key", "hint") if kk in v} | {"url": v.get("url", "")} for k, v in AI_PRESETS.items()},
                "prompt": prompt, "prompt_custom": os.path.exists(PROMPT_PATH)}

    def api_ai_save(self, provider=None, key=None, model=None, base=None, vmodel=None):
        a = dict(DEFAULT_CONFIG["ai"], **(self.cfg.get("ai") or {}))
        if provider is not None:
            if provider not in AI_PRESETS and provider != "off":
                raise RuntimeError("неизвестный провайдер")
            if provider != a["provider"]:
                a.update(provider=provider, model="", key="" if provider in ("off", "lmstudio") else a.get("key", ""), base="")
        if key is not None:
            k = str(key).strip()
            a["key"] = "" if k == "-" else (k or a.get("key", ""))
        if model is not None:
            a["model"] = str(model).strip()
        if vmodel is not None:
            a["vmodel"] = str(vmodel).strip()
        _VCACHE.clear()
        if base is not None:
            a["base"] = str(base).strip()
        self.cfg["ai"] = a
        save_json(CONFIG_PATH, self.cfg)
        return self.api_ai_state()

    def api_ai_models(self):
        a = dict(DEFAULT_CONFIG["ai"], **(self.cfg.get("ai") or {}))
        if a["provider"] == "off":
            return {"models": [], "pick": ""}
        ids = ai_models(a)
        vp = ""
        try:
            vp = ai_vision_pick(dict(a, vmodel=""))
        except Exception:
            pass
        return {"models": ids[:1000], "pick": ai_pick(ids, a["provider"]), "vpick": vp}

    def api_tr_image(self, image):
        img = str(image or "")
        if not img.startswith("data:image/"):
            raise RuntimeError("это не картинка")
        if len(img) > 8_000_000:
            raise RuntimeError("картинка слишком большая")
        try:
            return ai_translate_image(self.cfg, img)
        except RuntimeError as e:
            msg = str(e)
            if "HTTP 4" in msg and ("image" in msg.lower() or "vision" in msg.lower() or "modal" in msg.lower()):
                msg = "эта модель не видит картинки — в Настройки → Нейросеть укажи модель для картинок"
            raise RuntimeError(msg)

    def api_ai_test(self, text="Го мид, я задоначу"):
        r = ai_translate(self.cfg, text, "zh-CN")
        return r

    def api_ai_prompt(self, text=None, reset=False):
        if reset:
            try:
                os.remove(PROMPT_PATH)
            except OSError:
                pass
        elif text is not None:
            with open(PROMPT_PATH, "w", encoding="utf-8") as f:
                f.write(str(text).strip() + "\n")
        return self.api_ai_state()

    # ---------- саундпад
    def _sdir(self):
        d = self.cfg.get("sounds_dir") or SOUNDS_DIR
        os.makedirs(d, exist_ok=True)
        return d

    def api_sounds(self):
        files = sorted(f for f in os.listdir(self._sdir()) if f.lower().endswith(SND_EXT))
        mic, mon, outs = self._targets()
        return {"ok": self.sound.ok, "err": self.sound.err, "devices": outs, "mic": mic, "monitor": mon,
                "inputs": self.sound.inputs() if self.sound.ok else [], "voice_input": self.cfg.get("voice_input", ""),
                "voice_on": bool(self.cfg.get("voice_passthrough")), "voice_state": self.voice_state,
                "voice_vol": self.cfg.get("voice_volume", 1.0), "has_cable": any("CABLE Input" in o for o in outs),
                "vol": self.cfg["sound_volume"], "mvol": self.cfg["monitor_volume"],
                "stop_key": self.cfg["stop_hotkey"], "dir": self._sdir(),
                "files": [{"name": f, "key": self.cfg["sound_hotkeys"].get(f, "")} for f in files]}

    def api_sound_play(self, name):
        name = os.path.basename(str(name))
        mic, mon, _ = self._targets()
        dur = self.sound.play(os.path.join(self._sdir(), name), mic, mon, float(self.cfg["sound_volume"]), float(self.cfg["monitor_volume"]))
        with self.lock:
            self.now = {"name": name, "until": time.time() + dur}
            self.status = f"♪ {name}"
        return {"dur": round(dur, 2)}

    # ---------- оверлей саундпада (окно поверх Dota)
    OVL_W, OVL_H, OVL_HC = 380, 600, 84

    def _ovl_files(self):
        try:
            return sorted(f for f in os.listdir(self._sdir()) if f.lower().endswith(SND_EXT))
        except OSError:
            return []

    def _ovl_action(self, act):
        files = self._ovl_files()
        if act == "toggle":
            self.api_overlay_toggle()
        elif act in ("prev", "next") and files:
            cur = self.cfg.get("ovl_sel")
            i = files.index(cur) if cur in files else (-1 if act == "next" else 0)
            i = (i + (1 if act == "next" else -1)) % len(files)
            self.cfg["ovl_sel"] = files[i]
            self._ovl_save()
            if not self._ovl_visible:
                self.api_overlay_toggle()         # листаешь — оверлей сам появляется
        elif act == "play":
            self.api_overlay_play()

    def _ovl_save(self):
        try:
            save_json(CONFIG_PATH, self.cfg)
        except Exception as e:
            log("ovl save", e)

    def api_overlay_state(self):
        files = self._ovl_files()
        sel = self.cfg.get("ovl_sel") or ""
        if sel and sel not in files:
            sel = ""
            self.cfg["ovl_sel"] = sel
        n = self.now if self.now and self.now.get("until", 0) > time.time() else None
        return {"files": [{"name": f, "key": self.cfg["sound_hotkeys"].get(f, "")} for f in files], "sel": sel,
                "playing": (n or {}).get("name", ""), "keys": self.cfg.get("ovl_keys") or {}, "stop_key": self.cfg.get("stop_hotkey", ""),
                "collapsed": bool(self.cfg.get("ovl_collapsed")), "sound_ok": self.sound.ok, "visible": self._ovl_visible,
                "theme": self.cfg.get("ui_theme"), "bg": self.cfg.get("ui_bg"), "lux": self.cfg.get("ui_lux", 0), "custom": skin_clean(self.cfg.get("ui_custom")), "paused": self.binds_paused, "chat_open": self.chat_open,
                "oneshot": bool(self.cfg.get("ovl_oneshot")), "pause_key": self.cfg.get("pause_key", ""),
                "can_overlay": self.ovl_factory is not None, "alpha": self._ovl_alpha()}

    def api_overlay_select(self, name=""):
        name = os.path.basename(str(name or ""))
        if not name or name in self._ovl_files():
            self.cfg["ovl_sel"] = name            # пустое имя — снять выбор: «Сказать» молчит
            self._ovl_save()
        return self.api_overlay_state()

    def api_overlay_play(self, name=None):
        nm = os.path.basename(str(name)) if name else self.cfg.get("ovl_sel")
        if not nm:
            if name is None:
                return {"skipped": True}          # ничего не выбрано — клавиша «Сказать» просто молчит
            raise RuntimeError("выбери фразу")
        if not self.sound.ok:
            raise RuntimeError("саундпад выключен: " + (self.sound.err or "нет звуковых библиотек"))
        r = self.api_sound_play(nm)
        if self.cfg.get("ovl_oneshot") and not name:
            self.cfg["ovl_sel"] = ""
            self._ovl_save()
        return r

    def api_overlay_keys(self, toggle=None, play=None, prev=None, next=None):
        keys = dict(self.cfg.get("ovl_keys") or {})
        for act, k in (("toggle", toggle), ("play", play), ("prev", prev), ("next", next)):
            if k is None:
                continue
            k = str(k).strip()
            if k and not parse_hotkey(k):
                raise RuntimeError(f"не понял клавишу «{k}»")
            busy = {v for a, v in keys.items() if a != act} | set(self.cfg["sound_hotkeys"].values()) | {self.cfg.get("stop_hotkey"), self.cfg.get("lob_key"), self.cfg.get("qt_key"), self.cfg.get("tr_key"), self.cfg.get("pause_key")}
            if k and k in busy:
                raise RuntimeError(f"«{k}» уже занята другой командой")
            keys[act] = k
        self.cfg["ovl_keys"] = keys
        self._ovl_save()
        self._apply_hotkeys()
        return self.api_overlay_state()

    def api_overlay_collapse(self, on=None):
        on = (not self.cfg.get("ovl_collapsed")) if on is None else bool(on)
        self.cfg["ovl_collapsed"] = on
        self._ovl_save()
        w = self.ovl_win
        if w:
            try:
                w.resize(self.OVL_W, self.OVL_HC if on else self.OVL_H)
            except Exception as e:
                log("ovl resize", e)
            threading.Thread(target=lambda: self._ovl_safe_alpha((0.1, 0.5)), daemon=True).start()
        return self.api_overlay_state()

    def _ovl_moved(self, x, y):
        self.cfg["ovl_xy"] = [int(x), int(y)]
        self._ovl_t = time.time()

        def later(t=self._ovl_t):
            time.sleep(1.0)
            if t == self._ovl_t:
                self._ovl_save()
        threading.Thread(target=later, daemon=True).start()

    OVL_TITLE = "Dota Checker — саундпад"

    def _ovl_alpha(self):
        try:
            return max(0.35, min(1.0, float(self.cfg.get("ovl_alpha", 0.88))))
        except (TypeError, ValueError):
            return 0.88

    def _ovl_apply_alpha(self, retries=(0,)):
        return self._win_alpha(self.OVL_TITLE, self._ovl_alpha(), retries)

    def _win_alpha(self, title, alpha, retries=(0,)):
        """Прозрачность всего окна: Win32 layered window (WS_EX_LAYERED + LWA_ALPHA)."""
        if sys.platform != "win32":
            return False
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.GetWindowLongW.restype = ctypes.c_long
        a = int(round(alpha * 255))
        rnd = skin_clean(self.cfg.get("ui_custom")).get("round", False)
        rad = 8 if rnd else 0
        for d in retries:
            if d:
                time.sleep(d)
            h = u.FindWindowW(None, title)
            if not h:
                continue
            h = ctypes.c_void_p(h)
            ex = u.GetWindowLongW(h, -20)
            if rnd or getattr(self, "_rounded", {}).get(title):
                self._safe(win_round, h, rad)
                self.__dict__.setdefault("_rounded", {})[title] = bool(rnd)
            if a >= 254:                          # 100% — обычное сплошное окно, без layered
                if ex & 0x80000:
                    u.SetWindowLongW(h, -20, ex & ~0x80000)
                return True
            if not ex & 0x80000:
                u.SetWindowLongW(h, -20, ex | 0x80000)
            if u.SetLayeredWindowAttributes(h, 0, a, 2):
                return True
        return False

    def api_overlay_alpha(self, value):
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise RuntimeError("нужна цифра")
        self.cfg["ovl_alpha"] = round(max(0.35, min(1.0, v)), 2)
        self._ovl_save()
        try:
            self._ovl_apply_alpha()
        except Exception:
            log("overlay", traceback.format_exc())
        return {"alpha": self._ovl_alpha()}

    def api_overlay_toggle(self, show=None):
        """Показать/скрыть оверлей. Не забирает фокус у Dota: после показа возвращаем фокус игре."""
        with self._ovl_lock:
            want = (not self._ovl_visible) if show is None else bool(show)
            if self.ovl_factory is None:
                raise RuntimeError("оверлей работает только в окне программы (pywebview)")
            fg = 0
            if sys.platform == "win32":
                import ctypes
                fg = ctypes.windll.user32.GetForegroundWindow()
            try:
                if want:
                    if self.ovl_win is None:
                        self.ovl_win = self.ovl_factory()
                    else:
                        self.ovl_win.show()
                    self._ovl_visible = True
                    threading.Thread(target=lambda: self._ovl_safe_alpha((0.15, 0.4, 0.8, 1.5, 3)), daemon=True).start()
                    if fg and sys.platform == "win32":     # вернуть фокус туда, где он был (Dota)
                        import ctypes

                        def back(h=fg):
                            time.sleep(0.25)
                            try:
                                ctypes.windll.user32.SetForegroundWindow(h)
                            except Exception:
                                pass
                        threading.Thread(target=back, daemon=True).start()
                elif self.ovl_win is not None:
                    self.ovl_win.hide()
                    self._ovl_visible = False
            except Exception as e:
                log("overlay", traceback.format_exc())
                raise RuntimeError(f"оверлей: {e}")
        return {"visible": self._ovl_visible}

    def _ovl_safe_alpha(self, retries):
        try:
            self._ovl_apply_alpha(retries)
        except Exception:
            log("overlay", traceback.format_exc())

    # ---------- оверлей лобби
    LOB_TITLE = "Dota Checker — лобби"
    TR_TITLE = "Dota Checker — перевод"
    LOB_W, LOB_H, LOB_HC = 560, 720, 60

    def _lob_alpha(self):
        try:
            return max(0.35, min(1.0, float(self.cfg.get("lob_alpha", 0.9))))
        except (TypeError, ValueError):
            return 0.9

    def api_lobovl_state(self):
        with self.lock:
            lob = json.loads(json.dumps(self.lobby))
        return {"lobby": lob, "key": self.cfg.get("lob_key", ""), "alpha": self._lob_alpha(),
                "theme": self.cfg.get("ui_theme"), "bg": self.cfg.get("ui_bg"), "lux": self.cfg.get("ui_lux", 0), "custom": skin_clean(self.cfg.get("ui_custom")), "paused": self.binds_paused, "chat_open": self.chat_open,
                "rosh_t": 0, "now": time.time(), "rosh_key": "", "nick_tiers": self._tiers(),
                "clock_adj": self.clock_adj, "coach_on": bool(self.cfg.get("coach_on", True)),
                "coach": dict(DEFAULT_CONFIG["coach"], **(self.cfg.get("coach") or {})), "busy_keys": list(self.hotkeys.failed),
                "collapsed": bool(self.cfg.get("lob_collapsed")), "visible": self._lob_visible,
                "auto": bool(self.cfg.get("lob_auto")), "can_overlay": self.lob_factory is not None}

    def api_lobovl_toggle(self, show=None):
        with self._ovl_lock:
            want = (not self._lob_visible) if show is None else bool(show)
            if self.lob_factory is None:
                raise RuntimeError("оверлей работает только в окне программы (pywebview)")
            fg = 0
            if sys.platform == "win32":
                import ctypes
                fg = ctypes.windll.user32.GetForegroundWindow()
            try:
                if want:
                    if self.lob_win is None:
                        self.lob_win = self.lob_factory()
                    else:
                        self.lob_win.show()
                    self._lob_visible = True
                    threading.Thread(target=lambda: self._safe(self._win_alpha, self.LOB_TITLE, self._lob_alpha(), (0.15, 0.4, 0.8, 1.5, 3)),
                                     daemon=True).start()
                    if fg and sys.platform == "win32":
                        import ctypes

                        def back(h=fg):
                            time.sleep(0.25)
                            try:
                                ctypes.windll.user32.SetForegroundWindow(h)
                            except Exception:
                                pass
                        threading.Thread(target=back, daemon=True).start()
                elif self.lob_win is not None:
                    self.lob_win.hide()
                    self._lob_visible = False
            except Exception as e:
                log("lobovl", traceback.format_exc())
                raise RuntimeError(f"оверлей лобби: {e}")
        return {"visible": self._lob_visible}

    def api_win_drag(self, w="lob"):
        """Перетаскивание окна-оверлея родным способом Windows — как за заголовок обычного окна.
        Работает и при прозрачности, и когда курсор быстро уходит за край окна."""
        title = {"lob": self.LOB_TITLE, "ovl": self.OVL_TITLE, "tr": self.TR_TITLE, "qt": self.QT_TITLE}.get(str(w))
        if not title or sys.platform != "win32":
            return {"native": False}
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.GetForegroundWindow.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        h = u.FindWindowW(None, title)
        vk = 0x02 if u.GetSystemMetrics(23) else 0x01      # SM_SWAPBUTTON: у левшей основная кнопка — правая
        if not h or not (u.GetAsyncKeyState(vk) & 0x8000) or not self._drag_lock.acquire(blocking=False):
            return {"native": False}                        # кнопку уже отпустили (или уже тащим) — ничего не делаем
        try:
            fg = u.GetForegroundWindow()
            u.ReleaseCapture()
            u.SendMessageW(ctypes.c_void_p(h), 0x0112, ctypes.c_void_p(0xF012), None)   # WM_SYSCOMMAND, SC_MOVE|HTCAPTION
            if fg and fg != h and u.GetForegroundWindow() != fg:   # Dota не должна терять фокус из-за перетаскивания
                u.SetForegroundWindow(ctypes.c_void_p(fg))
        finally:
            self._drag_lock.release()
        alpha = {"lob": self._lob_alpha, "ovl": self._ovl_alpha}.get(str(w))
        if alpha:                                           # после перемещения ещё раз ставим прозрачность — бывает, слетает
            self._safe(self._win_alpha, title, alpha())
        return {"native": True}

    def api_lobovl_hide(self):
        return self.api_lobovl_toggle(False)

    def api_lobovl_alpha(self, value):
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise RuntimeError("нужна цифра")
        self.cfg["lob_alpha"] = round(max(0.35, min(1.0, v)), 2)
        self._ovl_save()
        self._safe(self._win_alpha, self.LOB_TITLE, self._lob_alpha())
        return {"alpha": self._lob_alpha()}

    def api_lobovl_collapse(self, on=None):
        on = (not self.cfg.get("lob_collapsed")) if on is None else bool(on)
        self.cfg["lob_collapsed"] = on
        self._ovl_save()
        if self.lob_win:
            try:
                self.lob_win.resize(self.LOB_W, self.LOB_HC if on else self.LOB_H)
            except Exception as e:
                log("lob resize", e)
            threading.Thread(target=lambda: self._safe(self._win_alpha, self.LOB_TITLE, self._lob_alpha(), (0.1, 0.5)), daemon=True).start()
        return self.api_lobovl_state()

    def api_lobovl_auto(self, on):
        self.cfg["lob_auto"] = bool(on)
        self._ovl_save()
        return self.api_lobovl_state()

    def api_lobovl_key(self, key=""):
        k = str(key or "").strip()
        if k and not parse_hotkey(k):
            raise RuntimeError(f"не понял клавишу «{k}»")
        busy = set((self.cfg.get("ovl_keys") or {}).values()) | set(self.cfg["sound_hotkeys"].values()) | {
            self.cfg.get("stop_hotkey"), self.cfg.get("qt_key"), self.cfg.get("tr_key"), self.cfg.get("pause_key")}
        if k and k in busy:
            raise RuntimeError(f"«{k}» уже занята другой командой")
        self.cfg["lob_key"] = k
        self._ovl_save()
        self._apply_hotkeys()
        return self.api_lobovl_state()

    def _lob_moved(self, x, y):
        self.cfg["lob_xy"] = [int(x), int(y)]
        self._lob_t = time.time()

        def later(t=self._lob_t):
            time.sleep(1.0)
            if t == self._lob_t:
                self._ovl_save()
        threading.Thread(target=later, daemon=True).start()

    def api_overlay_hide(self):
        return self.api_overlay_toggle(False)

    def api_sound_stop(self):
        self.sound.stop()
        with self.lock:
            self.now = None
        return True

    def api_sound_save(self, mic=None, monitor=None, vol=None, mvol=None, stop_key=None,
                       voice_on=None, voice_input=None, voice_vol=None):
        if voice_on is not None:
            self.cfg["voice_passthrough"] = bool(voice_on)
        if voice_input is not None:
            self.cfg["voice_input"] = voice_input
        if voice_vol is not None:
            self.cfg["voice_volume"] = round(float(voice_vol), 2)
        if mic is not None:
            self.cfg["sound_device"] = mic
        if monitor is not None:
            self.cfg["monitor_device"] = monitor
        if vol is not None:
            self.cfg["sound_volume"] = round(float(vol), 2)
        if mvol is not None:
            self.cfg["monitor_volume"] = round(float(mvol), 2)
        if stop_key is not None:
            if stop_key and not parse_hotkey(stop_key):
                raise RuntimeError("не понял клавишу стопа")
            self.cfg["stop_hotkey"] = stop_key
        save_json(CONFIG_PATH, self.cfg)
        self._apply_hotkeys()
        self._voice_apply()
        return True

    def api_sound_assign(self, name, key):
        key = str(key or "").strip()
        if key and not parse_hotkey(key):
            raise RuntimeError("не понял клавишу. Примеры: F7, Ctrl+Num1, Alt+3")
        if key:
            self.cfg["sound_hotkeys"][name] = key
        else:
            self.cfg["sound_hotkeys"].pop(name, None)
        save_json(CONFIG_PATH, self.cfg)
        self._apply_hotkeys()
        return True

    def api_open_sounds(self):
        if sys.platform == "win32":
            os.startfile(self._sdir())
        return True

    def api_sound_dir(self, path):
        path = os.path.expandvars(os.path.expanduser(str(path).strip().strip('"')))
        if not os.path.isdir(path):
            raise RuntimeError("такой папки нет")
        self.cfg["sounds_dir"] = path
        save_json(CONFIG_PATH, self.cfg)
        return True

    def _all_keys(self):
        m = {k: ("snd", fn) for fn, k in self.cfg["sound_hotkeys"].items() if k}
        if self.cfg.get("stop_hotkey"):
            m[self.cfg["stop_hotkey"]] = ("stop", None)
        for act, k in (self.cfg.get("ovl_keys") or {}).items():
            if k and k not in m:
                m[k] = ("ovl", act)
        for kk, cid in (("lob_key", ("lob", "toggle")), ("qt_key", ("qt", "go")), ("tr_key", ("tr", "toggle"))):
            k = self.cfg.get(kk)
            if k and k not in m:
                m[k] = cid
        return m

    def _apply_hotkeys(self):
        m = self._all_keys()
        if self.binds_paused:                  # пауза: работают только окна (оверлеи, переводчик), звуки молчат
            m = {k: v for k, v in m.items() if v[0] in ("lob", "tr") or (v[0] == "ovl" and v[1] == "toggle")}
        elif self.chat_open:                   # пишешь в чат — клавиши-буквы отдаём обратно игре
            m = {k: v for k, v in m.items() if not is_typing_key(k)}
        pk = self.cfg.get("pause_key")
        if pk:
            m[pk] = ("pause", None)
        self.hotkeys.set_keys(m)

    def _on_key(self, vk):
        """Enter/Esc в Dota: открыл чат — буквенные бинды отпускаем, закрыл — возвращаем."""
        if not self.cfg.get("chat_pause"):
            return
        now = time.time()
        if self.chat_open and now - self._chat_t > 120:
            self.chat_open = False             # страховка: чат «завис» открытым — сбрасываем
        if vk == 0x0D:
            if foreground_exe() != "dota2.exe" and not self.chat_open:
                return
            self.chat_open = not self.chat_open
        elif vk == 0x1B:
            if not self.chat_open:
                return
            self.chat_open = False
        self._chat_t = now
        if any(is_typing_key(k) for k in self._all_keys()):
            self._apply_hotkeys()

    def api_binds_pause(self, on=None):
        self.binds_paused = (not self.binds_paused) if on is None else bool(on)
        self._apply_hotkeys()
        return {"paused": self.binds_paused}

    def api_hotkey_set(self, name, key=""):
        """Клавиши из настроек: pause_key, qt_key, tr_key."""
        if name not in ("pause_key", "qt_key", "tr_key"):
            raise RuntimeError("неизвестная настройка")
        k = str(key or "").strip()
        if k and not parse_hotkey(k):
            raise RuntimeError(f"не понял клавишу «{k}»")
        if k and k in self._all_keys() and self.cfg.get(name) != k:
            raise RuntimeError(f"«{k}» уже занята другой командой")
        self.cfg[name] = k
        self._ovl_save()
        self._apply_hotkeys()
        return self.api_prefs()

    def _tiers(self):
        t = dict(DEFAULT_CONFIG["nick_tiers"], **(self.cfg.get("nick_tiers") or {}))
        return t

    def api_prefs(self, **kw):
        """Общие настройки окон: тема, фон, пауза в чате, одиночный выбор, язык ответа, помощник."""
        if isinstance(kw.get("nick_tiers"), dict):
            t = self._tiers()
            for k, v in kw["nick_tiers"].items():
                if k == "on":
                    t["on"] = bool(v)
                elif k in ("blue", "orange", "red", "gold"):
                    try:
                        t[k] = max(1, min(1_000_000, int(float(v))))
                    except (TypeError, ValueError):
                        raise RuntimeError("порог — число долларов, например 300")
            if not t["blue"] < t["orange"] < t["red"] < t["gold"]:
                raise RuntimeError("пороги должны расти: синий < оранжевый < красный < золотой")
            self.cfg["nick_tiers"] = t
        if isinstance(kw.get("ui_custom"), dict):
            self.cfg["ui_custom"] = skin_clean(dict(self.cfg.get("ui_custom") or {}, **kw["ui_custom"]))
            def reround():
                for t, al in ((self.LOB_TITLE, self._lob_alpha()), (self.OVL_TITLE, self._ovl_alpha()), (self.TR_TITLE, 1.0), (self.QT_TITLE, 1.0)):
                    self._safe(self._win_alpha, t, al)
            threading.Thread(target=reround, daemon=True).start()
        if kw.get("tr_style") in TR_STYLES:
            self.cfg["tr_style"] = kw["tr_style"]
        if kw.get("ui_lux") is not None:
            try:
                self.cfg["ui_lux"] = max(0, min(2, int(kw["ui_lux"])))
            except (TypeError, ValueError):
                pass
        for k, cast in (("ui_theme", str), ("ui_bg", str), ("chat_pause", bool), ("ovl_oneshot", bool), ("tr_lang", str), ("buddy", bool), ("coach_on", bool)):
            if k in kw and kw[k] is not None:
                self.cfg[k] = cast(kw[k])
        if isinstance(kw.get("coach"), dict):
            c = dict(DEFAULT_CONFIG["coach"], **(self.cfg.get("coach") or {}))
            c.update({k: bool(v) for k, v in kw["coach"].items() if k in DEFAULT_CONFIG["coach"]})
            self.cfg["coach"] = c
        if kw:
            self._ovl_save()
        return {"ui_custom": skin_clean(self.cfg.get("ui_custom"))} | {k: self.cfg.get(k) for k in ("ui_theme", "ui_bg", "ui_lux", "tr_style", "chat_pause", "ovl_oneshot", "tr_lang", "buddy", "pause_key", "qt_key", "tr_key", "coach_on")} | {
            "coach": dict(DEFAULT_CONFIG["coach"], **(self.cfg.get("coach") or {})), "busy_keys": list(self.hotkeys.failed), "nick_tiers": self._tiers(),
            "paused": self.binds_paused, "chat_open": self.chat_open, "typing_binds": sorted(k for k in self._all_keys() if is_typing_key(k))}

    def api_clock_adj(self, delta=0, reset=False):
        """Часы игры идут от горна по console.log; паузы в игре сдвигают их — подправляешь здесь."""
        self.clock_adj = 0 if reset else self.clock_adj + int(delta)
        return {"clock_adj": self.clock_adj}

    # ---------- Рошан
    def api_rosh(self, action="kill"):
        if action == "reset":
            self.rosh_t = 0.0
        else:
            self.rosh_t = time.time()
            if self.lob_factory is not None and not self._lob_visible:
                threading.Thread(target=lambda: self._safe(self.api_lobovl_toggle, True), daemon=True).start()
        return {"rosh_t": self.rosh_t, "now": time.time()}

    # ---------- история игроков
    def api_player_note(self, account_id, note=""):
        r = self.hist.set(int(account_id), note=note)
        if r is None:
            raise RuntimeError("этого игрока ещё нет в истории")
        with self.lock:
            for p in self.lobby.get("players") or []:
                if p["account_id"] == int(account_id) and p.get("seen") is not None:
                    p["seen"]["note"] = r["note"]
                elif p["account_id"] == int(account_id):
                    p["note_now"] = r["note"]
        return {"note": r["note"]}

    def api_history(self):
        st = self.hist.stats()
        st["exists"] = os.path.exists(HIST_PATH)
        return st

    def api_history_open(self):
        if not os.path.exists(HIST_PATH):
            self.hist.save()
        if sys.platform == "win32":
            os.startfile(HIST_PATH)
        return True

    # ---------- версии
    def api_versions(self):
        cur = current_sig()
        return {"current": APP_VERSION, "notes": APP_NOTES,
                "list": [dict(v, active=(v["files"] == cur)) for v in list_versions()]}

    def api_rollback(self, id):
        v = rollback_to(str(id))
        return {"label": v["label"], "restart": True}

    def api_restart(self):
        import subprocess

        def go():
            time.sleep(0.6)
            try:
                if getattr(sys, "frozen", False):
                    subprocess.Popen([sys.executable], cwd=HERE)
                else:
                    subprocess.Popen([sys.executable, os.path.abspath(__file__)], cwd=HERE)
            finally:
                os._exit(0)
        threading.Thread(target=go, daemon=True).start()
        return True

    # ---------- мини-переводчик
    def api_tr_toggle(self, show=None):
        with self._ovl_lock:
            want = (not self._tr_visible) if show is None else bool(show)
            if self.tr_factory is None:
                raise RuntimeError("переводчик поверх игры работает только в окне программы")
            if sys.platform == "win32" and want:
                import ctypes
                self._tr_prev = ctypes.windll.user32.GetForegroundWindow()
            if want:
                if self.tr_win is None:
                    self.tr_win = self.tr_factory()
                else:
                    self.tr_win.show()
                self._tr_visible = True
                threading.Thread(target=self._tr_focus, daemon=True).start()
            elif self.tr_win is not None:
                self.tr_win.hide()
                self._tr_visible = False
                self._tr_back()
        return {"visible": self._tr_visible}

    def _tr_focus(self):
        if sys.platform != "win32":
            return
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        for _ in range(20):
            time.sleep(0.08)
            h = u.FindWindowW(None, self.TR_TITLE)
            if h:
                u.keybd_event(0x12, 0, 0, 0)          # Alt-трюк: Windows разрешает забрать фокус у игры
                u.SetForegroundWindow(ctypes.c_void_p(h))
                u.keybd_event(0x12, 0, 2, 0)
                try:
                    self.tr_win.evaluate_js("window.focusIn&&focusIn()")
                except Exception:
                    pass
                return

    def _tr_back(self):
        if sys.platform == "win32" and self._tr_prev:
            import ctypes
            h = self._tr_prev

            def back():
                time.sleep(0.12)
                ctypes.windll.user32.SetForegroundWindow(h)
            threading.Thread(target=back, daemon=True).start()

    def api_tr(self, text, mode="in", tone=None):
        """mode=in — чужое сообщение на твой язык; out — твой ответ на язык собеседника (и в буфер обмена)."""
        text = str(text or "").strip()[:600]
        if not text:
            raise RuntimeError("пустой текст")
        if mode == "out":
            r = self._smart_tr(text, self.cfg.get("tr_lang") or "zh-CN", tone)
            clip_set(r["tr"])
        else:
            r = self._smart_tr(text, self.cfg.get("target_lang") or "ru")
        r["copied"] = mode == "out"
        return r

    def api_tr_state(self):
        return {"lang": self.cfg.get("tr_lang"), "key": self.cfg.get("tr_key", ""), "theme": self.cfg.get("ui_theme"), "bg": self.cfg.get("ui_bg"), "lux": self.cfg.get("ui_lux", 0), "custom": skin_clean(self.cfg.get("ui_custom")),
                "style": self.cfg.get("tr_style", "classic")}

    def api_clip(self, text):
        return {"ok": clip_set(text)}

    # ---------------- журнал матчей
    def _match_view(self, m, det, me, heroes, mmr):
        mid = str(m["match_id"])
        snap = self.mlog.data["snap"].get(mid) or {}
        players = []
        for x in (det or {}).get("players") or []:
            acc = x.get("account_id") or 0
            if acc == 4294967295:
                acc = 0
            h = heroes.get(str(x.get("hero_id"))) or ["", ""]
            sp = snap.get(str(acc)) or {}
            r = self.hist.get(acc) if acc and acc != me else None
            players.append({"account_id": acc, "name": x.get("personaname") or sp.get("name") or ("Аноним" if not acc else f"Игрок {acc}"),
                            "team": "Dire" if (x.get("player_slot") or 0) >= 128 else "Radiant", "me": acc == me,
                            "hero": h[0], "hero_img": HERO_IMG.format(h[1]) if h[1] else "",
                            "k": x.get("kills"), "d": x.get("deaths"), "a": x.get("assists"), "nw": x.get("net_worth"), "gpm": x.get("gold_per_min"),
                            "xpm": x.get("xp_per_min"), "lh": x.get("last_hits"), "dn": x.get("denies"), "dmg": x.get("hero_damage"), "lvl": x.get("level"),
                            "rank": rank_name(x.get("rank_tier")) if x.get("rank_tier") else (sp.get("rank") or ""),
                            "inv": sp.get("inv"), "inv_src": sp.get("inv_src") or "", "inv_state": ("" if sp.get("inv_state") == "…" and mid != str(self.lobby.get("match") or "") else sp.get("inv_state") or ""),
                            "seen": r["games"] if r else 0,
                            "note": (r or {}).get("note", ""), "panel": bool(sp.get("panel"))})
        h = heroes.get(str(m.get("hero_id"))) or ["", ""]
        team = "Dire" if (m.get("player_slot") or 0) >= 128 else "Radiant"
        mine = next((p for p in players if p["me"]), None)
        if mine:
            team = mine["team"]
        win = m.get("win")
        return {"match_id": mid, "start_time": m.get("start_time"), "duration": m.get("duration"), "team": team, "win": win,
                "hero": h[0], "hero_img": HERO_IMG.format(h[1]) if h[1] else "", "k": m.get("kills"), "d": m.get("deaths"), "a": m.get("assists"),
                "mode": GAME_MODES.get(m.get("game_mode"), "Матч"), "ranked": m.get("lobby_type") == 7, "party": m.get("party_size"),
                "score": [(det or {}).get("radiant_score"), (det or {}).get("dire_score")], "mmr": mmr.get(mid),
                "players": players, "loaded": bool(det), "pending": not det and now_ok(self._ml_fail.get(mid)), "noplayer": bool(m.get("_noplayer")),
                "inv": {t: round(sum(p["inv"] or 0 for p in players if p["team"] == t), 2) if any(p["inv"] is not None for p in players if p["team"] == t) else None
                        for t in ("Radiant", "Dire")}}

    def api_phrases(self, items=None, reset=False, add=None, remove=None):
        """Быстрые фразы переводчика — общие для вкладки «Переводчик» и мини-переводчика поверх игры."""
        cur = self.cfg.get("phrases")
        cur = clean_phrases(cur) if isinstance(cur, list) else list(DEFAULT_PHRASES)
        if reset:
            cur = list(DEFAULT_PHRASES)
        elif items is not None:
            if not isinstance(items, list):
                raise RuntimeError("нужен список фраз")
            cur = clean_phrases(items)
        if add:
            cur = clean_phrases([add] + cur)
        if remove:
            cur = [x for x in cur if x != str(remove)]
        if reset or items is not None or add or remove:
            self.cfg["phrases"] = cur
            self._ovl_save()
        return {"items": cur, "defaults": list(DEFAULT_PHRASES), "custom": isinstance(self.cfg.get("phrases"), list)}

    def api_meta(self, refresh=False):
        """Мета по позициям (D2PT; если сайт недоступен — OpenDota)."""
        return self.svc.meta_list(force=bool(refresh))

    def api_meta_build(self, hero_id, pos):
        """Билд героя на позицию: старт, предметы с минутой покупки, порядок прокачки."""
        return self.svc.meta_build(hero_id, pos)

    def api_matches(self, refresh=False):
        me = self.cfg.get("my_account_id")
        if not me:
            raise RuntimeError("Не знаю твой Steam ID — укажи его в Настройках")
        if refresh:
            self.svc._cache_put(f"rm|{me}", None)
            self.svc._cache_put(f"wl|{me}", None)
            if self.mlog.data.get("closed_seen"):
                threading.Thread(target=lambda: self._safe(self.svc.od_refresh, me), daemon=True).start()
        od_err = ""
        try:
            rec = list(self.svc.recent_matches(me, 15) or [])
        except Exception as e:
            rec, od_err = [], str(e)[:120]
        det = self.mlog.data["details"]
        known = {str(m["match_id"]) for m in rec}
        for mid, o in list(self.mlog.data["own"].items()):   # матчи, которые программа видела сама
            if mid in known:
                continue
            d = det.get(mid) or {}
            mp = next((x for x in d.get("players") or [] if x.get("account_id") == me), None)
            rec.append({"match_id": int(mid), "start_time": d.get("start_time") or o.get("t"), "duration": d.get("duration"), "radiant_win": d.get("radiant_win"),
                        "game_mode": d.get("game_mode"), "lobby_type": d.get("lobby_type"), "player_slot": (mp or {}).get("player_slot"),
                        "hero_id": (mp or {}).get("hero_id"), "kills": (mp or {}).get("kills"), "deaths": (mp or {}).get("deaths"),
                        "assists": (mp or {}).get("assists"), "party_size": None, "_own": True, "_noplayer": bool(d) and not mp})
        if not rec and od_err:
            raise RuntimeError("OpenDota не отдала твои матчи: " + od_err)
        rec = sorted(rec, key=lambda m: -(m.get("start_time") or 0))[:15]
        for m in rec:
            d = det.get(str(m["match_id"])) or {}
            mp = next((x for x in d.get("players") or [] if x.get("account_id") == me), None)
            if mp is not None:                         # сторону берём из итогов матча — они точнее списка
                m["player_slot"] = mp.get("player_slot")
            m["win"] = None if m.get("radiant_win") is None or m.get("player_slot") is None else (m["radiant_win"] == (m["player_slot"] < 128))
        now = time.time()
        missing = [str(m["match_id"]) for m in rec if str(m["match_id"]) not in det and now - self._ml_fail.get(str(m["match_id"]), 0) > 60]
        if missing and not self._ml_busy:
            self._ml_busy = True
            threading.Thread(target=self._ml_load, args=(missing,), daemon=True).start()
        heroes = self.svc.hero_info()
        anchor, step = self.mlog.data.get("anchor"), int(self.mlog.data.get("step") or 25)
        mmr = mmr_series(rec, anchor, step)
        views = [self._match_view(m, det.get(str(m["match_id"])), me, heroes, mmr) for m in rec]
        wins = sum(1 for v in views if v["win"]); losses = sum(1 for v in views if v["win"] is False)
        rk = [v for v in views if v["ranked"] and v["win"] is not None]
        k = sum(v["k"] or 0 for v in views); dd = sum(v["d"] or 0 for v in views); a = sum(v["a"] or 0 for v in views)
        wl = {}
        try:
            wl = self.svc.win_loss(me)
        except Exception as e:
            log("wl", e)
        tot = (wl.get("win") or 0) + (wl.get("lose") or 0)
        if not tot:
            wl = {}
        now_mmr = next((v["mmr"] for v in views if v["mmr"] is not None), None)
        if now_mmr is None and anchor:
            now_mmr = anchor.get("mmr")
        series = [v["mmr"] for v in reversed(views) if v["mmr"] is not None]
        closed = not od_err and not known
        if closed != bool(self.mlog.data.get("closed_seen")):
            self.mlog.data["closed_seen"] = closed
            if closed:
                threading.Thread(target=lambda: self._safe(self.svc.od_refresh, me), daemon=True).start()
        return {"matches": views, "loading": len(missing), "anchor": anchor, "step": step, "history_closed": closed,
                "summary": {"wins": wins, "losses": losses, "wr": round(100 * wins / (wins + losses)) if wins + losses else None,
                            "rk_w": sum(1 for v in rk if v["win"]), "rk_l": sum(1 for v in rk if not v["win"]),
                            "kda": round((k + a) / max(1, dd), 2), "avg": [round(k / max(1, len(views)), 1), round(dd / max(1, len(views)), 1), round(a / max(1, len(views)), 1)],
                            "all_w": wl.get("win"), "all_l": wl.get("lose"), "all_wr": round(100 * (wl.get("win") or 0) / tot, 1) if tot else None,
                            "mmr": now_mmr, "mmr_delta": (series[-1] - series[0]) if len(series) > 1 else 0, "series": series}}

    def _ml_load(self, mids):
        try:
            for mid in mids:
                try:
                    d = self.svc.od_match(mid)
                    with self.mlog.lock:
                        self.mlog.data["details"][mid] = trim_match(d)
                    self.mlog.save()
                except Exception as e:
                    self._ml_fail[mid] = time.time()     # OpenDota ещё не обработала матч — спросим через минуту
                    log("match log", mid, str(e)[:80])
        finally:
            self._ml_busy = False

    def api_mmr_set(self, mmr, after=None, step=None):
        try:
            v = int(str(mmr).strip())
        except ValueError:
            raise RuntimeError("MMR — это число, например 3450")
        if not 0 <= v <= 20000:
            raise RuntimeError("MMR должен быть от 0 до 20000")
        with self.mlog.lock:
            self.mlog.data["anchor"] = {"mmr": v, "after": str(after or ""), "time": time.time()}
            if step is not None:
                st = int(step)
                if not 1 <= st <= 100:
                    raise RuntimeError("шаг — от 1 до 100")
                self.mlog.data["step"] = st
        self.mlog.save()
        return {"ok": True}

    def api_match_inv(self, match_id):
        """Посчитать инвентари игроков прошлого матча (если во время игры программа их не видела)."""
        mid = str(match_id)
        det = self.mlog.data["details"].get(mid)
        if not det:
            raise RuntimeError("итоги этого матча ещё загружаются")
        if mid in self._ml_inv:
            return {"started": False}
        self._ml_inv.add(mid)
        snap = self.mlog.data["snap"].get(mid) or {}
        accs = [x.get("account_id") for x in det["players"] if x.get("account_id") and x.get("account_id") != 4294967295 and (snap.get(str(x.get("account_id"))) or {}).get("inv") is None]

        def one(acc):
            try:
                inv = self.svc.inventory(str(acc_to_64(acc)), 570, "usd")
                self.mlog.set_inv(mid, acc, round(inv["total"], 2), f"{inv.get('tradable_items', inv['count'])} в трейд")
            except Exception as e:
                m = str(e)
                self.mlog.set_inv(mid, acc, None, "скрыт" if ("403" in m or "скрыт" in m) else "ошибка")

        def work():
            try:
                with ThreadPoolExecutor(3) as ex:
                    list(ex.map(one, accs))
            finally:
                self._ml_inv.discard(mid)
        threading.Thread(target=work, daemon=True).start()
        return {"started": True, "count": len(accs)}

    # ---------------- быстрый перевод из буфера (без фокуса — работает и в полноэкранной Dota)
    QT_TITLE = "Dota Checker — быстрый перевод"

    def _quick(self):
        if self._qt_busy:
            return
        self._qt_busy = True
        self.qt = {"state": "busy", "t": time.time(), "kind": "", "src": "", "res": None, "err": ""}
        self._qt_show(True)
        try:
            img = None
            try:
                img = clip_image_png()
            except RuntimeError as e:
                if "нет картинки" not in str(e):
                    raise
            if img:
                self.qt.update(kind="image")
                r = ai_translate_image(self.cfg, img)
                self.qt.update(state="ok", res=r)
            else:
                text = clip_text().strip()[:600]
                if not text:
                    raise RuntimeError("Буфер пуст. Скопируй сообщение (или сделай скриншот Win+Shift+S) и нажми клавишу ещё раз")
                out = bool(re.search(r"[А-Яа-яЁё]", text)) and not re.search(r"[\u4e00-\u9fff]", text)
                self.qt.update(kind="out" if out else "in", src=text)
                r = self.api_tr(text, "out" if out else "in")
                self.qt.update(state="ok", res=r)
        except Exception as e:
            self.qt.update(state="err", err=str(e)[:300])
        finally:
            self._qt_busy = False
            self.qt["t"] = time.time()

    def _qt_show(self, show):
        with self._ovl_lock:
            if self.qt_factory is None:
                return
            if show:
                if self.qt_win is None:
                    self.qt_win = self.qt_factory()
                else:
                    self.qt_win.show()
                self._qt_visible = True
            elif self.qt_win is not None and self._qt_visible:
                self.qt_win.hide()
                self._qt_visible = False

    def api_qt_state(self):
        return dict(self.qt, now=time.time(), theme=self.cfg.get("ui_theme", "dark"), bg=self.cfg.get("ui_bg", "aurora"), lux=self.cfg.get("ui_lux", 0), custom=skin_clean(self.cfg.get("ui_custom")), key=self.cfg.get("qt_key", ""))

    def api_qt_hide(self):
        self._qt_show(False)
        return {"ok": True}

    def _prewarm_heroes(self):
        """Один раз скачиваем картинки всех героев в кэш — в лобби они появляются мгновенно."""
        time.sleep(20)
        try:
            heroes = self.svc.hero_info()
            urls = [HERO_IMG.format(v[1]) for v in heroes.values() if v and v[1]]
            todo = [u for u in urls if not os.path.exists(os.path.join(IMG_DIR, hashlib.sha1(u.encode()).hexdigest() + ".png"))]
            if not todo:
                return
            log("hero images", "скачиваю", len(todo))
            with ThreadPoolExecutor(4) as ex:
                list(ex.map(lambda u: self._safe(img_get, u), todo))
        except Exception as e:
            log("hero prewarm", e)

    def _keep_on_top(self):
        """Полноэкранная Dota иногда перекрывает окна поверх неё — раз в 2 секунды возвращаем их наверх, не забирая фокус."""
        if sys.platform != "win32":
            return
        import ctypes
        u = ctypes.windll.user32
        u.FindWindowW.restype = ctypes.c_void_p
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        while True:
            time.sleep(2)
            try:
                for vis, title in ((self._ovl_visible, self.OVL_TITLE), (self._lob_visible, self.LOB_TITLE), (self._tr_visible, self.TR_TITLE), (self._qt_visible, self.QT_TITLE)):
                    if vis:
                        h = u.FindWindowW(None, title)
                        if h:
                            u.SetWindowPos(h, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # TOPMOST, без перемещения и фокуса
            except Exception:
                pass

    def api_clip_image(self):
        return {"image": clip_image()}

    def _hotkey(self, cid):
        kind, arg = cid
        try:
            if kind == "stop":
                self.api_sound_stop()
            elif kind == "snd" and self.sound.ok:
                self.api_sound_play(arg)
            elif kind == "ovl":
                self._ovl_action(arg)
            elif kind == "lob":
                self.api_lobovl_toggle()
            elif kind == "qt":
                threading.Thread(target=self._quick, daemon=True).start()
            elif kind == "tr":
                self.api_tr_toggle()
            elif kind == "pause":
                self.api_binds_pause()
        except Exception as e:
            log("hotkey", e)

    # ---------- биндер
    def api_binds(self):
        return self.cfg["binds"]

    def api_bind_add(self, key, channel="all", text="", lang=""):
        key, text = str(key).strip().lower(), str(text).strip()
        if not key or not text:
            raise RuntimeError("нужны клавиша и фраза")
        if lang:
            text = self._smart_tr(text, lang)["tr"]
        self.cfg["binds"] = [b for b in self.cfg["binds"] if b["key"] != key] + [{"key": key, "channel": channel, "text": text}]
        save_json(CONFIG_PATH, self.cfg)
        return self.cfg["binds"]

    def api_bind_del(self, key):
        self.cfg["binds"] = [b for b in self.cfg["binds"] if b["key"] != key]
        save_json(CONFIG_PATH, self.cfg)
        return self.cfg["binds"]

    def api_binds_write(self):
        write_binds(self.cfg["dota_path"], self.cfg["binds"])
        return True

    # ---------- настройки
    # ---------- локальный профиль (ник + пароль на этом ПК)
    @staticmethod
    def _pw_hash(pw, salt):
        return hashlib.pbkdf2_hmac("sha256", str(pw).encode("utf-8"), bytes.fromhex(salt), 200_000).hex()

    def _profile_view(self):
        p = self.profile
        return {"exists": bool(p.get("hash")), "name": p.get("name", ""), "authed": self.authed,
                "remember": bool(p.get("remember")), "created": p.get("created")}

    def api_profile(self):
        return self._profile_view()

    def api_register(self, name, password, remember=True):
        if self.profile.get("hash"):
            raise RuntimeError("профиль уже создан — войди")
        name = str(name).strip()
        if not 2 <= len(name) <= 24:
            raise RuntimeError("ник: от 2 до 24 символов")
        if len(str(password)) < 4:
            raise RuntimeError("пароль: минимум 4 символа")
        salt = secrets.token_hex(16)
        self.profile = {"name": name, "salt": salt, "hash": self._pw_hash(password, salt),
                        "remember": bool(remember), "created": time.time()}
        save_json(PROFILE_PATH, self.profile)
        self.authed = True
        return self._profile_view()

    def api_login(self, password, remember=None):
        p = self.profile
        if not p.get("hash"):
            raise RuntimeError("профиль ещё не создан")
        if self._auth_fail >= 3:
            time.sleep(min(5, self._auth_fail - 2))   # притормаживаем перебор
        if not hmac.compare_digest(self._pw_hash(password, p["salt"]), p["hash"]):
            self._auth_fail += 1
            raise RuntimeError("неверный пароль")
        self._auth_fail = 0
        if remember is not None:
            p["remember"] = bool(remember)
            save_json(PROFILE_PATH, p)
        self.authed = True
        return self._profile_view()

    def api_logout(self):
        self.authed = False
        if self.profile.get("remember"):
            self.profile["remember"] = False
            save_json(PROFILE_PATH, self.profile)
        return self._profile_view()

    def api_profile_update(self, name=None, remember=None, old_password="", new_password=""):
        p = self.profile
        if name is not None:
            name = str(name).strip()
            if not 2 <= len(name) <= 24:
                raise RuntimeError("ник: от 2 до 24 символов")
            p["name"] = name
        if remember is not None:
            p["remember"] = bool(remember)
        if new_password:
            if not hmac.compare_digest(self._pw_hash(old_password, p["salt"]), p["hash"]):
                raise RuntimeError("старый пароль не подходит")
            if len(str(new_password)) < 4:
                raise RuntimeError("новый пароль: минимум 4 символа")
            p["salt"] = secrets.token_hex(16)
            p["hash"] = self._pw_hash(new_password, p["salt"])
        save_json(PROFILE_PATH, p)
        return self._profile_view()

    def api_profile_reset(self):
        """Забыл пароль: удаляем только профиль, настройки остаются."""
        self.profile = {}
        self.authed = False
        try:
            os.remove(PROFILE_PATH)
        except OSError:
            pass
        return self._profile_view()

    def api_settings(self):
        c = self.cfg
        return {"dota_path": c["dota_path"], "my_account_id": c["my_account_id"], "target_lang": c["target_lang"],
                "reply_lang": c["reply_lang"], "has_key": bool(c["steam_api_key"]), "has_lzt": bool(c["lzt_token"] or shared_lzt()),
                "real_factor": c.get("real_factor", 0.70), "version": APP_VERSION}

    def api_settings_save(self, **d):
        if "my_account_id" in d:
            raw = str(d["my_account_id"] or "").strip()
            m = re.search(r"\d{5,17}", raw)
            if raw and not m:
                raise RuntimeError("Steam ID — это цифры (или ссылка вида steamcommunity.com/profiles/…)")
            d["my_account_id"] = to_acc(m.group(0)) if m else 0
        if d.get("dota_path") and not os.path.isdir(str(d["dota_path"]).strip()):
            raise RuntimeError("такой папки нет — проверь путь к Dota (…\\game\\dota)")
        for k in ("dota_path", "my_account_id", "target_lang", "reply_lang"):
            if k in d:
                self.cfg[k] = d[k].strip() if isinstance(d[k], str) else d[k]
        if "real_factor" in d:
            try:
                self.cfg["real_factor"] = min(max(float(d["real_factor"]), 0.1), 1.0)
            except Exception:
                pass
        for k in ("steam_api_key", "lzt_token"):   # пустое поле = не менять; "-" = удалить
            v = str(d.get(k, "")).strip()
            if v == "-":
                self.cfg[k] = ""
            elif v:
                self.cfg[k] = v
        save_json(CONFIG_PATH, self.cfg)
        self.server_id = None
        return self.api_settings()

    def api_fix_condebug(self):
        res = fix_condebug()
        if not res.get("ok"):
            raise RuntimeError(res.get("msg", "не получилось"))
        return res

    def api_health(self):
        """Живой чек-лист для интерфейса."""
        dp = self.cfg.get("dota_path") or ""
        outs = self.sound.outputs() if self.sound.ok else []
        try:
            n_snd = len([f for f in os.listdir(self._sdir()) if f.lower().endswith(SND_EXT)])
        except Exception:
            n_snd = 0
        return {"dota": os.path.isdir(dp), "steam_key": bool(self.cfg.get("steam_api_key")),
                "condebug": os.path.exists(os.path.join(dp, "console.log")) or condebug_enabled(),
                "cable": any("CABLE Input" in o for o in outs), "sound_libs": self.sound.ok,
                "voice": self.voice_state, "sounds": n_snd, "lzt": bool(self.cfg.get("lzt_token") or shared_lzt()),
                "me": self.cfg.get("my_account_id")}

    def api_diag(self):
        return open(run_diag(self.cfg), encoding="utf-8").read()

    # ---------- отчёт об ошибках (для скриншота и отправки разработчику)
    def api_ui_error(self, msg="", where=""):
        log("ui-error", str(where)[:200], str(msg)[:600])
        return True

    def api_report(self):
        rep = build_report(self)
        self._report_path = rep["file"]
        return rep

    def api_open_report(self):
        p = getattr(self, "_report_path", "") or os.path.join(HERE, "report.txt")
        if sys.platform == "win32" and os.path.exists(p):
            os.startfile(p)
        return True


# ------------------------------------------------------------------ сервер интерфейса

_BG = None


def _bg_photo():
    """Картинка «Неба» для оверлеев — та же, что вшита в ui.html."""
    global _BG
    if _BG is None:
        _BG = b""
        try:
            import base64
            with open(os.path.join(RES, "ui.html"), encoding="utf-8") as f:
                t = f.read()
            m = re.search(r'BGIMG="data:image/jpeg;base64,([A-Za-z0-9+/=]+)"', t)
            if m:
                _BG = base64.b64decode(m.group(1))
        except Exception as e:
            log("bg", e)
    return _BG


def make_server(core, token):
    import http.server

    ui_path = os.path.join(RES, "ui.html")

    class H(http.server.BaseHTTPRequestHandler):
        port = 0

        def log_message(self, *a):
            pass

        def _local(self):
            """Запросы принимаем только на свой адрес — чужие сайты в браузере до API не доберутся."""
            ok_hosts = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
            if (self.headers.get("Host") or "").lower() not in ok_hosts:
                return False
            org = self.headers.get("Origin")
            return not org or org.lower() in {"http://" + h for h in ok_hosts}

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _static(self, fn):
            """Скрипты и стили: браузер кэширует, но каждый раз сверяет ETag — после обновления файлов сразу берёт новые."""
            try:
                with open(os.path.join(RES, fn), "rb") as f:
                    data = f.read()
            except OSError:
                return self._send(404, b"", "text/plain")
            tag = '"' + hashlib.md5(data).hexdigest()[:16] + '"'
            if self.headers.get("If-None-Match") == tag:
                self.send_response(304)
                self.send_header("ETag", tag)
                self.end_headers()
                return
            ct = "text/css; charset=utf-8" if fn.endswith(".css") else "application/javascript; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.send_header("ETag", tag)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._local():
                return self._send(403, '{"error":"forbidden"}')
            path = self.path.split("?")[0]
            if path in ("/icon.png", "/icon.svg", "/favicon.ico"):
                fn = {"/icon.png": "icon.png", "/icon.svg": "icon.svg", "/favicon.ico": "app.ico"}[path]
                ct = {"png": "image/png", "svg": "image/svg+xml", "ico": "image/x-icon"}[fn.rsplit(".", 1)[1]]
                try:
                    with open(os.path.join(RES, fn), "rb") as f:
                        return self._send(200, f.read(), ct)
                except OSError:
                    return self._send(404, "{}")
            if path in ("/coach.js", "/logo.js", "/skin.js", "/ds.css", "/overlay_theme.css"):
                return self._static(path.strip("/"))
            if path == "/img":
                q = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
                try:
                    data, ext = img_get((q.get("u") or [""])[0])
                except Exception:
                    return self._send(404, b"", "text/plain")
                self.send_response(200)
                self.send_header("Content-Type", "image/png" if ext == ".png" else "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "max-age=604800")
                self.end_headers()
                return self.wfile.write(data)
            if path == "/bg.jpg":
                data = _bg_photo()
                return self._send(200 if data else 404, data or b"", "image/jpeg")
            if path in ("/overlay", "/overlay_lobby", "/translator", "/quick"):
                try:
                    with open(os.path.join(RES, path.strip("/") + ".html"), encoding="utf-8") as f:
                        html = f.read().replace("__TOKEN__", token)
                    return self._send(200, html, "text/html; charset=utf-8")
                except OSError:
                    return self._send(404, "{}")
            if path in ("/", "/index.html"):
                with open(ui_path, encoding="utf-8") as f:
                    html = f.read().replace("__TOKEN__", token)
                self._send(200, html, "text/html; charset=utf-8")
            else:
                self._send(404, "{}")

        def do_POST(self):
            if not self._local() or self.headers.get("X-Token") != token or not self.path.startswith("/api/"):
                return self._send(403, '{"error":"forbidden"}')
            name = "api_" + self.path[5:].split("?")[0]
            fn = getattr(core, name, None)
            if fn and not core.authed and name not in ("api_profile", "api_register", "api_login", "api_profile_reset"):
                return self._send(200, '{"ok":false,"error":"AUTH"}')
            if not fn:
                return self._send(404, '{"error":"no method"}')
            try:
                n = int(self.headers.get("Content-Length") or 0)
                args = json.loads(self.rfile.read(n) or b"{}") if n else {}
                res = fn(**args)
                self._send(200, json.dumps({"ok": True, "data": res}, ensure_ascii=False))
            except Exception as e:
                log("api", name, traceback.format_exc())
                self._send(200, json.dumps({"ok": False, "error": str(e)[:400]}, ensure_ascii=False))

    class Srv(http.server.ThreadingHTTPServer):
        # Windows: SO_REUSEADDR позволил бы двум копиям программы сесть на один порт — там берём «исключительный» порт.
        # Linux/mac: REUSEADDR нужен, чтобы после перезапуска порт не был занят соединениями в TIME_WAIT.
        allow_reuse_address = sys.platform != "win32"
        daemon_threads = True

        def server_bind(self):
            if sys.platform == "win32":
                import socket
                try:
                    self.socket.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
                except OSError:
                    pass
            super().server_bind()

    srv = None
    # постоянный порт = постоянный адрес страницы, иначе браузерное хранилище (фразы, вкладки, тема) обнулялось бы при каждом запуске
    for p in (47615, 47616, 47617, 0):
        try:
            srv = Srv(("127.0.0.1", p), H)
            break
        except OSError:
            continue
    H.port = srv.server_address[1]
    return srv


def find_browser():
    cands = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
             os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]
    return next((c for c in cands if os.path.isfile(c)), None)


# ---------------------------------------------------------------- диагностика

# ---------------------------------------------------------------- отчёт об ошибках

def _redact(text, cfg):
    for v in [cfg.get("steam_api_key"), cfg.get("lzt_token"), (cfg.get("ai") or {}).get("key")]:
        v = str(v or "").strip()
        if len(v) >= 8:
            text = text.replace(v, "***")
    text = re.sub(r"(key=|token=|access_token=)[^&\s\"']{8,}", r"\1***", text)
    return text


def _net_check(url, timeout=8):
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return True, f"ответ {r.status} за {time.time() - t:.1f} с"
    except urllib.error.HTTPError as e:
        return True, f"доступен (HTTP {e.code}) за {time.time() - t:.1f} с"
    except Exception as e:
        return False, f"нет связи: {e.__class__.__name__} {str(e)[:120]}"


def recent_errors(limit=14, max_bytes=120_000):
    """Последние ошибки из companion.log: первая строка записи + последняя строка исключения."""
    if not os.path.exists(LOG_PATH):
        return []
    txt = read_tail(LOG_PATH, max_bytes)
    entries, cur = [], None
    for line in txt.splitlines():
        if re.match(r"^\d\d:\d\d:\d\d ", line):
            if cur:
                entries.append(cur)
            cur = [line]
        elif cur is not None:
            cur.append(line)
    if cur:
        entries.append(cur)
    out = []
    bad = re.compile(r"Error|Exception|Traceback|HTTP [45]\d\d|timed out|не отвечает|не удалось|ui-error|refused|denied", re.I)
    for e in entries:
        whole = "\n".join(e)
        if not bad.search(whole):
            continue
        last = next((l.strip() for l in reversed(e) if l.strip() and not l.startswith("  ")), e[0])
        head = e[0][:160]
        out.append(head if last == e[0] else f"{head}  →  {last[:200]}")
    # одинаковые подряд — схлопываем
    res = []
    for x in out:
        key = re.sub(r"^\d\d:\d\d:\d\d ", "", x)
        if res and re.sub(r"^\d\d:\d\d:\d\d ", "", res[-1][0]) == key:
            res[-1][1] += 1
        else:
            res.append([x, 1])
    return [x + (f"  (×{n})" if n > 1 else "") for x, n in res][-limit:]


def build_report(core):
    import platform
    cfg = core.cfg
    rows = []

    def row(ok, title, detail=""):
        rows.append({"ok": ok, "t": title, "d": str(detail)})

    steam = find_steam_path()
    dp = cfg.get("dota_path") or ""
    row(True, "Версия программы", f"{APP_VERSION} · {platform.platform()} · Python {sys.version.split()[0]}")
    row(bool(steam), "Steam", steam or "не найден")
    row(bool(dp and os.path.isdir(dp)), "Папка Dota", dp or "не найдена — укажи в Настройках")
    cl = os.path.join(dp, "console.log") if dp else ""
    has_cl = bool(cl and os.path.exists(cl))
    cd = condebug_enabled(steam)
    row(cd or has_cl, "-condebug", ("в параметрах запуска есть" if cd else "в параметрах запуска НЕТ — Настройки → Игра → «Включить»")
        + (f" · console.log обновлён {int(time.time() - os.path.getmtime(cl))} с назад" if has_cl else " · console.log нет"))
    row(bool(cfg.get("steam_api_key")), "Steam API ключ", "вставлен" if cfg.get("steam_api_key") else "не вставлен — Настройки → Ключи")
    row(bool(cfg.get("my_account_id")), "Мой Steam ID", cfg.get("my_account_id") or "не найден")
    running = dota_running()
    L = core.lobby
    row(None, "Dota сейчас", ("запущена" if running else "не запущена" if running is False else "не проверить")
        + f" · фаза: {L.get('phase')} · {L.get('state', '')}" + (f" · {L.get('note')}" if L.get("note") else ""))
    try:
        row(core.sound.ok, "Звук (саундпад)", "ок" if core.sound.ok else core.sound.err)
        outs = core.sound.outputs() if core.sound.ok else []
        cab = any("cable" in o.lower() for o in outs)
        row(cab, "VB-Cable", "найден" if cab else "не найден — нужен для фраз в микрофон")
    except Exception as e:
        row(False, "Звук (саундпад)", e)
    checks = {"Steam Web API (api.steampowered.com)": "https://api.steampowered.com/ISteamWebAPIUtil/GetServerInfo/v1/",
              "Сайт Steam (steamcommunity.com)": "https://steamcommunity.com/",
              "Цены (tastyrock.com)": "https://tastyrock.com/",
              "Переводчик (translate.googleapis.com)": "https://translate.googleapis.com/"}
    res = {}
    ths = [threading.Thread(target=lambda n=n, u=u: res.__setitem__(n, _net_check(u)), daemon=True) for n, u in checks.items()]
    for t in ths:
        t.start()
    for t in ths:
        t.join(12)
    for n in checks:
        ok, d = res.get(n, (False, "нет ответа за 12 с"))
        row(ok, n, d)
    errs = recent_errors()
    lines = [f"Dota Checker — отчёт {time.strftime('%Y-%m-%d %H:%M:%S')}", ""]
    for r in rows:
        mark = "OK " if r["ok"] else ("—  " if r["ok"] is None else "!! ")
        lines.append(f"{mark}{r['t']}: {r['d']}")
    lines += ["", "--- последние ошибки ---"] + (errs or ["нет"])
    lines += ["", "--- хвост companion.log ---"] + read_tail(LOG_PATH, 6000).splitlines()[-60:] if os.path.exists(LOG_PATH) else []
    if has_cl:
        lines += ["", "--- хвост console.log (Dota) ---"] + read_tail(cl, 5000).splitlines()[-40:]
    text = _redact("\n".join(str(x) for x in lines) + "\n", cfg)
    path = os.path.join(HERE, "report.txt")
    try:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(text)
        desk = os.path.join(os.path.expanduser("~"), "Desktop")
        if os.path.isdir(desk):
            dpath = os.path.join(desk, "Dota Checker отчёт.txt")
            with open(dpath, "w", encoding="utf-8-sig") as f:
                f.write(text)
            path = dpath
    except OSError as e:
        log("report", e)
    log("report saved", path)
    return {"rows": rows, "errors": [_redact(e, cfg) for e in errs], "file": path, "text": text,
            "time": time.strftime("%d.%m.%Y %H:%M")}


def run_diag(cfg=None):
    cfg = cfg or load_config()
    out = []

    def w(*a):
        out.append(" ".join(str(x) for x in a))

    def step(name, fn):
        try:
            w(f"[OK] {name}: {fn()}")
        except Exception as e:
            w(f"[!!] {name}: {e.__class__.__name__}: {str(e)[:300]}")

    w("Dota Checker diag", time.strftime("%Y-%m-%d %H:%M:%S"), "python", sys.version.split()[0])
    steam = find_steam_path()
    w("steam:", steam, "| dota:", cfg.get("dota_path") or find_dota_path(steam))
    me = cfg.get("my_account_id") or find_my_account(steam)
    w("my account:", me, "| steam key:", "есть" if cfg.get("steam_api_key") else "нет",
      "| lzt token:", "есть" if cfg.get("lzt_token") else "нет")
    dp = cfg.get("dota_path") or find_dota_path(steam) or ""
    w("console.log:", os.path.exists(os.path.join(dp, "console.log")), "| server_log.txt:", os.path.exists(os.path.join(dp, "server_log.txt")))
    sp = SoundPad()
    w("soundpad libs:", "ok" if sp.ok else sp.err)
    if sp.ok:
        w("outputs:", "; ".join(sp.outputs()[:12]))
    step("hotkey parse Ctrl+Num1", lambda: parse_hotkey("Ctrl+Num1"))
    step("translate zh->ru", lambda: translate("你好，我们一起推中路吧", "ru"))
    step("translate ru->en", lambda: translate("давай пушить мид", "en"))
    svc = Services(cfg)
    step("opendota heroes", lambda: len(svc.hero_names()))
    step("price book dota (все цены)", lambda: f"{len(svc.price_book(570))} предметов")
    if me:
        step("opendota me", lambda: svc.player(me))
        step("opendota peers", lambda: len(svc.peers(me)))
        if cfg.get("steam_api_key"):
            def srv():
                s, st = svc.my_server(me)
                if s:
                    rt = svc.realtime(s)
                    pl = parse_realtime(rt, svc.hero_info())
                    return f"{st} server={s} players={len(pl)} sample={pl[:2]}"
                return st
            step("steam lobby", srv)
        step("inventory me (" + ("lzt" if cfg.get("lzt_token") else "steam free") + ")", lambda: {k: v for k, v in svc.inventory(acc_to_64(me), 570, "usd").items() if k != "items"})
    step("dota2.exe запущена", dota_running)
    if os.path.exists(os.path.join(dp, "console.log")):
        step("фаза по console.log", lambda: {k: v for k, v in analyze_log(read_tail(os.path.join(dp, "console.log"), 3_000_000)).items() if k != "match"})
        with open(os.path.join(dp, "console.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 6000))
            tail = f.read().decode("utf-8", "replace").splitlines()[-40:]
        w("--- console.log tail ---")
        out.extend(tail)
    path = os.path.join(HERE, "diag.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return path



def shared_lzt():
    """Токен LZT из файла lzt_shared.txt рядом с программой — если хозяин программы дал его другу лично."""
    for d in (HERE, os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else HERE):
        try:
            with open(os.path.join(d, "lzt_shared.txt"), encoding="utf-8-sig") as f:
                t = f.read().strip()
            if t:
                return t
        except OSError:
            pass
    return ""

def brand_shortcut(core):
    """Один раз после переименования: ярлык «Dota Companion» на Рабочем столе становится «Dota Checker» с новой иконкой.
    Трогаем только ярлык, который ведёт в папку программы. Сам exe не переименовываем — он занят, пока программа работает."""
    if sys.platform != "win32" or core.cfg.get("brand_lnk") == 2:
        return
    time.sleep(4)
    d = HERE.replace("'", "''")
    exe = (sys.executable if getattr(sys, "frozen", False) else "").replace("'", "''")   # скачали готовый exe — сразу сделаем ярлык
    ps = (
        "$ErrorActionPreference='Stop';$sh=New-Object -ComObject WScript.Shell;"
        f"$dir='{d}';$ico=Join-Path $dir 'checker.ico';$exe='{exe}';"
        "foreach($d in @([Environment]::GetFolderPath('Desktop'),(Join-Path $env:APPDATA 'Microsoft\\Windows\\Start Menu\\Programs'))){"
        "$old=Join-Path $d 'Dota Companion.lnk';$new=Join-Path $d 'Dota Checker.lnk';$src=$null;"
        "if(Test-Path -LiteralPath $old){$o=$sh.CreateShortcut($old);$t=$o.TargetPath;"
        "if(($o.WorkingDirectory -ieq $dir) -or ($t -and ((Split-Path $t) -ieq $dir))){$src=$o}};"
        "if($src){$s=$sh.CreateShortcut($new);$s.TargetPath=$src.TargetPath;$s.Arguments=$src.Arguments;$s.WorkingDirectory=$src.WorkingDirectory;"
        "$s.IconLocation=$ico+',0';$s.Description='Dota Checker';$s.Save();if(Test-Path -LiteralPath $new){Remove-Item -LiteralPath $old -Force}}"
        "elseif(Test-Path -LiteralPath $new){$s=$sh.CreateShortcut($new);$s.IconLocation=$ico+',0';$s.Save()}"
        "elseif($exe -and ($d -eq [Environment]::GetFolderPath('Desktop'))){$s=$sh.CreateShortcut($new);$s.TargetPath=$exe;$s.WorkingDirectory=$dir;"
        "$s.IconLocation=$ico+',0';$s.Description='Dota Checker';$s.Save()}};"
        "try{ie4uinit.exe -show}catch{}"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", ps],
                           capture_output=True, timeout=40, creationflags=0x08000000)
        if r.returncode == 0:
            core.cfg["brand_lnk"] = 2
            core._ovl_save()
        else:
            log("brand lnk", (r.stderr or b"")[:300].decode("utf-8", "replace"))
    except Exception as e:
        log("brand lnk", e)

def main():
    if "--report" in sys.argv:
        try:
            run_diag()
        except Exception:
            log("diag", traceback.format_exc())
        return
    if "--fix-condebug" in sys.argv:
        res = fix_condebug()
        save_json(os.path.join(HERE, "patch_result.json"), res)
        log("fix-condebug", res)
        return
    if "--diag" in sys.argv:
        print(open(run_diag(), encoding="utf-8").read())
        return
    import secrets
    import subprocess
    try:
        snapshot_version()                    # копия текущей версии — чтобы можно было откатиться
    except Exception:
        log("snapshot", traceback.format_exc())
    core = Core()
    token = secrets.token_hex(16)
    srv = make_server(core, token)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    log("ui at", url)

    # 1) Своё окно программы (pywebview + WebView2) — как отдельное приложение
    try:
        import webview
        main_win = webview.create_window(APP_NAME, url, width=1320, height=840, min_size=(1000, 620),
                                         background_color="#05060b", text_select=True)

        def make_overlay():
            """Окно-оверлей саундпада: без рамки, всегда поверх, не забирает фокус у Dota."""
            xy = core.cfg.get("ovl_xy")
            if not xy:
                try:
                    sc = webview.screens[0]
                    xy = [sc.width - Core.OVL_W - 24, 120]
                except Exception:
                    xy = [1500, 120]
            h = Core.OVL_HC if core.cfg.get("ovl_collapsed") else Core.OVL_H
            kw = dict(width=Core.OVL_W, height=h, x=int(xy[0]), y=int(xy[1]), frameless=True, easy_drag=False,
                      on_top=True, resizable=False, background_color="#0b0d18", focus=False, shadow=True)
            try:
                w = webview.create_window(Core.OVL_TITLE, url + "overlay", **kw)
            except TypeError:                     # старый pywebview без части параметров
                for k in ("focus", "shadow", "easy_drag"):
                    kw.pop(k, None)
                w = webview.create_window(Core.OVL_TITLE, url + "overlay", **kw)
            try:
                w.events.moved += core._ovl_moved
            except Exception:
                pass
            try:
                w.events.shown += lambda *a: core._ovl_safe_alpha((0.05, 0.3, 1))
            except Exception:
                pass
            return w

        core.ovl_factory = make_overlay

        def make_lob_overlay():
            """Окно-оверлей лобби: игроки, герои, ранги, инвентари — поверх Dota, без фокуса."""
            xy = core.cfg.get("lob_xy")
            if not xy:
                xy = [40, 90]
            h = Core.LOB_HC if core.cfg.get("lob_collapsed") else Core.LOB_H
            kw = dict(width=Core.LOB_W, height=h, x=int(xy[0]), y=int(xy[1]), frameless=True, easy_drag=False,
                      on_top=True, resizable=False, background_color="#0b0d18", focus=False, shadow=True)
            try:
                w = webview.create_window(Core.LOB_TITLE, url + "overlay_lobby", **kw)
            except TypeError:
                for k in ("focus", "shadow", "easy_drag"):
                    kw.pop(k, None)
                w = webview.create_window(Core.LOB_TITLE, url + "overlay_lobby", **kw)
            try:
                w.events.moved += core._lob_moved
            except Exception:
                pass
            try:
                w.events.shown += lambda *a: core._safe(core._win_alpha, Core.LOB_TITLE, core._lob_alpha(), (0.05, 0.3, 1))
            except Exception:
                pass
            return w

        core.lob_factory = make_lob_overlay

        def make_translator():
            """Мини-переводчик: окно с фокусом (в нём надо печатать), поверх игры, по центру сверху."""
            sw = 1920
            try:
                import ctypes
                sw = ctypes.windll.user32.GetSystemMetrics(0)
            except Exception:
                pass
            kw = dict(width=560, height=380, x=max(0, sw // 2 - 280), y=110, frameless=True, easy_drag=False,
                      on_top=True, resizable=False, background_color="#0b0d18", shadow=True)
            try:
                w = webview.create_window(Core.TR_TITLE, url + "translator", **kw)
            except TypeError:
                kw.pop("shadow", None)
                kw.pop("easy_drag", None)
                w = webview.create_window(Core.TR_TITLE, url + "translator", **kw)
            try:
                w.events.shown += lambda *a: core._safe(core._win_alpha, Core.TR_TITLE, 1.0, (0.05, 0.3, 1))
            except Exception:
                pass
            return w

        core.tr_factory = make_translator

        def make_quick():
            """Быстрый перевод: маленькое окно без фокуса — Dota не сворачивается даже в полноэкранном режиме."""
            sw = 1920
            try:
                import ctypes
                sw = ctypes.windll.user32.GetSystemMetrics(0)
            except Exception:
                pass
            kw = dict(width=500, height=230, x=max(0, sw // 2 - 250), y=90, frameless=True, easy_drag=False,
                      on_top=True, resizable=False, background_color="#0b0d18", focus=False, shadow=True)
            try:
                w = webview.create_window(Core.QT_TITLE, url + "quick", **kw)
            except TypeError:
                for k in ("focus", "shadow", "easy_drag"):
                    kw.pop(k, None)
                w = webview.create_window(Core.QT_TITLE, url + "quick", **kw)
            try:
                w.events.shown += lambda *a: core._safe(core._win_alpha, Core.QT_TITLE, 1.0, (0.05, 0.3, 1))
            except Exception:
                pass
            return w

        core.qt_factory = make_quick

        def on_main_closed():
            ws = [core.ovl_win, core.lob_win, core.tr_win, core.qt_win]
            core.qt_factory, core.qt_win = None, None
            core.ovl_factory, core.ovl_win, core.lob_factory, core.lob_win = None, None, None, None
            core.tr_factory, core.tr_win = None, None
            for w in ws:
                if w:
                    try:
                        w.destroy()
                    except Exception:
                        pass
        main_win.events.closed += on_main_closed
        try:
            webview.settings["DRAG_REGION_SELECTOR"] = ".drag"
        except Exception:
            pass
        threading.Thread(target=brand_shortcut, args=(core,), daemon=True).start()
        ico = os.path.join(RES, "checker.ico")
        try:
            webview.start(private_mode=False, storage_path=os.path.join(HERE, ".webview"), icon=ico if os.path.exists(ico) else None)
        except TypeError:                     # старый pywebview без icon
            webview.start(private_mode=False, storage_path=os.path.join(HERE, ".webview"))
        core.sound.stop()
        core.sound.stop_passthrough()
        srv.shutdown()
        return
    except ImportError:
        log("pywebview не установлен — открываю окно через Edge")
    except Exception:
        log("webview", traceback.format_exc())

    # 2) Запасной вариант — окно Edge в режиме приложения
    browser = find_browser()
    if browser:
        prof = os.path.join(HERE, ".ui_profile")
        proc = subprocess.Popen([browser, f"--app={url}", f"--user-data-dir={prof}", "--window-size=1320,820",
                                 "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])
        proc.wait()
    else:
        webbrowser.open(url)
        while True:
            time.sleep(3600)
    core.sound.stop()
    core.sound.stop_passthrough()
    srv.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("crash", traceback.format_exc())
        raise
