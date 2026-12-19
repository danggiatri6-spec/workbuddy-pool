//! Versioned, read-only WorkBuddy session snapshot packages.
//!
//! The package is a directory so large JSONL files are streamed rather than loaded
//! into memory. It is an export artifact, not a restore implementation.

use super::{snapshot_workbuddy_db, SessionPaths};
use crate::modules::variant::WbVariant;
use crate::modules::{process, session_link};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Component, Path};
use uuid::Uuid;

const SNAPSHOT_FORMAT: u32 = 1;
const DATABASE_FILE: &str = "workbuddy.db";
const MANIFEST_FILE: &str = "manifest.json";

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct SnapshotFile {
    pub path: String,
    pub size: u64,
    pub sha256: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct SessionSnapshotManifest {
    pub format: String,
    pub format_version: u32,
    pub snapshot_id: String,
    pub source_product: String,
    pub source_variant: String,
    pub source_uid: Option<String>,
    pub created_at: i64,
    pub database: SnapshotFile,
    pub session_bodies: Vec<SnapshotFile>,
}

/// Export one variant into a new, never-overwritten package directory.
///
/// The WorkBuddy process is checked both before and after acquiring Shift's
/// existing variant operation lock. The database is snapshotted with SQLite's
/// online backup API; JSONL bodies are copied and hashed in bounded memory.
pub fn create_session_snapshot(
    variant: WbVariant,
    destination: &Path,
) -> Result<SessionSnapshotManifest, String> {
    create_session_snapshot_at(variant, None, destination)
}

/// Export from an explicitly selected WorkBuddy data root.
///
/// The selected directory must contain both workbuddy.db and projects/.
/// The default variant path is not assumed when source_data_root is supplied.
pub fn create_session_snapshot_at(
    variant: WbVariant,
    source_data_root: Option<&Path>,
    destination: &Path,
) -> Result<SessionSnapshotManifest, String> {
    if process::is_workbuddy_running(variant) {
        return Err("WorkBuddy 正在运行，已阻止会话快照；请退出后重试".to_string());
    }

    let configured_root = if source_data_root.is_none() {
        crate::modules::config::load_workbuddy_data_roots()?
            .get(variant)
            .map(std::path::PathBuf::from)
    } else {
        None
    };
    let selected_root = source_data_root.or(configured_root.as_deref());
    let mut paths = SessionPaths::for_variant(variant);
    let custom_data_root = if let Some(root) = selected_root {
        if !root.is_absolute() {
            return Err("WorkBuddy 数据目录必须使用绝对路径".to_string());
        }
        let root_metadata =
            fs::symlink_metadata(root).map_err(|e| format!("WorkBuddy 数据目录无法读取：{e}"))?;
        if !root_metadata.is_dir() || root_metadata.file_type().is_symlink() {
            return Err("WorkBuddy 数据目录必须是普通目录，不能是符号链接".to_string());
        }
        let canonical_root =
            fs::canonicalize(root).map_err(|e| format!("WorkBuddy 数据目录无法访问：{e}"))?;
        paths.data_root = canonical_root;
        true
    } else {
        false
    };
    let _operation_lock = session_link::try_acquire_variant_ops_lock(&paths, variant)?;

    if process::is_workbuddy_running(variant) {
        return Err("WorkBuddy 已启动，已取消会话快照；请退出后重试".to_string());
    }
    if destination.exists() {
        return Err("快照目标已存在，拒绝覆盖".to_string());
    }
    if destination.file_name().is_none() {
        return Err("快照目标路径无效".to_string());
    }
    let projects_dir = paths.projects_dir();
    if !projects_dir.is_dir() {
        return Err("WorkBuddy projects 目录不存在，无法创建完整快照".to_string());
    }

    let parent = destination
        .parent()
        .filter(|path| !path.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    fs::create_dir_all(parent).map_err(|e| format!("快照父目录创建失败：{e}"))?;
    let canonical_parent =
        fs::canonicalize(parent).map_err(|e| format!("快照父目录解析失败：{e}"))?;
    let canonical_projects = fs::canonicalize(&projects_dir)
        .map_err(|e| format!("WorkBuddy projects 目录解析失败：{e}"))?;
    let destination_name = destination.file_name().ok_or("快照目标路径无效")?;
    if canonical_parent
        .join(destination_name)
        .starts_with(&canonical_projects)
    {
        return Err("快照目标不能放在 WorkBuddy projects 目录内".to_string());
    }
    fs::create_dir(destination).map_err(|e| format!("快照目录创建失败：{e}"))?;

    let result =
        build_snapshot(&paths, variant, custom_data_root, destination).and_then(|manifest| {
            if process::is_workbuddy_running(variant) {
                return Err("快照期间 WorkBuddy 已启动，已取消本次快照".to_string());
            }
            Ok(manifest)
        });
    if result.is_err() {
        // Only remove the directory we created. Never clean up a caller-owned path.
        let _ = fs::remove_dir_all(destination);
    }
    result
}

fn build_snapshot(
    paths: &SessionPaths,
    variant: WbVariant,
    custom_data_root: bool,
    destination: &Path,
) -> Result<SessionSnapshotManifest, String> {
    let source_db = paths.workbuddy_db();
    let db_metadata =
        fs::symlink_metadata(&source_db).map_err(|e| format!("WorkBuddy 数据库不可用：{e}"))?;
    if !db_metadata.is_file() || db_metadata.file_type().is_symlink() {
        return Err("WorkBuddy 数据库必须是普通文件".to_string());
    }
    let db_path = destination.join(DATABASE_FILE);
    snapshot_workbuddy_db(&source_db, &db_path)?;
    let database = describe_file(destination, DATABASE_FILE)?;

    let source_projects = paths.projects_dir();
    let projects_metadata = fs::symlink_metadata(&source_projects)
        .map_err(|e| format!("WorkBuddy projects 目录不可用：{e}"))?;
    if !projects_metadata.is_dir() || projects_metadata.file_type().is_symlink() {
        return Err("WorkBuddy projects 必须是普通目录".to_string());
    }
    let target_projects = destination.join("projects");
    fs::create_dir_all(&target_projects).map_err(|e| format!("快照 projects 目录创建失败：{e}"))?;
    let mut session_bodies = Vec::new();
    copy_project_tree(
        &source_projects,
        &target_projects,
        destination,
        &mut session_bodies,
    )?;
    session_bodies.sort_by(|a, b| a.path.cmp(&b.path));
    verify_session_body_coverage(&db_path, &source_projects, &session_bodies)?;

    let manifest = SessionSnapshotManifest {
        format: "workbuddy-shift-session-snapshot".to_string(),
        format_version: SNAPSHOT_FORMAT,
        snapshot_id: Uuid::new_v4().to_string(),
        source_product: "WorkBuddy Shift".to_string(),
        source_variant: format!("{variant:?}"),
        source_uid: if custom_data_root {
            None
        } else {
            super::current_user_uid(variant)
        },
        created_at: crate::modules::config::now_ms(),
        database,
        session_bodies,
    };
    let manifest_bytes =
        serde_json::to_vec_pretty(&manifest).map_err(|e| format!("快照清单序列化失败：{e}"))?;
    let manifest_path = destination.join(MANIFEST_FILE);
    let mut file = File::create(&manifest_path).map_err(|e| format!("快照清单创建失败：{e}"))?;
    file.write_all(&manifest_bytes)
        .map_err(|e| format!("快照清单写入失败：{e}"))?;
    file.sync_all()
        .map_err(|e| format!("快照清单持久化失败：{e}"))?;

    let read_back = fs::read(&manifest_path).map_err(|e| format!("快照清单回读失败：{e}"))?;
    let parsed: SessionSnapshotManifest =
        serde_json::from_slice(&read_back).map_err(|e| format!("快照清单回读解析失败：{e}"))?;
    if parsed != manifest {
        return Err("快照清单写入后核验不一致".to_string());
    }
    verify_snapshot_files(destination, &manifest)?;
    Ok(manifest)
}

/// Ensure every live session row in the snapshot database has a matching JSONL body.
fn verify_session_body_coverage(
    database_path: &Path,
    projects_root: &Path,
    session_bodies: &[SnapshotFile],
) -> Result<(), String> {
    let connection = rusqlite::Connection::open_with_flags(
        database_path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
    )
    .map_err(|e| format!("快照数据库无法读取会话索引：{e}"))?;
    let has_sessions: bool = connection
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions')",
            [],
            |row| row.get(0),
        )
        .map_err(|e| format!("快照数据库结构检查失败：{e}"))?;
    if !has_sessions {
        return Err("WorkBuddy 数据库缺少 sessions 表，无法确认会话正文完整性".to_string());
    }

    let columns = {
        let mut statement = connection
            .prepare("PRAGMA table_info(sessions)")
            .map_err(|e| format!("读取 sessions 表结构失败：{e}"))?;
        let rows = statement
            .query_map([], |row| row.get::<_, String>(1))
            .map_err(|e| format!("读取 sessions 表字段失败：{e}"))?;
        rows.collect::<Result<std::collections::HashSet<_>, _>>()
            .map_err(|e| format!("解析 sessions 表字段失败：{e}"))?
    };
    if !columns.contains("id") || !columns.contains("deleted_at") {
        return Err(
            "WorkBuddy sessions 表缺少 id 或 deleted_at 字段，无法确认会话正文完整性".to_string(),
        );
    }

    let mut body_ids = std::collections::HashSet::new();
    for body in session_bodies {
        let relative = Path::new(&body.path)
            .strip_prefix("projects")
            .map_err(|_| format!("快照正文路径不在 projects 目录内：{}", body.path))?;
        let expected_id = Path::new(&body.path)
            .file_stem()
            .and_then(|stem| stem.to_str())
            .ok_or_else(|| format!("无法解析会话正文文件名：{}", body.path))?;
        if !body_ids.insert(expected_id.to_string()) {
            return Err(format!("快照中存在重复会话正文 ID：{expected_id}"));
        }
        verify_jsonl_session_identity(&projects_root.join(relative), expected_id)?;
    }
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
            "快照不完整：数据库中有 {missing} 条未删除会话缺少对应 JSONL 正文"
        ));
    }
    Ok(())
}

