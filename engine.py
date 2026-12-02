"""Движок: Stockfish (сильнейший, ~3600 Elo), запасной вариант — минимакс."""

import os
import chess
import chess.engine

# ---- Настройки силы ----
SKILL_LEVEL = 20      # 0-20. 20 = максимум (гроссмейстер+)
TIME_LIMIT = 0.1      # секунд на ход (для пули хватит, Stockfish молниеносен)

_STOCKFISH_PATH = os.path.join(
    os.path.dirname(__file__),
    "stockfish", "stockfish", "stockfish-windows-x86-64-universal.exe",
)

_engine = None


def _get_engine():
    """Ленивый запуск Stockfish (один процесс на всю партию)."""
    global _engine
    if _engine is None and os.path.exists(_STOCKFISH_PATH):
        _engine = chess.engine.SimpleEngine.popen_uci(_STOCKFISH_PATH)
        _engine.configure({"Skill Level": SKILL_LEVEL})
    return _engine


def best_move(board: chess.Board, depth: int = 3) -> chess.Move | None:
    engine = _get_engine()
    if engine is not None:
        result = engine.play(board, chess.engine.Limit(time=TIME_LIMIT))
        return result.move
    return _minimax_best_move(board, depth)


def close_engine():
    global _engine
    if _engine is not None:
        _engine.quit()
        _engine = None


# ---- Запасной движок: минимакс (используется, если Stockfish не найден) ----
PIECE_VALUES = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0,
}
CENTER_SQUARES = [chess.D4, chess.E4, chess.D5, chess.E5]


def evaluate(board: chess.Board) -> int:
    if board.is_checkmate():
        return -100000 if board.turn == chess.WHITE else 100000
    if board.is_stalemate() or board.is_insufficient_material():
        return 0
    score = 0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUES[piece.piece_type]
        if square in CENTER_SQUARES and piece.piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP):
            value += 20
        score += value if piece.color == chess.WHITE else -value
    return score


def _minimax(board, depth, alpha, beta, maximizing):
    if depth == 0 or board.is_game_over():
        return evaluate(board)
    best = -float("inf") if maximizing else float("inf")
    for move in board.legal_moves:
        board.push(move)
        score = _minimax(board, depth - 1, alpha, beta, not maximizing)
        board.pop()
        if maximizing:
            best = max(best, score)
            alpha = max(alpha, best)
        else:
            best = min(best, score)
            beta = min(beta, best)
        if beta <= alpha:
            break
    return best


def _minimax_best_move(board: chess.Board, depth: int) -> chess.Move | None:
    maximizing = board.turn == chess.WHITE
    chosen, chosen_score = None, (-float("inf") if maximizing else float("inf"))
    for move in board.legal_moves:
        board.push(move)
        score = _minimax(board, depth - 1, -float("inf"), float("inf"), not maximizing)
        board.pop()
        if (maximizing and score > chosen_score) or (not maximizing and score < chosen_score):
            chosen, chosen_score = move, score
    return chosen
