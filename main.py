from urllib.parse import quote
from pyscript import document, when, fetch
import copy

# =========================
# 画面の取得
# =========================
canvas = document.getElementById("game_canvas")
ctx = canvas.getContext("2d")

# 完成図用Canvas
answer_canvas = document.getElementById(
    "answer_canvas"
)

answer_ctx = answer_canvas.getContext("2d")


# =========================
# 碁盤の設定
# =========================
COLS = 4
ROWS = 4
CELL = 100

WIDTH = COLS * CELL
HEIGHT = ROWS * CELL

# =========================
# ゲームデータ
# =========================
board = []
pieces = []
answer_board = []

grid_visible = True
grid_color = "#000000"
grid_width = 1

image_cache = {}

# 選択中のピース
selected_piece = None

game_over = False

initial_pieces = []

# =========================
# ヒント設定
# =========================
hint_level = 0

hint_piece = None

hint_cell = None


# =========================
# 画像読み込み
# =========================
async def load_image(path):
    
    if path in image_cache:
        return image_cache[path]

    img = document.createElement("img")

    img.src = quote(path, safe="/")

    try:

        await img.decode()

        image_cache[path] = img

        return img

    except Exception:

        print("画像が見つかりません:", path)

        return None


# =========================
# 碁盤の描画
# =========================
def draw_board():

    ctx.fillStyle = "#505050"

    ctx.fillRect(0, 0, WIDTH, HEIGHT)

    if board:

        for y in range(ROWS):

            for x in range(COLS):

                tile = board[y][x]

                if tile and tile.get("image_name"):

                    folder = tile.get("folder", "")
                    name = tile["image_name"]

                    path = f"images/{folder}/{name}"

                    img = image_cache.get(path)

                    if img is not None:

                        ctx.drawImage(
                            img,
                            x * CELL,
                            y * CELL,
                            CELL,
                            CELL
                        )


# =========================
# ピースの描画
# =========================
def draw_pieces():

    for p in pieces:

        folder = p["folder"]
        name = p["image_name"]

        path = f"player/{folder}/{name}"

        img = image_cache.get(path)

        if img is not None:

            x = p["x"] * CELL
            y = p["y"] * CELL

            ctx.drawImage(
                img,
                x, y,
                CELL, CELL
            )


# =========================
# 格子線の描画
# =========================
def draw_grid():

    if not grid_visible:
        return

    ctx.strokeStyle = grid_color
    ctx.lineWidth = grid_width

    for y in range(ROWS):

        for x in range(COLS):

            ctx.strokeRect(
                x * CELL,
                y * CELL,
                CELL,
                CELL
            )

# =========================
# 画面更新
# =========================
def draw_game():

    draw_board()
    draw_pieces()
    draw_grid()
    draw_hint_piece()
    draw_selected_piece()

# =========================
# 正解判定
# =========================
def check_win():

    if not answer_board:
        return False

    for y in range(ROWS):

        for x in range(COLS):

            answer = answer_board[y][x]

            piece = get_piece_at(x, y)

            # 正解が空きマスの場合
            if answer is None:

                if piece is not None:
                    return False

                continue

            # ピースが存在しない
            if piece is None:
                return False

            # フォルダ名の比較
            if piece["folder"] != answer["folder"]:
                return False

            # 画像ファイル名の比較
            if piece["image_name"] != answer["image_name"]:
                return False

            # 回転角度の確認
            if piece.get("angle", 0) % 360 != 0:
                return False

    return True

# =========================
# クリアポップアップ表示
# =========================
def show_win_popup():

    document.getElementById(
        "win_popup"
    ).showModal()


# =========================
# クリアポップアップを閉じる
# =========================
@when("click", "#win_close_button")
def close_win_popup(event):

    document.getElementById(
        "win_popup"
    ).close()