/// Verify every JSONL record belongs to the conversation identified by its filename.
fn verify_jsonl_session_identity(path: &Path, expected_id: &str) -> Result<(), String> {
    let file = File::open(path).map_err(|e| format!("会话正文无法打开：{}：{e}", path.display()))?;
    let reader = BufReader::new(file);
    let mut records = 0usize;
    for (index, line) in reader.lines().enumerate() {
        let line = line.map_err(|e| {
            format!("读取会话正文失败：{} 第 {} 行：{e}", path.display(), index + 1)
        })?;
        if line.trim().is_empty() {
            continue;
        }
        let value: serde_json::Value = serde_json::from_str(&line).map_err(|e| {
            format!("会话正文 JSON 格式错误：{} 第 {} 行：{e}", path.display(), index + 1)
        })?;
        let actual_id = value.get("sessionId").and_then(serde_json::Value::as_str);
        if actual_id != Some(expected_id) {
            return Err(format!(
                "会话正文身份不匹配：{} 第 {} 行，文件 ID 为 {}，正文 sessionId 为 {}",
                path.display(),
                index + 1,
                expected_id,
                actual_id.unwrap_or("<missing>")
            ));
        }
        records += 1;
    }
    if records == 0 {
        return Err(format!("会话正文为空：{}", path.display()));
    }
    Ok(())
}

