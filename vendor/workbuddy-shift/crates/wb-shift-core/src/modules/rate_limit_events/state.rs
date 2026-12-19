//! 状态持久化：事件文件 offset + 已归因限额条目的内存/落盘状态。

use super::*;

/// 后端状态文件名（offset + 已归因的限额条目）。
pub(super) const STATE_FILE_NAME: &str = "rate_limit_state.json";

// ---------------------------------------------------------------------------
// 状态
// ---------------------------------------------------------------------------

/// 一条已归因的限额事件（落盘形态）。
#[derive(Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct StoredEntry {
    pub(super) account_id: String,
    pub(super) model: Option<String>,
    pub(super) reset_at: i64,
    pub(super) first_seen_at: i64,
    pub(super) hit_count: u32,
    /// 来源标签（第四轮 13-B）。旧状态文件没有该字段：`#[serde(default)]` 读成 None，
    /// 台账按「其它客户端」处理，不影响条目本身。
    #[serde(default)]
    pub(super) source: Option<String>,
    /// 该 429 请求自身的时刻（由文案尾部 requestId 解码）。
    ///
    /// ISS-12 起它是**入账的前置条件**（解析阶段就要求能解出来），因此落盘条目一律有值；
    /// 旧版本写下的条目（`None`）无法自证来自真实 429 —— 加载时直接丢弃，让那条
    /// 「引用句被当成限流」的历史假条目自行消失（宁可少显示，不可显示错的）。
    #[serde(default)]
    pub(super) request_at: Option<i64>,
}

/// 后端持有的状态：事件文件已读偏移 + 当前有效的限额条目。
#[derive(Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub(super) struct State {
    pub(super) offset: u64,
    /// 最近一次入账的 hook 限额事件时刻（诊断用）。
    pub(super) last_event_at: Option<i64>,
    /// 是否已做过「历史条目来源回填」：只尝试一次，避免每秒重读事件文件。
    #[serde(default)]
    pub(super) sources_migrated: bool,
    pub(super) events: Vec<StoredEntry>,
}

pub(super) static STATE: Mutex<Option<State>> = Mutex::new(None);

pub fn state_path() -> PathBuf {
    store_dir().join(STATE_FILE_NAME)
}

pub(super) fn load_state(path: &Path) -> State {
    let mut state = std::fs::read_to_string(path)
        .ok()
        .and_then(|text| serde_json::from_str::<State>(&text).ok())
        .unwrap_or_default();
    // ISS-12：旧版本写入的条目没有 `requestAt`，无法自证来自真实 429（可能是「引用句」）。
    // 一律丢弃：真实仍在生效的限额会在下一次 429 或日志扫描里重新出现，代价只是短暂少显示。
    state.events.retain(|entry| entry.request_at.is_some());
    state
}

pub(super) fn save_state(path: &Path, state: &State) -> std::io::Result<()> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    atomic_write(
        path,
        &serde_json::to_string_pretty(state).unwrap_or_default(),
    )
}
