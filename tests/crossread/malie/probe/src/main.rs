//! Read-only Malie cross-read probe.
//!
//! Opens a generated override pack through CrySirror's Malie LIBP archive
//! reader, lists every member and decodes its text with the shipped
//! `decode_text` channel (UTF-16LE BOM -> UTF-8 -> Shift-JIS). It never writes
//! to the archive and never touches the game tree.
use anyhow::{bail, Context, Result};
use crysirror_core::{
    service::{AssetReader, MemoryAssetReader},
    state::ClientId,
};
use crysirror_resource::{read_all, DecodeContext};
use std::{env, fs, process::ExitCode, sync::Arc};

const MAX_PACK_BYTES: u64 = 512 * 1024 * 1024;
const MAX_ENTRY_BYTES: u64 = 64 * 1024 * 1024;

fn decode_text(bytes: &[u8]) -> (String, &'static str) {
    if bytes.starts_with(&[0xff, 0xfe]) {
        let units: Vec<u16> = bytes[2..]
            .chunks_exact(2)
            .map(|c| u16::from_le_bytes([c[0], c[1]]))
            .collect();
        return (String::from_utf16_lossy(&units), "utf-16le");
    }
    match std::str::from_utf8(bytes) {
        Ok(text) => (text.trim_start_matches('\u{feff}').to_owned(), "utf-8"),
        Err(_) => (
            encoding_rs::SHIFT_JIS.decode(bytes).0.into_owned(),
            "shift_jis",
        ),
    }
}

fn probe(path: &str) -> Result<serde_json::Value> {
    let meta = fs::metadata(path).with_context(|| format!("override pack missing: {path}"))?;
    if meta.len() > MAX_PACK_BYTES {
        bail!("override pack exceeds the read budget: {path}");
    }
    let bytes = fs::read(path).with_context(|| format!("override pack unreadable: {path}"))?;
    let source: Arc<dyn AssetReader> = Arc::new(MemoryAssetReader(bytes.into()));
    let context = DecodeContext::new(ClientId(1));
    let format = crysirror_formats_arc::legacy_archive("malie/libp")
        .context("CrySirror Malie LIBP reader unavailable")?;
    let archive = format
        .open(source, &context)
        .context("CrySirror Malie LIBP reader rejected the override pack")?;
    let mut entries = Vec::new();
    let mut texts = Vec::new();
    for entry in archive.entries() {
        let reader = archive
            .open(entry.id, &context)
            .with_context(|| format!("Malie member {:?} cannot be opened", entry.path))?;
        let data = read_all(reader.as_ref(), MAX_ENTRY_BYTES)
            .with_context(|| format!("Malie member {:?} exceeds the read budget", entry.path))?;
        let (text, encoding) = decode_text(&data);
        entries.push(serde_json::json!({
            "path": entry.path,
            "size": data.len(),
        }));
        texts.push(serde_json::json!({
            "path": entry.path,
            "encoding": encoding,
            "text": text,
        }));
    }
    if entries.is_empty() {
        bail!("CrySirror Malie LIBP reader found no members");
    }
    Ok(serde_json::json!({
        "format": "malie/libp",
        "entries": entries,
        "texts": texts,
    }))
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.len() != 1 {
        eprintln!("usage: malie-crossread <override.pack>");
        return ExitCode::FAILURE;
    }
    match probe(&args[0]) {
        Ok(value) => match serde_json::to_string_pretty(&value) {
            Ok(text) => {
                println!("{text}");
                ExitCode::SUCCESS
            }
            Err(error) => {
                eprintln!("malie-crossread: cannot encode report: {error}");
                ExitCode::FAILURE
            }
        },
        Err(error) => {
            eprintln!("malie-crossread: {error:#}");
            ExitCode::FAILURE
        }
    }
}
