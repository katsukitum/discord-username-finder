import ctypes
import json
import msvcrt
import os
import random
import shutil
import string
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime

API_URL = "https://discord.com/api/v9/unique-username/username-attempt-unauthed"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "available.txt")

# ANSI colors
RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RED = "\x1b[91m"
GREEN = "\x1b[92m"
YELLOW = "\x1b[93m"
BLUE = "\x1b[94m"
MAGENTA = "\x1b[95m"
CYAN = "\x1b[96m"
WHITE = "\x1b[97m"
GRAY = "\x1b[90m"
BG_GREEN = "\x1b[42m"
BLACK = "\x1b[30m"

CHARSETS = {
    "1": ("Только буквы (a-z)", string.ascii_lowercase),
    "2": ("Буквы + цифры (a-z, 0-9)", string.ascii_lowercase + string.digits),
    "3": ("Буквы + цифры + _ .", string.ascii_lowercase + string.digits + "_."),
}


def setup_console():
    """Enable UTF-8 and ANSI escape sequences in Windows cmd.exe."""
    if os.name == "nt":
        os.system("title Discord Username Finder")
        try:
            kernel32 = ctypes.windll.kernel32
            # STD_OUTPUT_HANDLE = -11, ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
            kernel32.SetConsoleOutputCP(65001)
        except Exception:
            pass
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def hide_cursor():
    sys.stdout.write("\x1b[?25l")
    sys.stdout.flush()


def show_cursor():
    sys.stdout.write("\x1b[?25h")
    sys.stdout.flush()


def clear_screen():
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()


def generate_username(length: int, charset: str, seen: set) -> str:
    """Generate a valid Discord username (no consecutive dots)."""
    for _ in range(500):
        name = "".join(random.choices(charset, k=length))
        if ".." in name:
            continue
        if name not in seen:
            seen.add(name)
            return name
    # Fallback if random space is nearly exhausted
    name = "".join(random.choices(charset, k=length))
    while ".." in name:
        name = "".join(random.choices(charset, k=length))
    return name


