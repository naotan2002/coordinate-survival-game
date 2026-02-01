import streamlit as st
import random
import csv
import os
import pandas as pd

# --- 設定 ---
RANKING_FILE = "ranking.csv"
MAX_DISTANCE = 100
BASE_COST = 5
MOVE_LIMIT = 15

# --- クラス定義 ---
class EnemyBase:
    def __init__(self, coordinate, rank_name):
        self.coordinate = coordinate
        self.rank_name = rank_name
        self.is_active = True
        self.attack_range = random.randint(3, 8)

        if rank_name == "要塞(強)":
            self.loot_fuel = 60
            self.attack_power = 50
        elif rank_name == "駐屯地(中)":
            self.loot_fuel = 40
            self.attack_power = 30
        else: # 監視塔(小)
            self.loot_fuel = 20
            self.attack_power = 15

    def calculate_damage(self, player_x):
        distance = abs(self.coordinate - player_x)
        if distance == 0: return 0
        if distance < self.attack_range:
            damage_cap = self.attack_power // (2 ** (distance - 1))
        else:
            damage_cap = 0
        return random.randint(1, damage_cap) if damage_cap >= 1 else 0

    def get_info(self):
        return f"[{self.rank_name} @ X={self.coordinate} (射程:{self.attack_range})]"

# --- 関数: ゲーム初期化 ---
def init_game():
    st.session_state.fuel = 100
    st.session_state.current_x = 0
    st.session_state.grand_total_score = 0
    st.session_state.stage_num = 1
    st.session_state.game_over = False
    st.session_state.game_clear = False # 全体的なクリアではなくステージクリア判定用
    st.session_state.logs = [] # ログ表示用
    start_new_stage()

# --- 関数: ステージ開始 ---
def start_new_stage():
    st.session_state.stage_damage_taken = 0
    st.session_state.stage_looted_fuel = 0
    st.session_state.current_x = 0
    st.session_state.logs = [f"STAGE {st.session_state.stage_num} 開始！"]
    
    # 敵生成
    enemies = []
    ranks = ["要塞(強)", "駐屯地(中)", "監視塔(小)"]
    base_count = 3
    difficulty_add = (st.session_state.stage_num - 1) // 2 
    
    count_first = random.randint(base_count, base_count + 2) + difficulty_add
    locs_first = random.sample(range(1, 51), min(50, count_first))
    count_second = random.randint(base_count, base_count + 2) + difficulty_add
    locs_second = random.sample(range(51, 101), min(50, count_second))
    
    for loc in locs_first + locs_second:
        rank = random.choice(ranks)
        enemies.append(EnemyBase(loc, rank))
    
    st.session_state.enemies = enemies
    st.session_state.total_possible_fuel = sum(e.loot_fuel for e in enemies)

# --- 関数: ターン処理 ---
def process_turn(move_dist):
    # 移動
    st.session_state.current_x += move_dist
    if st.session_state.current_x < 0:
        st.session_state.current_x = 0
    
    move_cost = BASE_COST + abs(move_dist)
    st.session_state.fuel -= move_cost
    st.session_state.logs.append(f"移動: {move_dist} (コスト: {move_cost}) -> 現在地 X={st.session_state.current_x}")

    if st.session_state.fuel <= 0:
        end_game("燃料切れで移動できませんでした...")
        return

    # 敵処理
    active_enemies = [e for e in st.session_state.enemies if e.is_active]
    turn_damage = 0
    
    for enemy in active_enemies:
        dist = abs(st.session_state.current_x - enemy.coordinate)
        if dist == 0:
            st.session_state.fuel += enemy.loot_fuel
            st.session_state.stage_looted_fuel += enemy.loot_fuel
            enemy.is_active = False
            st.session_state.logs.append(f"★ {enemy.rank_name} を制圧！ 燃料 +{enemy.loot_fuel}")
        else:
            dmg = enemy.calculate_damage(st.session_state.current_x)
            if dmg > 0:
                turn_damage += dmg
                st.session_state.logs.append(f"！！敵襲！！ ダメージ -{dmg}")

    if turn_damage > 0:
        st.session_state.stage_damage_taken += turn_damage
        st.session_state.fuel -= turn_damage
    
    if st.session_state.fuel <= 0:
        end_game("ダメージにより燃料が尽きました...")
        return

    # クリア判定
    if st.session_state.current_x >= MAX_DISTANCE:
        stage_clear_process()

