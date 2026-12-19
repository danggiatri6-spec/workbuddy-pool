//! Per-variant WorkBuddy data-root preferences and conservative discovery.
use super::super::paths::store_dir;
use super::super::store::atomic_write;
use crate::modules::variant::WbVariant;
use rusqlite::{Connection, OpenFlags};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};

const FILE_NAME: &str = "workbuddy_data_roots.json";

#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct WorkBuddyDataRoots {
    pub cn: Option<String>,
    pub ai: Option<String>,
}

impl WorkBuddyDataRoots {
    pub fn get(&self, variant: WbVariant) -> Option<&str> {
        match variant {
            WbVariant::Cn => self.cn.as_deref(),
            WbVariant::Ai => self.ai.as_deref(),
        }
    }

    fn set(&mut self, variant: WbVariant, value: Option<String>) {
        match variant {
            WbVariant::Cn => self.cn = value,
            WbVariant::Ai => self.ai = value,
        }
    }
}

fn config_file() -> PathBuf {
    store_dir().join(FILE_NAME)
}

pub fn load_workbuddy_data_roots() -> Result<WorkBuddyDataRoots, String> {
    load_workbuddy_data_roots_at(&config_file())
}

fn load_workbuddy_data_roots_at(path: &Path) -> Result<WorkBuddyDataRoots, String> {
    if !path.exists() {
        return Ok(WorkBuddyDataRoots::default());
    }
    let raw =
        fs::read_to_string(path).map_err(|e| format!("读取 WorkBuddy 数据目录配置失败：{e}"))?;
    serde_json::from_str(&raw).map_err(|e| format!("解析 WorkBuddy 数据目录配置失败：{e}"))
}

/// Effective WorkBuddy data root used by every production path for `variant`.
///
/// - A saved per-variant preference (validated when saved) always wins over the default.
/// - No saved preference -> the variant's default root (`~/.workbuddy` / `~/.workbuddy-ai`).
/// - Saved config exists but cannot be read or parsed -> **fail closed**: return a
///   deliberately unavailable sentinel path under the tool store, so callers cannot
///   silently read or mutate the default account's installation while the user's real
///   preference is unknown.
///
/// Every module that touches WorkBuddy client data (session paths, storage scan/clean,
/// limits, rate-limit events, settings sync, diagnostics, snapshot export) must call this
/// resolver instead of `WbVariant::data_root()` so a saved custom root takes effect everywhere.
pub fn resolve_workbuddy_data_root(variant: WbVariant) -> PathBuf {
    resolve_workbuddy_data_root_at(&super::super::paths::home_dir(), variant)
}

/// Home-injectable form of [`resolve_workbuddy_data_root`] (sandbox / unit tests).
///
/// The config file lives at `<home>/.workbuddy-pool/workbuddy_data_roots.json`; a saved
/// value is only trusted if it is absolute (the save path already canonicalizes and
/// validates the layout). Relative/garbage entries are rejected as a config error and
/// fall into the fail-closed sentinel below.
pub fn resolve_workbuddy_data_root_at(home: &Path, variant: WbVariant) -> PathBuf {
    let file = super::super::paths::store_dir_at(home).join(FILE_NAME);
    let resolved = load_workbuddy_data_roots_at(&file).and_then(|roots| {
        // 整个配置一起校验：任一档位写了非绝对路径都视为配置损坏，两档都 fail-closed，
        // 而不是「坏的那档降级、另一档继续读默认目录」。
        for (name, value) in [("cn", roots.cn.as_deref()), ("ai", roots.ai.as_deref())] {
            if let Some(text) = value {
                if !Path::new(text).is_absolute() {
                    return Err(format!(
                        "WorkBuddy 数据目录配置不是绝对路径（{name}）：{text}"
                    ));
                }
            }
        }
        Ok(roots
            .get(variant)
            .map(PathBuf::from)
            .unwrap_or_else(|| variant.data_root_at(home)))
    });
    match resolved {
        Ok(root) => root,
        Err(error) => {
            eprintln!("[config] failed to load custom WorkBuddy data roots: {error}");
            super::super::paths::store_dir_at(home)
                .join("invalid-workbuddy-data-root-config")
                .join(variant.as_str())
        }
    }
}

