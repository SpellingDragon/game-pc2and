// Read-only crossread probe for localization override packs.
//
// It links the CrySirror reader crates directly: `Xp3` is the
// `kirikiri/xp3` archive format plugin, and `text_stream::decode_auto` is the
// decoder KiriKiri's storage layer wraps (`crysirror-krkr::storage::decode_text`).
// No engine source is modified; the crate is built in a throwaway workspace.
use std::sync::Arc;

use crysirror_core::{service::MemoryAssetReader, state::ClientId};
use crysirror_formats_arc::Xp3;
use crysirror_resource::{text_stream::decode_auto, ArchiveFormat, DecodeContext};

fn main() -> anyhow::Result<()> {
    let path = std::env::args().nth(1).expect("usage: crossread <archive>");
    let bytes = std::fs::read(&path)?;
    let source = Arc::new(MemoryAssetReader(bytes.into()));
    let context = DecodeContext::new(ClientId(1));
    let archive = Xp3.open(source, &context)?;
    let entries = archive.entries();
    anyhow::ensure!(!entries.is_empty(), "archive has no entries");
    for entry in entries {
        let reader = archive.open(entry.id, &context)?;
        let data = crysirror_resource::read_all(reader.as_ref(), 64 * 1024 * 1024)?;
        anyhow::ensure!(
            data.len() as u64 == entry.size,
            "entry size mismatch: {}",
            entry.path
        );
        if entry.path.to_ascii_lowercase().ends_with(".ks") {
            let text = decode_auto(&data, 64 * 1024 * 1024)?;
            anyhow::ensure!(!text.is_empty(), "empty script: {}", entry.path);
        }
        println!("{} {} {}", entry.id, entry.path, data.len());
    }
    Ok(())
}
