import csv
import logging
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)


BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.env"
CSV_PATH = BASE_DIR / "NAN_5G-P2_QuyHoachVatLy.csv"
RESULTS_PER_PAGE = 8
MAX_SEARCH_SESSIONS = 500
TELEGRAM_MESSAGE_LIMIT = 4000

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def load_config(path: Path) -> tuple[str, int]:
    """Load BOT_TOKEN and GROUP_ID from a simple KEY=VALUE config file."""
    if not path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy {path}. Hãy tạo file config.env theo README.md."
        )

    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Dòng {line_number} trong config.env không hợp lệ.")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value

    token = values.get("BOT_TOKEN", "")
    group_id = values.get("GROUP_ID", "")
    if not token or not group_id:
        raise ValueError("config.env cần có cả BOT_TOKEN và GROUP_ID.")
    if token == "PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE":
        raise ValueError("Hãy thay BOT_TOKEN mẫu trong config.env bằng token thật.")
    try:
        parsed_group_id = int(group_id)
    except ValueError as error:
        raise ValueError("GROUP_ID trong config.env phải là số nguyên.") from error
    return token, parsed_group_id


def load_projects(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file dữ liệu: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        fieldnames = reader.fieldnames
        if not fieldnames or "Sitename" not in fieldnames or "Sitecode" not in fieldnames:
            raise ValueError("CSV phải có đủ hai cột Sitename và Sitecode.")
        if len(fieldnames) != len(set(fieldnames)):
            raise ValueError("CSV có tên cột bị lặp.")
        detail_columns = fieldnames[fieldnames.index("Sitename") :]
        projects = []
        for row in reader:
            if None in row:
                raise ValueError(
                    f"Dòng {reader.line_num} trong CSV có nhiều giá trị hơn số cột."
                )
            if not (row.get("Sitename") or "").strip() or not (
                row.get("Sitecode") or ""
            ).strip():
                raise ValueError(
                    f"Dòng {reader.line_num} trong CSV thiếu Sitename hoặc Sitecode."
                )
            projects.append(
                {column: (row.get(column) or "") for column in fieldnames}
            )
    return detail_columns, projects


def find_matches(projects: list[dict[str, str]], query: str) -> list[int]:
    normalized_query = query.casefold()
    return [
        index
        for index, project in enumerate(projects)
        if normalized_query in project["Sitename"].casefold()
        or normalized_query in project["Sitecode"].casefold()
    ]


def build_results_keyboard(
    matches: list[int],
    projects: list[dict[str, str]],
    page: int,
) -> InlineKeyboardMarkup:
    start = page * RESULTS_PER_PAGE
    page_matches = matches[start : start + RESULTS_PER_PAGE]
    keyboard = [
        [
            InlineKeyboardButton(
                f'{projects[index]["Sitename"]} · {projects[index]["Sitecode"]}',
                callback_data=f"r:{index}",
            )
        ]
        for index in page_matches
    ]

    page_count = (len(matches) + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE
    navigation = []
    if page > 0:
        navigation.append(
            InlineKeyboardButton("‹ Trước", callback_data=f"p:{page - 1}")
        )
    if page + 1 < page_count:
        navigation.append(
            InlineKeyboardButton("Sau ›", callback_data=f"p:{page + 1}")
        )
    if navigation:
        keyboard.append(navigation)
    return InlineKeyboardMarkup(keyboard)


def format_project(project: dict[str, str], columns: list[str]) -> str:
    return "\n".join(
        f"{column}: {project[column] if project[column] else '—'}"
        for column in columns
    )


def split_message(text: str) -> list[str]:
    """Split long project details without dropping any field text."""
    chunks: list[str] = []
    current = ""
    for line in text.splitlines():
        pieces = [
            line[index : index + TELEGRAM_MESSAGE_LIMIT]
            for index in range(0, len(line), TELEGRAM_MESSAGE_LIMIT)
        ] or [""]
        for piece in pieces:
            if current and len(current) + len(piece) + 1 > TELEGRAM_MESSAGE_LIMIT:
                chunks.append(current)
                current = piece
            else:
                current = f"{current}\n{piece}" if current else piece
    if current:
        chunks.append(current)
    return chunks


async def search_projects(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    message = update.effective_message
    chat = update.effective_chat
    if message is None or chat is None:
        return
    if chat.id != context.application.bot_data["group_id"]:
        await message.reply_text("Bot chỉ hỗ trợ tra cứu trong group đã cấu hình.")
        return

    query = " ".join(context.args).strip()
    if not query:
        await message.reply_text("Cách dùng: /tt <Sitename hoặc Sitecode>")
        return

    projects = context.application.bot_data["projects"]
    matches = find_matches(projects, query)
    if not matches:
        await message.reply_text(f"Không tìm thấy trạm phù hợp với: {query}")
        return

    page_count = (len(matches) + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE
    result_message = await message.reply_text(
        f"Tìm thấy {len(matches)} trạm cho “{query}” (trang 1/{page_count}). "
        "Chọn một trạm để xem thông tin:",
        reply_markup=build_results_keyboard(matches, projects, page=0),
    )
    sessions = context.application.bot_data["search_sessions"]
    sessions[(chat.id, result_message.message_id)] = matches
    while len(sessions) > MAX_SEARCH_SESSIONS:
        del sessions[next(iter(sessions))]


async def handle_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if query is None or query.message is None:
        return
    if query.message.chat.id != context.application.bot_data["group_id"]:
        await query.answer("Không được phép tra cứu ở group này.", show_alert=True)
        return

    sessions = context.application.bot_data["search_sessions"]
    session_key = (query.message.chat.id, query.message.message_id)
    matches = sessions.get(session_key)
    if matches is None:
        await query.answer("Danh sách đã hết hạn. Hãy tìm lại bằng /tt.", show_alert=True)
        return

    projects = context.application.bot_data["projects"]
    columns = context.application.bot_data["detail_columns"]
    action, _, value = (query.data or "").partition(":")
    if action == "p":
        try:
            page = int(value)
        except ValueError:
            await query.answer("Trang không hợp lệ.", show_alert=True)
            return
        page_count = (len(matches) + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE
        if page < 0 or page >= page_count:
            await query.answer("Trang không hợp lệ.", show_alert=True)
            return
        await query.answer()
        await query.edit_message_text(
            f"Tìm thấy {len(matches)} trạm (trang {page + 1}/{page_count}). "
            "Chọn một trạm để xem thông tin:",
            reply_markup=build_results_keyboard(matches, projects, page),
        )
        return

    if action == "r":
        try:
            project_index = int(value)
        except ValueError:
            await query.answer("Trạm không hợp lệ.", show_alert=True)
            return
        if project_index not in matches:
            await query.answer("Trạm không thuộc danh sách tìm kiếm này.", show_alert=True)
            return
        await query.answer()
        for chunk in split_message(format_project(projects[project_index], columns)):
            await query.message.reply_text(chunk)
        return

    await query.answer("Thao tác không hợp lệ.", show_alert=True)


async def handle_error(
    update: object, context: ContextTypes.DEFAULT_TYPE
) -> None:
    error = context.error
    if error is None:
        logger.error("Gặp lỗi không xác định khi xử lý update: %r", update)
        return
    logger.error(
        "Gặp lỗi khi xử lý update %r",
        update,
        exc_info=(type(error), error, error.__traceback__),
    )


def main() -> None:
    token, group_id = load_config(CONFIG_PATH)
    detail_columns, projects = load_projects(CSV_PATH)
    if not projects:
        raise ValueError(f"File dữ liệu không có trạm nào: {CSV_PATH}")

    application = Application.builder().token(token).build()
    application.bot_data["group_id"] = group_id
    application.bot_data["detail_columns"] = detail_columns
    application.bot_data["projects"] = projects
    application.bot_data["search_sessions"] = {}
    application.add_handler(CommandHandler("tt", search_projects))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_error_handler(handle_error)
    logger.info("Bot sẵn sàng; đã nạp %d dự án.", len(projects))
    application.run_polling(bootstrap_retries=3)


if __name__ == "__main__":
    main()