pub fn save_workbuddy_data_root(
    variant: WbVariant,
    path: &Path,
) -> Result<WorkBuddyDataRoots, String> {
    validate_workbuddy_data_root(path)?;
    let mut roots = load_workbuddy_data_roots()?;
    roots.set(
        variant,
        Some(
            fs::canonicalize(path)
                .map_err(|e| format!("解析 WorkBuddy 数据目录失败：{e}"))?
                .to_string_lossy()
                .into_owned(),
        ),
    );
    fs::create_dir_all(store_dir()).map_err(|e| format!("创建设置目录失败：{e}"))?;
    let raw =
        serde_json::to_string_pretty(&roots).map_err(|e| format!("序列化数据目录配置失败：{e}"))?;
    atomic_write(&config_file(), &raw)
        .map_err(|e| format!("保存 WorkBuddy 数据目录配置失败：{e}"))?;
    Ok(roots)
}

pub fn clear_workbuddy_data_root(variant: WbVariant) -> Result<WorkBuddyDataRoots, String> {
    let mut roots = load_workbuddy_data_roots()?;
    roots.set(variant, None);
    if roots.cn.is_none() && roots.ai.is_none() {
        let _ = fs::remove_file(config_file());
    } else {
        fs::create_dir_all(store_dir()).map_err(|e| format!("创建设置目录失败：{e}"))?;
        let raw = serde_json::to_string_pretty(&roots)
            .map_err(|e| format!("序列化数据目录配置失败：{e}"))?;
        atomic_write(&config_file(), &raw)
            .map_err(|e| format!("保存 WorkBuddy 数据目录配置失败：{e}"))?;
    }
    Ok(roots)
}

/// Validate a user-selected WorkBuddy data root without following a root/project/database symlink.
pub fn validate_workbuddy_data_root(path: &Path) -> Result<(), String> {
    if !path.is_absolute() {
        return Err("WorkBuddy 数据目录必须是绝对路径".to_string());
    }
    let metadata =
        fs::symlink_metadata(path).map_err(|e| format!("WorkBuddy 数据目录无法读取：{e}"))?;
    if !metadata.is_dir() || metadata.file_type().is_symlink() {
        return Err("WorkBuddy 数据目录必须是普通目录，不能是符号链接".to_string());
    }
    let db = path.join("workbuddy.db");
    let db_meta = fs::symlink_metadata(&db).map_err(|e| format!("找不到 workbuddy.db：{e}"))?;
    if !db_meta.is_file() || db_meta.file_type().is_symlink() {
        return Err("workbuddy.db 必须是普通文件".to_string());
    }
    let projects = path.join("projects");
    let projects_meta =
        fs::symlink_metadata(&projects).map_err(|e| format!("找不到 projects 目录：{e}"))?;
    if !projects_meta.is_dir() || projects_meta.file_type().is_symlink() {
        return Err("projects 必须是普通目录，不能是符号链接".to_string());
    }
    let connection = Connection::open_with_flags(&db, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map_err(|e| format!("workbuddy.db 无法只读打开：{e}"))?;
    let has_sessions: bool = connection
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions')",
            [],
            |row| row.get(0),
        )
        .map_err(|e| format!("检查 WorkBuddy 数据库失败：{e}"))?;
    if !has_sessions {
        return Err("workbuddy.db 缺少 sessions 表".to_string());
    }
    let columns = {
        let mut statement = connection
            .prepare("PRAGMA table_info(sessions)")
            .map_err(|e| format!("读取 sessions 表结构失败：{e}"))?;
        let rows = statement
            .query_map([], |row| row.get::<_, String>(1))
            .map_err(|e| format!("读取 sessions 表字段失败：{e}"))?;
        rows.collect::<Result<HashSet<_>, _>>()
            .map_err(|e| format!("解析 sessions 表字段失败：{e}"))?
    };
    if !columns.contains("id") || !columns.contains("deleted_at") {
        return Err("sessions 表缺少 id 或 deleted_at 字段".to_string());
    }

    let body_ids = collect_jsonl_ids(&projects, 0)?;
    let mut statement = connection
        .prepare("SELECT id FROM sessions WHERE deleted_at IS NULL")
        .map_err(|e| format!("读取 WorkBuddy 会话索引失败：{e}"))?;
    let rows = statement
        .query_map([], |row| row.get::<_, Option<String>>(0))
        .map_err(|e| format!("查询 WorkBuddy 会话索引失败：{e}"))?;
    let mut missing = 0usize;
    for row in rows {
        let id = row.map_err(|e| format!("读取 WorkBuddy 会话记录失败：{e}"))?;
        if let Some(id) = id.filter(|id| !id.is_empty()) {
            if !body_ids.contains(id.as_str()) {
                missing += 1;
            }
        }
    }
    if missing > 0 {
        return Err(format!(
            "数据目录不完整：有 {missing} 条未删除会话缺少 JSONL 正文"
        ));
    }
    Ok(())
}