# --- 関数: ステージクリア処理 ---
def stage_clear_process():
    # スコア計算
    if st.session_state.total_possible_fuel > 0:
        score_looted = int((st.session_state.stage_looted_fuel / st.session_state.total_possible_fuel) * 10000)
    else:
        score_looted = 0
        
    calc_fuel = max(0, st.session_state.fuel)
    score_fuel = calc_fuel * 100
    score_coord = st.session_state.current_x * 100
    score_damage = st.session_state.stage_damage_taken
    
    stage_score = score_looted + score_fuel + score_coord - score_damage
    st.session_state.grand_total_score += stage_score
    
    st.success(f"STAGE {st.session_state.stage_num} CLEAR!")
    st.balloons()
    
    # メッセージ用に保存
    st.session_state.last_stage_score_info = {
        "looted": score_looted, "fuel": score_fuel, 
        "coord": score_coord, "damage": score_damage, "total": stage_score
    }
    
    st.session_state.stage_num += 1
    # 次のステージへ即時移行せず、ボタンで進ませるためにフラグ管理してもよいが、
    # 今回はシンプルにログを出して次へ進む準備をする
    start_new_stage()
    st.session_state.logs.append(f"前のステージのスコア: {stage_score} pts を獲得しました。")

# --- 関数: ゲームオーバー処理 ---
def end_game(reason):
    st.session_state.game_over = True
    st.session_state.game_over_reason = reason
    st.error(f"GAME OVER: {reason}")

# --- 関数: ランキング保存 ---
def save_ranking(name):
    records = []
    if os.path.exists(RANKING_FILE):
        try:
            df = pd.read_csv(RANKING_FILE)
            records = df.to_dict('records')
        except:
            pass
            
    records.append({
        "Name": name,
        "Stage": st.session_state.stage_num,
        "Score": st.session_state.grand_total_score
    })
    
    df_new = pd.DataFrame(records)
    df_new = df_new.sort_values(by="Score", ascending=False)
    df_new.to_csv(RANKING_FILE, index=False)
    return df_new

# ==========================================
# メイン UI 構築
# ==========================================
st.set_page_config(page_title="座標サバイバル", layout="wide")

st.title("🚀 座標サバイバル WEB版")

# セッション初期化
if 'fuel' not in st.session_state:
    init_game()

# --- サイドバー（ステータス表示） ---
with st.sidebar:
    st.header(f"STAGE {st.session_state.stage_num}")
    st.metric("燃料 (Fuel)", st.session_state.fuel)
    st.metric("現在地 (X)", st.session_state.current_x)
    st.metric("総合スコア", st.session_state.grand_total_score)
    
    st.write("---")
    if st.button("最初からやり直す"):
        init_game()
        st.rerun()

# --- メインエリア ---

if st.session_state.game_over:
    # ゲームオーバー画面
    st.header("💀 GAME OVER")
    st.write(f"最終ステージ: {st.session_state.stage_num}")
    st.write(f"最終スコア: {st.session_state.grand_total_score}")
    
    with st.form("ranking_form"):
        name_input = st.text_input("名前を入力してランキングに登録")
        submitted = st.form_submit_button("登録")
        
        if submitted and name_input:
            df_rank = save_ranking(name_input)
            st.success("登録しました！")
            st.dataframe(df_rank.head(10)) # 上位10件表示
            
            # 再登録防止のため簡易的にリセットボタンへ誘導
            st.info("左のサイドバーから「最初からやり直す」を押してください")

    # ランキング表示（未登録でも見るため）
    if os.path.exists(RANKING_FILE):
        st.subheader("🏆 ランキング TOP 5")
        df_view = pd.read_csv(RANKING_FILE)
        st.table(df_view.head(5))

else:
    # プレイ画面
    
    # 1. ログ表示エリア（直近の出来事）
    st.subheader("📝 通信ログ")
    log_container = st.container(height=200)
    with log_container:
        for log in reversed(st.session_state.logs):
            st.write(f"- {log}")

    # 2. 敵情報表示
    with st.expander("レーダー情報（敵基地配置）", expanded=True):
        active_enemies = [e for e in st.session_state.enemies if e.is_active]
        if not active_enemies:
            st.write("敵反応なし")
        else:
            sorted_enemies = sorted(active_enemies, key=lambda x: x.coordinate)
            for e in sorted_enemies:
                # 距離計算
                dist = abs(e.coordinate - st.session_state.current_x)
                color = "red" if dist < e.attack_range else "black"
                st.markdown(f"<span style='color:{color}'>{e.get_info()} - 距離: {dist}</span>", unsafe_allow_html=True)

    # 3. 操作パネル
    st.write("---")
    col1, col2 = st.columns([2, 1])
    
    with col1:
        move_val = st.slider("移動距離", -MOVE_LIMIT, MOVE_LIMIT, 5, help="プラスは前進、マイナスは後退")
    
    with col2:
        st.write("") # スペース調整
        if st.button("移動実行 (Enter)", type="primary"):
            process_turn(move_val)
            st.rerun() # 画面更新