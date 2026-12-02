"""
Браузерный шахматный бот (Selenium + python-chess).

Как работает:
1. Открывает сайт (lichess.org или chess.com) в Chrome.
2. Ты вручную начинаешь партию (логинишься, выбираешь соперника).
3. Скрипт читает список ходов со страницы, восстанавливает позицию,
   считает лучший ход минимаксом и кликает по доске мышкой.

⚠️ ВНИМАНИЕ: использование ботов нарушает правила chess.com и рейтинговых
игр lichess и ведёт к бану. Используй только в дружеских/тестовых партиях.

Запуск: python bot.py
"""

import time
import random
import chess
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.common.exceptions import WebDriverException, StaleElementReferenceException

from engine import best_move, close_engine

DEPTH = 3          # глубина минимакса (только если нет Stockfish)
POLL_INTERVAL = 1.0  # как часто проверять страницу, секунд

# Задержка перед ходом (секунды). Для пули — 0, ходим мгновенно
DELAY_MIN = 0.0
DELAY_MAX = 0.0

# Селекторы списка ходов на странице
MOVE_SELECTORS = [
    "i5d",                        # lichess (тег со всей нотацией)
    "l4x kwdb",                   # lichess (альтернативная вёрстка)
    "rm6 kwdb",                   # lichess (старая вёрстка)
    "wc-simple-move-list .node",  # chess.com
    ".move-text-component",       # chess.com (альтернатива)
]


def read_san_moves(driver) -> list[str]:
    """Читает SAN-нотацию всех сделанных ходов со страницы."""
    for selector in MOVE_SELECTORS:
        elements = driver.find_elements(By.CSS_SELECTOR, selector)
        if not elements:
            continue
        text = " ".join(el.text for el in elements)
        # убираем номера ходов ("1", "1.", "12...") — остаются только SAN
        moves = [t for t in text.split()
                 if t and not t.rstrip(".").isdigit()]
        if moves:
            return moves
    return []


def build_board(san_moves: list[str]) -> chess.Board | None:
    board = chess.Board()
    try:
        for san in san_moves:
            board.push_san(san)
        return board
    except ValueError:
        return None  # список ходов изменился прямо во время чтения


def find_board_element(driver):
    for selector in ("cg-board", "chess-board", "wc-chess-board"):
        els = driver.find_elements(By.CSS_SELECTOR, selector)
        if els:
            return els[0]
    return None


def is_flipped(driver) -> bool:
    """True, если доска повёрнута (играем чёрными)."""
    for selector in (".orientation-black", ".flipped"):
        if driver.find_elements(By.CSS_SELECTOR, selector):
            return True
    return False


def click_move(driver, move: chess.Move, flipped: bool):
    """Кликает мышкой откуда-куда по координатам ОКНА.
    Координаты доски получаем через JS, поэтому перерисовка
    элемента сайтом нам не мешает."""
    for square in (move.from_square, move.to_square):
        rect = driver.execute_script("""
            const b = document.querySelector('cg-board')
                   || document.querySelector('chess-board')
                   || document.querySelector('wc-chess-board');
            if (!b) return null;
            b.scrollIntoView({block: 'center'});
            const r = b.getBoundingClientRect();
            return [r.left, r.top, r.width, r.height];
        """)
        if rect is None:
            raise WebDriverException("доска не найдена на странице")
        left, top, w, h = rect
        s = w / 8

        file, rank = chess.square_file(square), chess.square_rank(square)
        if flipped:
            file, rank = 7 - file, 7 - rank
        x = int(left + (file + 0.5) * s)
        y = int(top + (7 - rank + 0.5) * s)

        # клик по координатам viewport, без привязки к элементу
        actions = ActionBuilder(driver)
        actions.pointer_action.move_to_location(x, y).click()
        actions.perform()
        time.sleep(0.3)

    # Превращение пешки: пытаемся нажать на ферзя в диалоге выбора
    if move.promotion:
        time.sleep(0.4)
        for sel in ("div.promotion square.queen", ".promotion-piece.queen"):
            els = driver.find_elements(By.CSS_SELECTOR, sel)
            if els:
                els[0].click()
                break


def main():
    print("Запускаю Firefox...")
    driver = webdriver.Firefox()
    driver.maximize_window()

    site = input("Сайт (1 = lichess.org, 2 = chess.com): ").strip()
    driver.get("https://lichess.org" if site != "2" else "https://www.chess.com")

    color = input("За кого играет бот? (w = белые, b = чёрные): ").strip().lower()
    bot_color = chess.BLACK if color == "b" else chess.WHITE

    print("\nНачни партию в браузере. Бот подхватит игру автоматически.")
    print("Ctrl+C — остановить бота.\n")

    last_move_count = -1
    try:
        while True:
            time.sleep(POLL_INTERVAL)
            try:
                board_el = find_board_element(driver)
                if board_el is None:
                    continue

                san_moves = read_san_moves(driver)
                board = build_board(san_moves)
                if board is None or board.is_game_over():
                    continue

                # Наш ход? (и появился ли новый ход соперника / старт партии)
                if board.turn != bot_color or len(san_moves) == last_move_count:
                    continue

                move = best_move(board, DEPTH)
                if move is None:
                    continue
                print(f"Ход бота: {board.san(move)} ({move.uci()})")
                # пауза как у человека, затем ход
                time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
                click_move(driver, move, is_flipped(driver))
                last_move_count = len(san_moves) + 1
            except WebDriverException as e:
                # временные сбои страницы (элемент перерисовался и т.п.) — ждём дальше
                print(f"Пропускаю итерацию: {type(e).__name__}")
                time.sleep(1)
    except KeyboardInterrupt:
        print("\nБот остановлен.")
    finally:
        close_engine()
        driver.quit()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        print(tb)
        with open("bot_error.log", "w", encoding="utf-8") as f:
            f.write(tb)
        print("Ошибка сохранена в bot_error.log")
        input("Нажми Enter, чтобы закрыть...")
