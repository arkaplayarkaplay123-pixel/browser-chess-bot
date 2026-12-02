import time
from selenium import webdriver
import bot

d = webdriver.Firefox()
d.get("https://lichess.org/tv")
time.sleep(12)

moves = bot.read_san_moves(d)
print("moves:", len(moves), moves[:8], "...")
board = bot.build_board(moves)
print("board ok:", board is not None)
if board:
    print("turn:", "white" if board.turn else "black")
    print(board)
    mv = bot.best_move(board, 2)
    print("engine would play:", board.san(mv), mv.uci())
d.quit()