fn copy_project_tree(
    source: &Path,
    target: &Path,
    package_root: &Path,
    files: &mut Vec<SnapshotFile>,
) -> Result<(), String> {
    let entries = fs::read_dir(source).map_err(|e| format!("读取 projects 目录失败：{e}"))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("读取 projects 项失败：{e}"))?;
        let file_type = entry
            .file_type()
            .map_err(|e| format!("读取文件类型失败：{e}"))?;
        if file_type.is_symlink() {
            return Err(format!("快照拒绝符号链接：{}", entry.path().display()));
        }
        let source_path = entry.path();
        let target_path = target.join(entry.file_name());
        if file_type.is_dir() {
            fs::create_dir(&target_path).map_err(|e| format!("创建快照目录失败：{e}"))?;
            copy_project_tree(&source_path, &target_path, package_root, files)?;
        } else if file_type.is_file() {
            if source_path.extension().is_some_and(|ext| ext == "jsonl") {
                let package_relative = target_path
                    .strip_prefix(package_root)
                    .map_err(|_| "会话正文路径越出快照目录")?;
                let normalized = normalize_relative_path(package_relative)?;
                copy_streamed(&source_path, &target_path)?;
                files.push(describe_file(package_root, &normalized)?);
            }
        }
    }
    Ok(())
}