/// Enumerate JSONL IDs only inside the selected projects tree; do not follow symlinks.
fn collect_jsonl_ids(directory: &Path, depth: usize) -> Result<HashSet<String>, String> {
    if depth > 8 {
        return Err("WorkBuddy projects 目录层级异常，拒绝继续扫描".to_string());
    }
    let mut ids = HashSet::new();
    let entries = fs::read_dir(directory).map_err(|e| format!("读取 projects 目录失败：{e}"))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("读取 projects 条目失败：{e}"))?;
        let path = entry.path();
        let metadata =
            fs::symlink_metadata(&path).map_err(|e| format!("读取 projects 条目属性失败：{e}"))?;
        if metadata.file_type().is_symlink() {
            return Err("projects 目录中包含符号链接，拒绝使用该数据目录".to_string());
        }
        if metadata.is_dir() {
            for id in collect_jsonl_ids(&path, depth + 1)? {
                if !ids.insert(id.clone()) {
                    return Err(format!("projects 中存在重复会话正文 ID：{id}"));
                }
            }
        } else if metadata.is_file() && path.extension().is_some_and(|ext| ext == "jsonl") {
            let stem = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or_else(|| format!("无法解析会话正文文件名：{}", path.display()))?;
            let file = fs::File::open(&path).map_err(|e| format!("会话正文不可读：{e}"))?;
            let reader = BufReader::new(file);
            let mut records = 0usize;
            for (index, line) in reader.lines().enumerate() {
                let line = line.map_err(|e| {
                    format!(
                        "读取会话正文失败：{} 第 {} 行：{e}",
                        path.display(),
                        index + 1
                    )
                })?;
                if line.trim().is_empty() {
                    continue;
                }
                let value: serde_json::Value = serde_json::from_str(&line).map_err(|e| {
                    format!(
                        "会话正文 JSON 格式错误：{} 第 {} 行：{e}",
                        path.display(),
                        index + 1
                    )
                })?;
                let session_id = value.get("sessionId").and_then(serde_json::Value::as_str);
                if session_id != Some(stem) {
                    return Err(format!(
                        "会话正文身份不匹配：{} 第 {} 行，文件 ID 为 {}，正文 sessionId 为 {}",
                        path.display(),
                        index + 1,
                        stem,
                        session_id.unwrap_or("<missing>")
                    ));
                }
                records += 1;
            }
            if records == 0 {
                return Err(format!("会话正文为空：{}", path.display()));
            }
            if !ids.insert(stem.to_string()) {
                return Err(format!("projects 中存在重复会话正文 ID：{stem}"));
            }
        }
    }
    Ok(ids)
}