# =========================
# 碁盤クリック・タップ処理
# =========================
@when("click", "#game_canvas")
def handle_click(event):

    global selected_piece
    global game_over

    if game_over:
        return

    rect = canvas.getBoundingClientRect()

    if rect.width <= 0 or rect.height <= 0:
        return

    # スマートフォンの表示倍率にも対応
    mx = event.offsetX * canvas.width / rect.width
    my = event.offsetY * canvas.height / rect.height

    gx = int(mx // CELL)
    gy = int(my // CELL)

    # 盤面範囲の確認
    if not (0 <= gx < COLS and 0 <= gy < ROWS):
        return

    target = get_piece_at(gx, gy)

    message = document.getElementById(
        "game_message"
    )

    # =========================
    # 1回目：ピース選択
    # =========================
    if selected_piece is None:

        if target is not None:

            selected_piece = target

            message.textContent = "交換先を選択してください"

    # =========================
    # 同じピースなら選択解除
    # =========================
    elif target is selected_piece:

        selected_piece = None

        message.textContent = "選択を解除しました"

    # =========================
    # 2回目：交換・移動
    # =========================
    else:

        old_x = selected_piece["x"]
        old_y = selected_piece["y"]

        # 相手のピースがある場合
        if target is not None:

            target["x"] = old_x
            target["y"] = old_y

        # 選択したピースを移動
        selected_piece["x"] = gx
        selected_piece["y"] = gy

        selected_piece = None

        message.textContent = "次のピースを選択してください"

        # 正解判定
        if check_win():

            game_over = True

            message.textContent = "クリア！"

    draw_game()

    if game_over:

        show_win_popup()



# =========================
# 問題読込
# =========================
@when("click", "#load_button")
async def load_map(event):
    global selected_piece
    global COLS, ROWS, CELL
    global WIDTH, HEIGHT
    global board, pieces, answer_board
    global grid_visible, grid_color, grid_width
    global game_over
    global initial_pieces
    global hint_level, hint_piece, hint_cell

    message = document.getElementById(
        "game_message"
    )

    filename = document.getElementById(
        "map_select"
    ).value

    if not filename:

        message.textContent = "問題を選択してください"

        return

    try:

        response = await fetch(
            "maps/" + quote(filename, safe=""),
            cache="no-store"
        )

        if not response.ok:

            raise Exception("問題が見つかりません")

        data = await response.json()

        COLS = data["cols"]
        ROWS = data["rows"]
        CELL = data["cell"]

        board = data["board"]
        pieces = data["pieces"]

        selected_piece = None
        game_over = False
        initial_pieces = copy.deepcopy(pieces)        

        selected_piece = None 

        answer_board = data["answer_board"]

        grid_visible = data.get("grid_visible", True)

        r, g, b = data.get("grid_color", [0, 0, 0])

        grid_color = f"rgb({r},{g},{b})"

        grid_width = data.get("grid_width", 1)

        # 碁盤サイズ変更
        WIDTH = COLS * CELL
        HEIGHT = ROWS * CELL

        canvas.width = WIDTH
        canvas.height = HEIGHT

        # タイル画像読み込み
        for row in board:

            for tile in row:

                if tile and tile.get("image_name"):

                    folder = tile.get("folder", "")
                    name = tile["image_name"]

                    await load_image(
                        f"images/{folder}/{name}"
                    )

        # ピース画像読み込み
        for p in pieces:

            folder = p["folder"]
            name = p["image_name"]

            await load_image(
                f"player/{folder}/{name}"
            )

        # 完成図の画像読み込み
        for row in answer_board:

            for p in row:

                if p:

                    folder = p["folder"]
                    name = p["image_name"]

                    await load_image(
                        f"player/{folder}/{name}"
                    )

        # 問題読込時は完成図を隠す
        document.getElementById(
            "answer_area"
        ).hidden = True

        hint_level = 0
        hint_piece = None
        hint_cell = None

        document.getElementById(
            "hint_select"
        ).value = "0"

        draw_game()

        message.textContent = "問題読込完了"

    except Exception as e:

        message.textContent = f"読込エラー：{e}"


# =========================
# 問題一覧の読み込み
# =========================
async def load_map_list():

    response = await fetch(
        "maps/map_list.json",
        cache="no-store"
    )

    if not response.ok:

        document.getElementById(
            "game_message"
        ).textContent = "問題一覧が見つかりません"

        return

    files = await response.json()

    select = document.getElementById(
        "map_select"
    )

    select.textContent = ""

    for filename in files:

        option = document.createElement("option")

        option.value = filename

        option.textContent = filename.removesuffix(
            ".json"
        )

        select.appendChild(option)

# =========================
# 指定座標のピース取得
# =========================
def get_piece_at(x, y):

    for p in pieces:

        if p["x"] == x and p["y"] == y:

            return p

    return None

# =========================
# 選択中のピースの表示
# =========================
def draw_selected_piece():

    if selected_piece is None:
        return

    x = selected_piece["x"] * CELL
    y = selected_piece["y"] * CELL

    ctx.strokeStyle = "#ffff00"
    ctx.lineWidth = 5

    ctx.strokeRect(
        x + 3,
        y + 3,
        CELL - 6,
        CELL - 6
    )
# =========================
# リスタート
# =========================
@when("click", "#reset_button")
def restart_game(event):
    global hint_piece, hint_cell
    global pieces
    global selected_piece
    global game_over

    if not initial_pieces:
        return

    pieces = copy.deepcopy(initial_pieces)

    hint_piece = None
    hint_cell = None

    if hint_level >= 1:
        draw_answer_board()    

    selected_piece = None

    game_over = False

    document.getElementById(
        "game_message"
    ).textContent = "最初からスタート"

    draw_game()

# =========================
# 完成図の描画
# =========================
def draw_answer_board():

    if not answer_board:
        return

    answer_canvas.width = COLS * CELL
    answer_canvas.height = ROWS * CELL

    answer_ctx.fillStyle = "#505050"

    answer_ctx.fillRect(
        0, 0,
        answer_canvas.width,
        answer_canvas.height
    )

    for y in range(ROWS):

        for x in range(COLS):

            p = answer_board[y][x]

            if p:

                folder = p["folder"]
                name = p["image_name"]

                path = f"player/{folder}/{name}"

                img = image_cache.get(path)

                if img is not None:

                    answer_ctx.drawImage(
                        img,
                        x * CELL,
                        y * CELL,
                        CELL,
                        CELL
                    )

    # ヒントで選択した完成図のピース
    if hint_level == 2 and hint_cell is not None:

        gx, gy = hint_cell

        answer_ctx.strokeStyle = "#00ff00"
        answer_ctx.lineWidth = 8

        answer_ctx.strokeRect(
            gx * CELL + 4,
            gy * CELL + 4,
            CELL - 8,
            CELL - 8
        )



# =========================
# ヒント切り替え
# =========================
@when("change", "#hint_select")
def change_hint(event):

    global hint_level
    global hint_piece
    global hint_cell

    hint_level = int(event.target.value)

    hint_piece = None
    hint_cell = None

    area = document.getElementById("answer_area")

    if hint_level == 0:

        area.hidden = True

    elif answer_board:

        draw_answer_board()

        area.hidden = False

    draw_game()


# =========================
# ヒントピースの強調表示
# =========================
def draw_hint_piece():

    if hint_level != 2:
        return

    if hint_piece is None:
        return

    x = hint_piece["x"] * CELL
    y = hint_piece["y"] * CELL

    ctx.strokeStyle = "#00ff00"
    ctx.lineWidth = 6

    ctx.strokeRect(
        x + 5,
        y + 5,
        CELL - 10,
        CELL - 10
    )

# =========================
# ゲーム開始
# =========================
canvas.width = WIDTH
canvas.height = HEIGHT

draw_game()

await load_map_list()