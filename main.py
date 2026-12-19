from urllib.parse import quote
from pyscript import document, when, fetch
import math
import copy

# =========================
# 画面の取得
# =========================
canvas = document.getElementById("game_canvas")
ctx = canvas.getContext("2d")

# =========================
# ゲーム用画像
# =========================
tile_image = document.getElementById("tile_image")

ally_image = document.getElementById("ally_image")

enemy_image = document.getElementById("enemy_image")


# =========================
# 碁盤の設定
# =========================
COLS = 9
ROWS = 9
CELL = 50

WIDTH = COLS * CELL
HEIGHT = ROWS * CELL

# =========================
# ゲームデータ
# =========================
pieces = []
initial_pieces = []
board = []

# 画像キャッシュ
image_cache = {}

current_turn = "ally"

RENMOKU = 5
game_over = False
winner = None

# プレイヤー別の見本駒
piece_templates = {
    "ally": None,
    "enemy": None
}

player_hand = [None] * 20
enemy_hand = [None] * 20

# 選択中の持ち駒番号
selected_hand_index = None

# リスタート用の持ち駒データ
initial_player_hand = [None] * 20
initial_enemy_hand = [None] * 20

selected_board_piece = None

# =========================
# 画像読み込み
# =========================
async def load_image(path):

    # 読み込み済みの画像を使用
    if path in image_cache:
        return image_cache[path]

    # ブラウザ用の画像を作成
    img = document.createElement("img")
    img.src = quote(path, safe="/")

    try:

        # 画像の読み込み完了を待つ
        await img.decode()

        image_cache[path] = img

        return img

    except Exception:

        print("画像が見つかりません:", path)

        return None

# =========================
# 盤面画像の事前読み込み
# =========================
async def load_board_images(board_data):

    for row in board_data:

        for tile in row:

            if tile and tile.get("image_name"):

                folder = tile.get("folder", "")
                name = tile["image_name"]

                path = f"images/{folder}/{name}"

                await load_image(path)

# =========================
# 駒画像の事前読み込み
# =========================
async def load_piece_images(data):

    all_pieces = (
        data.get("pieces", [])
        + data.get("ally_hand", [])
        + data.get("enemy_hand", [])
    )

    for p in all_pieces:

        if p and p.get("image_name"):

            folder = p.get("folder", "")
            name = p["image_name"]

            path = f"player/{folder}/{name}"

            await load_image(path)


# =========================
# 碁盤の描画
# =========================
def draw_board():

    ctx.fillStyle = "#dfbf85"
    ctx.fillRect(0, 0, WIDTH, HEIGHT)

    ctx.strokeStyle = "#000000"
    ctx.lineWidth = 1

    for row in range(ROWS):

        for col in range(COLS):

            x = col * CELL
            y = row * CELL

            img = None

            # =========================
            # JSONデータのタイル画像
            # =========================
            if board:

                if row < len(board) and col < len(board[row]):

                    tile = board[row][col]

                    if tile and tile.get("image_name"):

                        folder = tile.get("folder", "")
                        name = tile["image_name"]

                        path = f"images/{folder}/{name}"

                        img = image_cache.get(path)

            # =========================
            # 画像がない場合は固定画像
            # =========================
            if img is None:

                img = tile_image

            # =========================
            # タイル画像の描画
            # =========================
            if img.complete and img.naturalWidth > 0:

                ctx.drawImage(
                    img,
                    x, y,
                    CELL, CELL
                )

            # 格子線
            ctx.strokeRect(x, y, CELL, CELL)