/// Discover only documented/default locations and explicit environment overrides; never scan whole disks.
pub fn discover_workbuddy_data_roots() -> Vec<(WbVariant, PathBuf)> {
    let home = super::super::paths::home_dir();
    let mut candidates = Vec::new();
    for variant in WbVariant::ALL {
        let env_key = match variant {
            WbVariant::Cn => "WORKBUDDY_DATA_ROOT_CN",
            WbVariant::Ai => "WORKBUDDY_DATA_ROOT_AI",
        };
        if let Some(raw) = std::env::var_os(env_key) {
            candidates.push((variant, PathBuf::from(raw)));
        }
        let default_name = match variant {
            WbVariant::Cn => ".workbuddy",
            WbVariant::Ai => ".workbuddy-ai",
        };
        candidates.push((variant, home.join(default_name)));
    }
    let mut seen = HashSet::new();
    candidates
        .into_iter()
        .filter(|(variant, path)| {
            let key = (variant.as_str(), path.to_string_lossy().to_lowercase());
            seen.insert(key) && validate_workbuddy_data_root(path).is_ok()
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn fixture_root() -> PathBuf {
        let root = std::env::temp_dir().join(format!("wb-data-root-{}", Uuid::new_v4()));
        fs::create_dir_all(root.join("projects")).unwrap();
        let db = Connection::open(root.join("workbuddy.db")).unwrap();
        db.execute_batch("CREATE TABLE sessions (id TEXT PRIMARY KEY, deleted_at INTEGER);")
            .unwrap();
        root
    }

    #[test]
    fn validates_custom_root_with_expected_workbuddy_layout() {
        let root = fixture_root();
        assert!(validate_workbuddy_data_root(&root).is_ok());
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn rejects_root_without_workbuddy_database() {
        let root = std::env::temp_dir().join(format!("wb-data-root-empty-{}", Uuid::new_v4()));
        fs::create_dir_all(&root).unwrap();
        let error = validate_workbuddy_data_root(&root).unwrap_err();
        assert!(error.contains("workbuddy.db"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn validates_jsonl_session_identity() {
        let root = fixture_root();
        let workspace = root.join("projects/workspace");
        fs::create_dir_all(&workspace).unwrap();
        fs::write(
            workspace.join("session-a.jsonl"),
            br#"{"type":"user","sessionId":"session-a"}"#,
        )
        .unwrap();
        assert!(validate_workbuddy_data_root(&root).is_ok());

        fs::write(
            workspace.join("session-a.jsonl"),
            br#"{"type":"user","sessionId":"another-session"}"#,
        )
        .unwrap();
        let error = validate_workbuddy_data_root(&root).unwrap_err();
        assert!(error.contains("身份不匹配"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn rejects_data_root_missing_live_session_jsonl() {
        let root = fixture_root();
        let connection = Connection::open(root.join("workbuddy.db")).unwrap();
        connection
            .execute(
                "INSERT INTO sessions (id, deleted_at) VALUES (?1, NULL)",
                ["live-session"],
            )
            .unwrap();
        drop(connection);
        let error = validate_workbuddy_data_root(&root).unwrap_err();
        assert!(error.contains("缺少 JSONL 正文"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn rejects_empty_jsonl_session_body() {
        let root = fixture_root();
        let workspace = root.join("projects/workspace");
        fs::create_dir_all(&workspace).unwrap();
        fs::write(workspace.join("empty.jsonl"), b"").unwrap();
        let error = validate_workbuddy_data_root(&root).unwrap_err();
        assert!(error.contains("会话正文为空"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn rejects_database_without_sessions_schema() {
        let root = std::env::temp_dir().join(format!("wb-data-root-schema-{}", Uuid::new_v4()));
        fs::create_dir_all(root.join("projects")).unwrap();
        Connection::open(root.join("workbuddy.db")).unwrap();
        let error = validate_workbuddy_data_root(&root).unwrap_err();
        assert!(error.contains("sessions"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn resolve_data_root_defaults_to_variant_root_without_config() {
        let home = std::env::temp_dir().join(format!("wb-data-root-resolve-{}", Uuid::new_v4()));
        fs::create_dir_all(&home).unwrap();
        assert_eq!(
            resolve_workbuddy_data_root_at(&home, WbVariant::Cn),
            WbVariant::Cn.data_root_at(&home)
        );
        assert_eq!(
            resolve_workbuddy_data_root_at(&home, WbVariant::Ai),
            WbVariant::Ai.data_root_at(&home)
        );
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn resolve_data_root_uses_saved_per_variant_preference() {
        let home = std::env::temp_dir().join(format!("wb-data-root-resolve-{}", Uuid::new_v4()));
        let store = super::super::super::paths::store_dir_at(&home);
        fs::create_dir_all(&store).unwrap();
        let custom_cn = home.join("custom-cn-root");
        fs::write(
            store.join(FILE_NAME),
            serde_json::to_string(&WorkBuddyDataRoots {
                cn: Some(custom_cn.to_string_lossy().into_owned()),
                ai: None,
            })
            .unwrap(),
        )
        .unwrap();
        assert_eq!(
            resolve_workbuddy_data_root_at(&home, WbVariant::Cn),
            custom_cn
        );
        // 未保存的档位仍落到默认根，不串档。
        assert_eq!(
            resolve_workbuddy_data_root_at(&home, WbVariant::Ai),
            WbVariant::Ai.data_root_at(&home)
        );
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn resolve_data_root_fails_closed_on_corrupt_or_relative_config() {
        let home = std::env::temp_dir().join(format!("wb-data-root-resolve-{}", Uuid::new_v4()));
        let store = super::super::super::paths::store_dir_at(&home);
        fs::create_dir_all(&store).unwrap();
        let config = store.join(FILE_NAME);
        for bad in ["{not json", r#"{"cn":"relative/path"}"#] {
            fs::write(&config, bad).unwrap();
            for variant in WbVariant::ALL {
                let root = resolve_workbuddy_data_root_at(&home, variant);
                assert!(
                    root.starts_with(store.join("invalid-workbuddy-data-root-config")),
                    "损坏/非法配置必须 fail-closed（{variant:?} -> {}）",
                    root.display()
                );
                assert_ne!(root, variant.data_root_at(&home), "不得静默回退默认数据根");
            }
        }
        fs::remove_dir_all(home).unwrap();
    }
}
