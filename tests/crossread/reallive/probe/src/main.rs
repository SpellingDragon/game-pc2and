//! Read-only cross-read probe: decode a RealLive override with the CrySirror
//! RealLive reader.
//!
//! The probe compiles the reader's own VM modules (`nls`, `compression`,
//! `expr`, `bytecode`, `scenario`, `archive`) from the CrySirror tree; it adds
//! only the file-system walk that the engine adapter performs on boot. A path
//! is accepted as an override directory (loose `SEENnnnn.TXT` scenes, with the
//! original `Seen.txt` when present), a single scenario, or a `Seen.txt`
//! archive. Success means every scenario decompressed, every bytecode element
//! decoded and every jump target resolved to an element boundary.

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::ExitCode;

use anyhow::{anyhow, ensure, Context, Result};

mod vm {
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/nls.rs"]
    pub mod nls;
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/compression.rs"]
    pub mod compression;
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/expr.rs"]
    pub mod expr;
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/bytecode.rs"]
    pub mod bytecode;
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/scenario.rs"]
    pub mod scenario;
    #[path = "@CRYSIRROR@/crates/crysirror-reallive/src/vm/archive.rs"]
    pub mod archive;
}

use vm::archive::Archive;
use vm::bytecode::Element;
use vm::nls::Nls;
use vm::scenario::Scenario;

const SCENE_HEADER_SIZE: u32 = 0x1d0;

fn main() -> ExitCode {
    let path = std::env::args().nth(1);
    match run(path) {
        Ok(summary) => {
            println!("{summary}");
            ExitCode::SUCCESS
        }
        Err(error) => {
            eprintln!("crossread-reallive: {error:#}");
            ExitCode::FAILURE
        }
    }
}

fn run(path: Option<String>) -> Result<String> {
    let path = PathBuf::from(path.ok_or_else(|| {
        anyhow!("usage: reallive-crossread <override-dir|scenario|Seen.txt>")
    })?);
    ensure!(path.exists(), "path does not exist: {}", path.display());
    if path.is_dir() {
        read_directory(&path)
    } else {
        let data = fs::read(&path).with_context(|| format!("read {}", path.display()))?;
        if data.len() >= 4 && u32::from_le_bytes(data[0..4].try_into().expect("4")) == SCENE_HEADER_SIZE
        {
            let text = parse_scenario(&data)?;
            Ok(format!("scenario elements={text}"))
        } else {
            parse_archive(data, BTreeMap::new())
        }
    }
}

fn read_directory(dir: &Path) -> Result<String> {
    let mut loose = BTreeMap::new();
    let mut archive = Vec::new();
    for entry in fs::read_dir(dir).with_context(|| format!("list {}", dir.display()))? {
        let entry = entry?;
        if !entry.path().is_file() {
            continue;
        }
        let name = entry.file_name().to_string_lossy().to_ascii_uppercase();
        if name == "SEEN.TXT" {
            archive = fs::read(entry.path())?;
            continue;
        }
        if name.len() == 12 && name.starts_with("SEEN") && name.ends_with(".TXT") {
            let number: i32 = name[4..8]
                .parse()
                .with_context(|| format!("scene number in {name}"))?;
            loose.insert(number, fs::read(entry.path())?);
        }
    }
    ensure!(
        !archive.is_empty() || !loose.is_empty(),
        "directory holds neither Seen.txt nor SEENnnnn.TXT scenes: {}",
        dir.display()
    );
    parse_archive(archive, loose)
}

fn parse_archive(data: Vec<u8>, loose: BTreeMap<i32, Vec<u8>>) -> Result<String> {
    // Adapter boot: the configured encoding is Shift-JIS, then an RLdev
    // metadata block upgrades the whole archive once one scenario names it.
    let archive = Archive::from_parts(data.clone(), loose.clone(), "", Nls::Sjis)?;
    let nls = archive.probable_encoding().unwrap_or(Nls::Sjis);
    let archive = Archive::from_parts(data, loose, "", nls)?;
    let numbers: Vec<i32> = archive.numbers().collect();
    ensure!(!numbers.is_empty(), "archive contains no scenarios");
    let mut elements = 0usize;
    let mut gbk_scenes = 0usize;
    let mut sample = Vec::new();
    for number in numbers {
        let scenario = archive
            .scenario(number)
            .with_context(|| format!("parse SEEN{number:04}"))?;
        elements += scenario.script.elements.len();
        if scenario.nls == Nls::Gbk {
            gbk_scenes += 1;
            if sample.len() < 3 {
                for element in &scenario.script.elements {
                    if let Element::Textout(raw) = element {
                        let text = Element::text(raw, scenario.nls);
                        if !text.is_empty() && sample.len() < 3 {
                            sample.push(scenario.nls.decode(&text));
                        }
                    }
                }
            }
        }
    }
    ensure!(elements > 0, "archive scenarios carry no bytecode");
    let sample: Vec<String> = sample.into_iter().map(|text| format!("{text:?}")).collect();
    Ok(format!(
        "scenes={} elements={} encoding={} gbk_scenes={} sample=[{}]",
        archive.numbers().count(),
        elements,
        nls,
        gbk_scenes,
        sample.join(", ")
    ))
}

fn parse_scenario(data: &[u8]) -> Result<usize> {
    // A single loose scene is what the engine reads: its own metadata decides
    // the encoding, GBK is only the fallback for translated scenes.
    let scenario = Scenario::parse(0, data, None, Nls::Gbk).context("parse scenario")?;
    ensure!(!scenario.script.elements.is_empty(), "scenario carries no bytecode");
    Ok(scenario.script.elements.len())
}