# =========================
# 駒の描画
# =========================
def draw_pieces():

    size = int(CELL * 0.8)
    offset = (CELL - size) // 2

    for p in pieces:

        x = p["x"] * CELL + offset
        y = p["y"] * CELL + offset

        img = None

        # =========================
        # 駒自身の画像データ
        # =========================
        if p.get("image_name"):

            folder = p.get("folder", "")
            name = p["image_name"]

            path = f"player/{folder}/{name}"

            img = image_cache.get(path)

        # =========================
        # 見本駒の画像
        # =========================
        else:

            template = piece_templates.get(p["team"])

            if template:

                folder = template.get("folder", "")
                name = template.get("image_name", "")

                path = f"player/{folder}/{name}"

                img = image_cache.get(path)

        # =========================
        # 画像が見つからない場合
        # =========================
        if img is None:

            if p["team"] == "ally":
                img = ally_image
            else:
                img = enemy_image

        # =========================
        # 駒画像を描画
        # =========================
        if img.complete and img.naturalWidth > 0:

            ctx.drawImage(
                img,
                x, y,
                size, size
            )

# =========================
# 駒置き場の描画
# =========================
def draw_hand(hand, element_id):

    area = document.getElementById(element_id)

    # 以前の表示を消去
    area.textContent = ""

    for i in range(20):

        cell = document.createElement("div")

        cell.className = "hand_cell"

        cell.setAttribute("data-index", str(i))

        team = (
            "ally" if element_id == "player_hand"
            else "enemy"
        )

        if (
            team == current_turn
            and selected_hand_index == i
        ):

            cell.className = "hand_cell selected"


        if i < len(hand):

            p = hand[i]

            if p and p.get("image_name"):

                folder = p.get("folder", "")
                name = p["image_name"]

                path = f"player/{folder}/{name}"

                img = document.createElement("img")

                img.src = quote(path, safe="/")

                cell.appendChild(img)

        area.appendChild(cell)

# =========================
# 両プレイヤーの持ち駒描画
# =========================
def draw_hands():

    draw_hand(enemy_hand, "enemy_hand")

    draw_hand(player_hand, "player_hand")


# =========================
# 持ち駒の補充
# =========================
def refill_hand(team):

    if game_over:
        return

    if team == "ally":

        hand = player_hand

    else:

        hand = enemy_hand

    # 補充用の見本駒
    template = piece_templates.get(team)

    if template is None:

        document.getElementById(
            "game_message"
        ).textContent = "補充用の駒がありません"

        return

    # 20マスを確保
    while len(hand) < 20:

        hand.append(None)

    # 空いているマスに駒を補充
    for i in range(20):

        if hand[i] is None:

            hand[i] = copy.deepcopy(template)
            hand[i]["team"] = team

    draw_hands()

# =========================
# プレイヤーAの駒補充
# =========================
@when("click", "#refill_player")
def refill_player(event):

    refill_hand("ally")


# =========================
# プレイヤーBの駒補充
# =========================
@when("click", "#refill_enemy")
def refill_enemy(event):

    refill_hand("enemy")

# =========================
# 選択中の盤上の駒を表示
# =========================
def draw_selected_piece():

    if selected_board_piece is None:
        return

    x = selected_board_piece["x"] * CELL
    y = selected_board_piece["y"] * CELL

    ctx.strokeStyle = "#ffff00"
    ctx.lineWidth = 3

    ctx.strokeRect(
        x + 2,
        y + 2,
        CELL - 4,
        CELL - 4
    )

# =========================
# 画面の更新
# =========================
def draw_game():

    draw_board()
    draw_pieces()
    draw_selected_piece() 
    draw_hands()


# =========================
# 指定座標の駒を取得
# =========================
def get_piece_at(x, y):

    for p in pieces:

        if p["x"] == x and p["y"] == y:
            return p

    return None


# =========================
# 勝利判定
# =========================
def check_win():

    global winner, game_over

    directions = [
        (1, 0),      # 横
        (0, 1),      # 縦
        (1, 1),      # 斜め右下
        (1, -1)      # 斜め右上
    ]

    for p in pieces:

        x = p["x"]
        y = p["y"]
        team = p["team"]

        for dx, dy in directions:

            count = 1

            nx = x + dx
            ny = y + dy

            while True:

                target = get_piece_at(nx, ny)

                if target and target["team"] == team:

                    count += 1

                    nx += dx
                    ny += dy

                else:
                    break

            if count >= RENMOKU:

                winner = team
                game_over = True

                return True

    return False