fn normalize_relative_path(path: &Path) -> Result<String, String> {
    if path.as_os_str().is_empty() || path.is_absolute() {
        return Err("快照路径无效".to_string());
    }
    let mut parts = Vec::new();
    for component in path.components() {
        match component {
            Component::Normal(part) => parts.push(part.to_str().ok_or("快照路径不是有效 UTF-8")?),
            _ => return Err("快照路径包含不安全组件".to_string()),
        }
    }
    if parts.is_empty() {
        return Err("快照路径为空".to_string());
    }
    Ok(parts.join("/"))
}

fn copy_streamed(source: &Path, destination: &Path) -> Result<(), String> {
    let mut input = File::open(source).map_err(|e| format!("会话正文读取失败：{e}"))?;
    let mut output = File::create(destination).map_err(|e| format!("会话正文快照创建失败：{e}"))?;
    let mut buffer = [0u8; 1024 * 1024];
    loop {
        let count = input
            .read(&mut buffer)
            .map_err(|e| format!("会话正文读取失败：{e}"))?;
        if count == 0 {
            break;
        }
        output
            .write_all(&buffer[..count])
            .map_err(|e| format!("会话正文快照写入失败：{e}"))?;
    }
    output
        .sync_all()
        .map_err(|e| format!("会话正文快照持久化失败：{e}"))?;
    Ok(())
}

fn describe_file(root: &Path, relative: &str) -> Result<SnapshotFile, String> {
    let relative_path = Path::new(relative);
    let normalized = normalize_relative_path(relative_path)?;
    let path = root.join(relative_path);
    let metadata = fs::symlink_metadata(&path).map_err(|e| format!("快照文件不存在：{e}"))?;
    if !metadata.is_file() || metadata.file_type().is_symlink() {
        return Err(format!("快照文件类型无效：{relative}"));
    }
    let mut file = File::open(&path).map_err(|e| format!("快照文件读取失败：{e}"))?;
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 1024 * 1024];
    loop {
        let count = file
            .read(&mut buffer)
            .map_err(|e| format!("快照文件读取失败：{e}"))?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
    }
    Ok(SnapshotFile {
        path: normalized,
        size: metadata.len(),
        sha256: session_link::to_hex(&hasher.finalize()),
    })
}

