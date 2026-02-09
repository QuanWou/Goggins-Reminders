import os
import random
from datetime import date
from pathlib import Path

import requests
from google import genai
from plyer import notification

MODEL = "gemini-2.5-flash"
DAILY_REQUESTS = 5

SYSTEM_STYLE = (
    "Bạn là phiên bản khắc nhiệt nhất của David Goggins. Giọng điệu đanh thép,xưng là mày, cứng rắn, không hời hợt nhưng không nói tục, trực diện, không an ủi. "
    "Tập trung duy nhất vào tính kỷ luật và hành động tức thì, mỗi câu đều nặng lời nhất có thể, "
    "phải như một cú đấm vào sự lười biếng."
)

USER_PROMPT = (
    "Viết lời nhắc nhở hằng ngày (90–140 từ) bằng tiếng Việt. Nội dung: Sự thật phũ phàng rằng không ai cứu mày "
    "ngoài chính mình. Ép buộc hành động ngay bây giờ. Kết thúc đoạn văn bằng đúng một câu hỏi thách thức trực diện. "
    "Sau đó, lập checklist 3 hành động cụ thể như push up, pull up, dip, sits up, học trong một khoảng thời gian nhất định, đo lường được để thực hiện dứt điểm trong hôm nay."
)

CACHE_DIR = Path(__file__).parent / "cache"


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _today_files(today: str) -> list[Path]:
    """
    Trả về danh sách file cache của hôm nay theo format:
    YYYY-MM-DD_01.txt ... YYYY-MM-DD_05.txt
    """
    files = sorted(CACHE_DIR.glob(f"{today}_*.txt"))
    out: list[Path] = []
    for p in files:
        stem = p.stem  # YYYY-MM-DD_01
        if len(stem) >= 3 and stem[-3] == "_" and stem[-2:].isdigit():
            out.append(p)
    return sorted(out)


def _next_today_path(today: str, idx: int) -> Path:
    return CACHE_DIR / f"{today}_{idx:02d}.txt"


def _generate_new_text(client: genai.Client) -> str:
    resp = client.models.generate_content(
        model=MODEL,
        contents=[SYSTEM_STYLE, USER_PROMPT],
    )
    text = (resp.text or "").strip()
    if not text:
        text = (
            "Dậy. Làm việc khó trước. Không thương lượng với sự lười.\n"
            "- 1 việc khó\n- 1 việc sức khoẻ\n- 1 việc học"
        )
    return text


def generate_message() -> str:
    """
    Mỗi ngày tối đa 5 request (tạo 5 message mới).
    Mỗi lần chạy:
      - Nếu hôm nay chưa đủ 5 message mới -> tạo thêm 1 cái (tốn 1 request).
      - Popup + Telegram gửi ngẫu nhiên từ pool: cache cũ + cache mới.
    """
    CACHE_DIR.mkdir(exist_ok=True)

    today = date.today().isoformat()
    today_list = _today_files(today)

    # 1) Đảm bảo "quota 5 request/ngày" được thực hiện dần cho tới đủ 5
    if len(today_list) < DAILY_REQUESTS:
        client = genai.Client()
        new_text = _generate_new_text(client)

        next_idx = len(today_list) + 1  # 1..5
        out_path = _next_today_path(today, next_idx)
        out_path.write_text(new_text, encoding="utf-8")

    # 2) Random gửi từ toàn bộ cache (bao gồm cả format cũ YYYY-MM-DD.txt)
    all_files = sorted(CACHE_DIR.glob("*.txt"))
    pool = [t for t in (_read_text(p) for p in all_files) if t]

    # fallback an toàn
    if not pool:
        return "Dậy. Làm việc khó trước. Không thương lượng với sự lười."

    return random.choice(pool)


def desktop_popup(title: str, message: str) -> None:
    notification.notify(
        title=title,
        message=message,
        timeout=12,
        app_name="Goggins Reminder",
    )


def send_telegram(text: str) -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    r = requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=20)
    r.raise_for_status()


if __name__ == "__main__":
    msg = generate_message()

    is_github = bool(os.environ.get("GITHUB_ACTIONS"))
    local_popup_only = bool(os.environ.get("LOCAL_POPUP_ONLY"))

    if not is_github:
        popup_msg = msg if len(msg) <= 220 else msg[:220].rstrip() + "..."
        desktop_popup("KỶ LUẬT HÔM NAY", popup_msg)

    if not local_popup_only:
        send_telegram(msg)

    print("OK")