# =========================
# 持ち駒の選択
# =========================
@when("click", "#player_hand, #enemy_hand")
def select_hand(event):
    global selected_board_piece
    global selected_hand_index

    if game_over:
        return

    area_id = event.currentTarget.id

    if area_id == "player_hand":

        if current_turn != "ally":
            return

        hand = player_hand

    else:

        if current_turn != "enemy":
            return

        hand = enemy_hand

    cell = event.target.closest(".hand_cell")

    if cell is None:
        return

    i = int(cell.getAttribute("data-index"))

    if i < len(hand) and hand[i]:

        selected_hand_index = i

        selected_board_piece = None

        draw_game()


# =========================
# 碁盤のクリック・タップ処理
# =========================
@when("click", "#game_canvas")
def handle_click(event):

    global current_turn
    global selected_hand_index
    global selected_board_piece

    if game_over:
        return

    message = document.getElementById("game_message")

    rect = canvas.getBoundingClientRect()

    mx = (event.clientX - rect.left) * WIDTH / rect.width
    my = (event.clientY - rect.top) * HEIGHT / rect.height

    gx = int(mx // CELL)
    gy = int(my // CELL)

    # 盤面の範囲確認
    if not (0 <= gx < COLS and 0 <= gy < ROWS):
        return

    target = get_piece_at(gx, gy)

    # =========================
    # 盤上の駒を選択
    # =========================
    if target is not None:

        if target["team"] == current_turn:

            selected_board_piece = target

            selected_hand_index = None

            message.textContent = "移動先を選択してください"

            draw_game()

        return

    # =========================
    # 配置・移動禁止タイルの確認
    # =========================
    if board:

        tile = board[gy][gx]

        if tile and tile.get("walk", 1) == 0:

            message.textContent = "このマスには置けません"

            return

    # =========================
    # 盤上の駒を移動
    # =========================
    if selected_board_piece is not None:

        selected_board_piece["x"] = gx
        selected_board_piece["y"] = gy

        selected_board_piece = None

    # =========================
    # 持ち駒を配置
    # =========================
    elif board:

        if selected_hand_index is None:

            message.textContent = "駒を選択してください"

            return

        hand = (
            player_hand if current_turn == "ally"
            else enemy_hand
        )

        i = selected_hand_index

        if i >= len(hand) or hand[i] is None:
            return

        new_piece = copy.deepcopy(hand[i])

        new_piece["x"] = gx
        new_piece["y"] = gy
        new_piece["team"] = current_turn

        pieces.append(new_piece)

        hand[i] = None

        selected_hand_index = None

    # 起動直後の練習用
    else:

        pieces.append({
            "x": gx,
            "y": gy,
            "team": current_turn
        })

    # =========================
    # 勝利判定
    # =========================
    if check_win():

        if winner == "ally":

            message.textContent = "プレイヤーAの勝ち！"

        else:

            message.textContent = "プレイヤーBの勝ち！"

    else:

        # プレイヤー交代
        if current_turn == "ally":

            current_turn = "enemy"
            message.textContent = "プレイヤーBの手番です"

        else:

            current_turn = "ally"
            message.textContent = "プレイヤーAの手番です"

    draw_game()


# =========================
# リスタート
# =========================
@when("click", "#reset_button")
def restart_game(event):
    global selected_board_piece
    global pieces
    global current_turn
    global game_over, winner
    global player_hand, enemy_hand
    global selected_hand_index

    # 盤面上の駒を初期状態に戻す
    pieces = copy.deepcopy(initial_pieces)

    # 持ち駒を初期状態に戻す（★追加）
    player_hand = copy.deepcopy(initial_player_hand)
    enemy_hand = copy.deepcopy(initial_enemy_hand)

    # 選択状態を解除（★追加）
    selected_hand_index = None
    selected_board_piece = None

    # 先手に戻す
    current_turn = "ally"

    # 勝敗状態を初期化
    game_over = False
    winner = None

    # メッセージ表示
    document.getElementById(
        "game_message"
    ).textContent = "プレイヤーAの手番です"

    # 画面の再描画
    draw_game()


# =========================
# 画像読み込み完了時
# =========================
@when("load", "#tile_image, #ally_image, #enemy_image")
def on_image_loaded(event):

    draw_game()

# =========================
# 問題データの読み込み
# =========================
@when("click", "#load_button")
async def load_map(event):
    global initial_player_hand, initial_enemy_hand
    global selected_hand_index    
    global player_hand, enemy_hand
    global COLS, ROWS, CELL
    global WIDTH, HEIGHT
    global RENMOKU
    global pieces, board, initial_pieces
    global current_turn, game_over, winner
    global selected_board_piece

    try:

        # JSONデータの読み込み
        #response = await fetch("maps/test.json")

        # 選択された問題ファイル名
        filename = document.getElementById(
            "map_select"
        ).value

        # 問題データを読み込む
        response = await fetch(
            "maps/" + quote(filename, safe=""),
            cache="no-store"
        )

        if not response.ok:

            raise Exception("問題ファイルが見つかりません")

        data = await response.json()

        # タイル画像の事前読み込み
        await load_board_images(data["board"])

        # 駒画像の事前読み込み
        await load_piece_images(data)

        # プレイヤーAの見本駒
        piece_templates["ally"] = next(
            (p for p in data.get("enemy_hand", []) if p),
            None
        )

        # プレイヤーBの見本駒
        piece_templates["enemy"] = next(
            (p for p in data.get("ally_hand", []) if p),
            None
        )


        # 碁盤の設定
        COLS = data["cols"]
        ROWS = data["rows"]
        CELL = data["cell"]

        RENMOKU = data.get("renmoku", 5)

        # 盤面データ
        board = data["board"]

        # 持ち駒データ（★追加）
        player_hand = copy.deepcopy(
            data.get("enemy_hand", [None] * 20)
        )

        enemy_hand = copy.deepcopy(
            data.get("ally_hand", [None] * 20)
        )

        initial_player_hand = copy.deepcopy(player_hand)
        initial_enemy_hand = copy.deepcopy(enemy_hand)

        selected_hand_index = None
        selected_board_piece = None

        # 盤面上の駒
        pieces = copy.deepcopy(data["pieces"])

        # リスタート用に記憶
        initial_pieces = copy.deepcopy(pieces)

        # 碁盤サイズの計算
        WIDTH = COLS * CELL
        HEIGHT = ROWS * CELL

        # Canvasのサイズ変更
        canvas.width = WIDTH
        canvas.height = HEIGHT

        # ゲーム状態の初期化
        current_turn = "ally"

        game_over = False
        winner = None

        # メッセージ表示
        document.getElementById(
            "game_message"
        ).textContent = (
            f"問題読込完了：{RENMOKU}連目の勝負"
        )

        draw_game()

    except Exception as e:

        document.getElementById(
            "game_message"
        ).textContent = f"読込エラー：{e}"

# =========================
# 問題ファイル一覧の読み込み
# =========================
async def load_map_list():

    response = await fetch(
        "maps/map_list.json",
        cache="no-store"
    )

    if not response.ok:

        print("問題一覧が見つかりません")

        return

    files = await response.json()

    select = document.getElementById("map_select")

    select.textContent = ""

    for filename in files:

        option = document.createElement("option")

        option.value = filename

        option.textContent = filename.removesuffix(".json")

        select.appendChild(option)

# =========================
# ゲーム開始
# =========================
await load_map_list()

draw_game()