fn verify_snapshot_files(root: &Path, manifest: &SessionSnapshotManifest) -> Result<(), String> {
    if manifest.format != "workbuddy-shift-session-snapshot"
        || manifest.format_version != SNAPSHOT_FORMAT
        || manifest.source_product != "WorkBuddy Shift"
    {
        return Err("不支持的快照格式或来源产品".to_string());
    }
    if manifest.database.path != DATABASE_FILE {
        return Err("快照数据库路径不符合格式约定".to_string());
    }
    let mut seen = std::collections::HashSet::new();
    for (index, item) in std::iter::once(&manifest.database)
        .chain(manifest.session_bodies.iter())
        .enumerate()
    {
        let normalized = normalize_relative_path(Path::new(&item.path))?;
        if index > 0 && (!normalized.starts_with("projects/") || !normalized.ends_with(".jsonl")) {
            return Err("会话正文路径不在 projects JSONL 白名单内".to_string());
        }
        if normalized != item.path || !seen.insert(normalized.clone()) {
            return Err("快照清单存在非规范或重复路径".to_string());
        }
        let actual = describe_file(root, &normalized)?;
        if actual.size != item.size || actual.sha256 != item.sha256 {
            return Err(format!("快照文件核验失败：{}", item.path));
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_absolute_and_parent_paths() {
        assert!(normalize_relative_path(Path::new("/tmp/session.jsonl")).is_err());
        assert!(normalize_relative_path(Path::new("../session.jsonl")).is_err());
        assert!(normalize_relative_path(Path::new("projects/../session.jsonl")).is_err());
    }

    #[test]
    fn accepts_normal_relative_paths() {
        assert_eq!(
            normalize_relative_path(Path::new("projects/workspace/session.jsonl")).unwrap(),
            "projects/workspace/session.jsonl"
        );
    }

    #[test]
    fn verifies_manifest_digest_and_rejects_tampering() {
        let root = std::env::temp_dir().join(format!("wb-shift-snapshot-test-{}", Uuid::new_v4()));
        fs::create_dir_all(root.join("projects/workspace")).unwrap();
        fs::write(root.join(DATABASE_FILE), b"sqlite-snapshot-placeholder").unwrap();
        fs::write(
            root.join("projects/workspace/session.jsonl"),
            b"{\"sessionId\":\"s1\"}\n",
        )
        .unwrap();

        let manifest = SessionSnapshotManifest {
            format: "workbuddy-shift-session-snapshot".to_string(),
            format_version: SNAPSHOT_FORMAT,
            snapshot_id: Uuid::new_v4().to_string(),
            source_product: "WorkBuddy Shift".to_string(),
            source_variant: "Cn".to_string(),
            source_uid: None,
            created_at: 1,
            database: describe_file(&root, DATABASE_FILE).unwrap(),
            session_bodies: vec![describe_file(&root, "projects/workspace/session.jsonl").unwrap()],
        };
        assert!(verify_snapshot_files(&root, &manifest).is_ok());

        fs::write(root.join("projects/workspace/session.jsonl"), b"tampered").unwrap();
        assert!(verify_snapshot_files(&root, &manifest).is_err());
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn session_body_coverage_rejects_missing_or_mismatched_live_jsonl() {
        let root = std::env::temp_dir().join(format!("wb-shift-coverage-test-{}", Uuid::new_v4()));
        let projects = root.join("projects/workspace");
        fs::create_dir_all(&projects).unwrap();
        let database = root.join(DATABASE_FILE);
        let connection = rusqlite::Connection::open(&database).unwrap();
        connection
            .execute_batch(
                "CREATE TABLE sessions (id TEXT NOT NULL, deleted_at INTEGER);
                 INSERT INTO sessions (id, deleted_at) VALUES ('present', NULL);
                 INSERT INTO sessions (id, deleted_at) VALUES ('missing', NULL);
                 INSERT INTO sessions (id, deleted_at) VALUES ('deleted', 1);",
            )
            .unwrap();
        drop(connection);

        fs::write(
            projects.join("present.jsonl"),
            b"{\\"type\\":\\"user\\",\\"sessionId\\":\\"present\\"}\\n",
        )
        .unwrap();
        let present = SnapshotFile {
            path: "projects/workspace/present.jsonl".to_string(),
            size: 0,
            sha256: String::new(),
        };
        let error = verify_session_body_coverage(
            &database,
            &root.join("projects"),
            &[present.clone()],
        )
        .unwrap_err();
        assert!(error.contains("缺少对应 JSONL 正文"));

        fs::write(
            projects.join("missing.jsonl"),
            b"{\\"type\\":\\"assistant\\",\\"sessionId\\":\\"missing\\"}\\n",
        )
        .unwrap();
        let complete = vec![
            present.clone(),
            SnapshotFile {
                path: "projects/workspace/missing.jsonl".to_string(),
                size: 0,
                sha256: String::new(),
            },
        ];
        assert!(verify_session_body_coverage(
            &database,
            &root.join("projects"),
            &complete
        )
        .is_ok());

        fs::write(
            projects.join("missing.jsonl"),
            b"{\\"type\\":\\"assistant\\",\\"sessionId\\":\\"wrong-id\\"}\\n",
        )
        .unwrap();
        let error = verify_session_body_coverage(
            &database,
            &root.join("projects"),
            &complete,
        )
        .unwrap_err();
        assert!(error.contains("身份不匹配"));
        let _ = fs::remove_dir_all(root);
    }

    #[test]
    fn manifest_only_allows_database_and_project_jsonl_paths() {
        let root =
            std::env::temp_dir().join(format!("wb-shift-snapshot-path-test-{}", Uuid::new_v4()));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join(DATABASE_FILE), b"db").unwrap();
        fs::write(root.join("secret.txt"), b"not a session").unwrap();
        let manifest = SessionSnapshotManifest {
            format: "workbuddy-shift-session-snapshot".to_string(),
            format_version: SNAPSHOT_FORMAT,
            snapshot_id: Uuid::new_v4().to_string(),
            source_product: "WorkBuddy Shift".to_string(),
            source_variant: "Cn".to_string(),
            source_uid: None,
            created_at: 1,
            database: describe_file(&root, DATABASE_FILE).unwrap(),
            session_bodies: vec![describe_file(&root, "secret.txt").unwrap()],
        };
        assert!(verify_snapshot_files(&root, &manifest).is_err());
        let _ = fs::remove_dir_all(root);
    }
}