def check_username(username: str):
    """
    Check Discord username availability via public unauthenticated endpoint.
    Returns (status, detail):
      - ("available", "")
      - ("taken", "")
      - ("invalid", reason)
      - ("ratelimit", retry_after_seconds)
      - ("captcha", "Требуется CAPTCHA")
      - ("error", message)
    """
    payload = json.dumps({"username": username}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if data.get("taken") is False:
                return "available", ""
            return "taken", ""
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except Exception:
            data = {}

        if e.code == 429:
            retry_after = float(data.get("retry_after", 5.0))
            return "ratelimit", retry_after
        if "captcha_key" in data or "captcha_sitekey" in data:
            return "captcha", "Discord запросил CAPTCHA — сделай паузу"
        if e.code == 400:
            msg = data.get("message", "недопустимый")
            return "invalid", msg
        return "error", f"HTTP {e.code}"
    except Exception as e:
        return "error", str(e)[:40]


def save_available(username: str):
    with open(SAVE_FILE, "a", encoding="utf-8") as f:
        f.write(f"{username}\n")


def menu_screen():
    show_cursor()
    clear_screen()
    print(f"{MAGENTA}{BOLD}╔══════════════════════════════════════════════════════╗{RESET}")
    print(f"{MAGENTA}{BOLD}║{RESET}         {CYAN}{BOLD}DISCORD USERNAME FINDER  (CMD GUI){RESET}          {MAGENTA}{BOLD}║{RESET}")
    print(f"{MAGENTA}{BOLD}╚══════════════════════════════════════════════════════╝{RESET}")
    print()

    # 1. Length selection
    while True:
        raw_len = input(
            f"  {CYAN}▶{RESET} Длина юзернейма {GRAY}(2-32, по умолчанию 4){RESET}: "
        ).strip()
        if raw_len == "":
            length = 4
            break
        if raw_len.isdigit() and 2 <= int(raw_len) <= 32:
            length = int(raw_len)
            break
        print(f"    {RED}Введите число от 2 до 32.{RESET}")

    print()
    print(f"  {CYAN}▶{RESET} Набор символов:")
    for key, (label, _) in CHARSETS.items():
        default_mark = f" {GRAY}(по умолчанию){RESET}" if key == "2" else ""
        print(f"      {YELLOW}[{key}]{RESET} {label}{default_mark}")

    while True:
        choice = input(f"    Выбор {GRAY}(1-3){RESET}: ").strip()
        if choice == "":
            choice = "2"
        if choice in CHARSETS:
            charset_name, charset = CHARSETS[choice]
            break
        print(f"    {RED}Выберите 1, 2 или 3.{RESET}")

    print()
    while True:
        raw_delay = input(
            f"  {CYAN}▶{RESET} Задержка между проверками в сек {GRAY}(по умолчанию 1.2 — реже лимиты){RESET}: "
        ).strip().replace(",", ".")
        if raw_delay == "":
            delay = 1.2
            break
        try:
            delay = float(raw_delay)
            if delay >= 0:
                break
            print(f"    {RED}Задержка не может быть отрицательной.{RESET}")
        except ValueError:
            print(f"    {RED}Введите число, например 1.2 или 1.5.{RESET}")

    return length, charset_name, charset, delay


def render_ui(
    length: int,
    charset_name: str,
    delay: float,
    status_text: str,
    checked: int,
    taken_count: int,
    invalid_count: int,
    available_list: list,
    feed: deque,
):
    cols, rows = shutil.get_terminal_size((80, 28))
    width = max(58, min(cols - 2, 92))
    inner = width - 2

    lines = []
    # Top header box
    lines.append(f"{MAGENTA}{BOLD}╔{'═' * inner}╗{RESET}")
    title = " DISCORD USERNAME FINDER "
    pad_l = (inner - len(title)) // 2
    pad_r = inner - len(title) - pad_l
    lines.append(
        f"{MAGENTA}{BOLD}║{RESET}{' ' * pad_l}{CYAN}{BOLD}{title}{RESET}{' ' * pad_r}{MAGENTA}{BOLD}║{RESET}"
    )
    lines.append(f"{MAGENTA}{BOLD}╠{'═' * inner}╣{RESET}")

    info_line = (
        f" Длина: {YELLOW}{length}{RESET}  │  "
        f"Пауза: {CYAN}{delay:.1f}с{RESET}  │  "
        f"Символы: {WHITE}{charset_name}{RESET}"
    )
    lines.append(f"{MAGENTA}{BOLD}║{RESET}{info_line}")

    stats_line = (
        f" Проверено: {WHITE}{BOLD}{checked}{RESET}  │  "
        f"Свободно: {GREEN}{BOLD}{len(available_list)}{RESET}  │  "
        f"Занято: {RED}{taken_count}{RESET}  │  "
        f"Недопуст.: {GRAY}{invalid_count}{RESET}"
    )
    lines.append(f"{MAGENTA}{BOLD}║{RESET}{stats_line}")

    lines.append(f"{MAGENTA}{BOLD}║{RESET} Статус: {status_text}")
    lines.append(f"{MAGENTA}{BOLD}╠{'═' * inner}╣{RESET}")

    # Pinned available usernames section
    avail_header = f" {GREEN}{BOLD}★ СВОБОДНЫЕ ({len(available_list)}){RESET} {GRAY}(сохраняются в available.txt){RESET}"
    lines.append(f"{MAGENTA}{BOLD}║{RESET}{avail_header}")
    if available_list:
        recent_avail = available_list[-12:]
        avail_str = "  ".join(f"{BG_GREEN}{BLACK}{BOLD} {u} {RESET}" for u in recent_avail)
        lines.append(f"{MAGENTA}{BOLD}║{RESET} {avail_str}")
    else:
        lines.append(f"{MAGENTA}{BOLD}║{RESET} {GRAY}Пока не найдено...{RESET}")

    lines.append(f"{MAGENTA}{BOLD}╠{'═' * inner}╣{RESET}")
    controls = (
        f" {YELLOW}[P]{RESET} Пауза   "
        f"{YELLOW}[M]{RESET} Меню (сменить длину)   "
        f"{YELLOW}[Q]{RESET} Выход"
    )
    lines.append(f"{MAGENTA}{BOLD}║{RESET}{controls}")
    lines.append(f"{MAGENTA}{BOLD}╚{'═' * inner}╝{RESET}")
    lines.append(f" {GRAY}▼ Поток проверок (занятые / неправильные летят вниз):{RESET}")

    # Calculate how many feed lines fit on screen
    max_feed_lines = max(5, rows - len(lines) - 1)
    visible_feed = list(feed)[-max_feed_lines:]
    for entry in visible_feed:
        lines.append(f"   {entry}")

    # Fill remaining lines so old text is cleanly wiped
    while len(lines) < rows - 1:
        lines.append("")

    # Render without flicker: move cursor home + clear each line to end
    frame = "\x1b[H" + "\n".join(line + "\x1b[K" for line in lines)
    sys.stdout.write(frame)
    sys.stdout.flush()


def poll_key():
    if os.name == "nt" and msvcrt.kbhit():
        ch = msvcrt.getch()
        try:
            return ch.decode("utf-8", errors="ignore").lower()
        except Exception:
            return ""
    return ""


def sleep_with_keys(seconds: float):
    """Sleep in small chunks so keyboard presses respond immediately."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        key = poll_key()
        if key in ("p", "m", "q"):
            return key
        time.sleep(0.05)
    return ""


def run_checker(length: int, charset_name: str, charset: str, delay: float):
    seen = set()
    available_list = []
    feed = deque(maxlen=200)
    checked = 0
    taken_count = 0
    invalid_count = 0
    paused = False
    status_text = f"{GREEN}Поиск запущен...{RESET}"

    clear_screen()
    hide_cursor()

    try:
        while True:
            key = poll_key()
            if key == "q":
                return "quit"
            if key == "m":
                return "menu"
            if key == "p":
                paused = not paused
                status_text = (
                    f"{YELLOW}Пауза (нажми P чтобы продолжить){RESET}"
                    if paused
                    else f"{GREEN}Поиск...{RESET}"
                )

            if paused:
                render_ui(
                    length, charset_name, delay, status_text,
                    checked, taken_count, invalid_count,
                    available_list, feed,
                )
                k = sleep_with_keys(0.2)
                if k == "p":
                    paused = False
                    status_text = f"{GREEN}Поиск...{RESET}"
                elif k == "m":
                    return "menu"
                elif k == "q":
                    return "quit"
                continue

            username = generate_username(length, charset, seen)
            status_text = f"{CYAN}Проверяю:{RESET} {WHITE}{BOLD}{username}{RESET}"
            render_ui(
                length, charset_name, delay, status_text,
                checked, taken_count, invalid_count,
                available_list, feed,
            )

            result, detail = check_username(username)
            now = datetime.now().strftime("%H:%M:%S")

            if result == "available":
                checked += 1
                available_list.append(username)
                save_available(username)
                feed.append(
                    f"{GRAY}{now}{RESET}  {GREEN}{BOLD}[+] {username:<20} СВОБОДЕН!{RESET}"
                )
                status_text = f"{GREEN}{BOLD}НАЙДЕН СВОБОДНЫЙ: {username}!{RESET}"
                sys.stdout.write("\a")  # subtle beep on match
            elif result == "taken":
                checked += 1
                taken_count += 1
                feed.append(
                    f"{GRAY}{now}{RESET}  {RED}[-] {username:<20} занят{RESET}"
                )
                status_text = f"{GREEN}Поиск...{RESET}"
            elif result == "invalid":
                checked += 1
                invalid_count += 1
                feed.append(
                    f"{GRAY}{now}{RESET}  {GRAY}[!] {username:<20} неправильный ({detail}){RESET}"
                )
                status_text = f"{GREEN}Поиск...{RESET}"
            elif result == "ratelimit":
                wait_sec = max(1.0, float(detail)) + 0.5
                delay = min(3.0, round(delay + 0.2, 2))
                feed.append(
                    f"{GRAY}{now}{RESET}  {YELLOW}[~] Лимит Discord — ждём {wait_sec:.1f}с (пауза -> {delay:.1f}с){RESET}"
                )
                # Countdown smoothly
                remaining = wait_sec
                while remaining > 0:
                    status_text = f"{YELLOW}Лимит Discord — пауза {remaining:.1f}с...{RESET}"
                    render_ui(
                        length, charset_name, delay, status_text,
                        checked, taken_count, invalid_count,
                        available_list, feed,
                    )
                    step = min(0.2, remaining)
                    k = sleep_with_keys(step)
                    if k == "q":
                        return "quit"
                    if k == "m":
                        return "menu"
                    if k == "p":
                        paused = True
                        status_text = f"{YELLOW}Пауза (нажми P чтобы продолжить){RESET}"
                        break
                    remaining -= step
                continue
            elif result == "captcha":
                paused = True
                feed.append(f"{GRAY}{now}{RESET}  {YELLOW}[!] {detail}{RESET}")
                status_text = f"{YELLOW}{detail} (нажми P позже){RESET}"
            else:
                feed.append(
                    f"{GRAY}{now}{RESET}  {YELLOW}[?] {username:<20} ошибка: {detail}{RESET}"
                )
                status_text = f"{YELLOW}Ошибка сети: {detail}{RESET}"

            render_ui(
                length, charset_name, delay, status_text,
                checked, taken_count, invalid_count,
                available_list, feed,
            )

            if delay > 0:
                k = sleep_with_keys(delay)
            else:
                k = poll_key()
            if k == "q":
                return "quit"
            if k == "m":
                return "menu"
            if k == "p":
                paused = True
                status_text = f"{YELLOW}Пауза (нажми P чтобы продолжить){RESET}"
    finally:
        show_cursor()


def main():
    setup_console()
    try:
        while True:
            length, charset_name, charset, delay = menu_screen()
            action = run_checker(length, charset_name, charset, delay)
            if action == "quit":
                break
    except KeyboardInterrupt:
        pass
    finally:
        show_cursor()
        clear_screen()
        print(f"{CYAN}Готово! Найденные юзернеймы (если были) сохранены в:{RESET}")
        print(f"  {WHITE}{SAVE_FILE}{RESET}")


if __name__ == "__main__":
    main()
