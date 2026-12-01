// Read-only crossread probe for Siglus scene packs.
//
// It links the CrySirror Siglus reader directly: `ScenePck::load_lazy_from_bytes`
// is the container loader the VM calls on boot (`tnm_reload_scene_pck`) and
// `SceneStream::get_string` is the text-table reader the lexer uses for
// CD_TEXT operands.  Decode material comes from the crate's own bootstrap
// policy (`decode_material::apply_defaults` -> `keys::SCENE_KEY`) plus the
// project's optional key.toml, i.e. the same options `from_project_dir` builds,
// without touching the capability filesystem.  No engine source is modified;
// the crate is built in a throwaway workspace.
use std::path::{Path, PathBuf};

use crysirror_siglus_vm::decode_material;
use crysirror_siglus_vm::key_toml;
use crysirror_siglus_vm::scene_pck::{PackScnHeader, ScenePck, ScenePckDecodeOptions};
use crysirror_siglus_vm::scene_stream::SceneStream;

fn main() {
    let path = match std::env::args().nth(1) {
        Some(value) => PathBuf::from(value),
        None => {
            eprintln!("usage: siglus-crossread <Scene.pck|Scene-loc.pck>");
            std::process::exit(2);
        }
    };
    match read(&path) {
        Ok(report) => println!("{report}"),
        Err(error) => {
            eprintln!("siglus-crossread: {error:#}");
            std::process::exit(1);
        }
    }
}

fn decode_options(project: &Path) -> anyhow::Result<ScenePckDecodeOptions> {
    let key_path = project.join("key.toml");
    let text = if key_path.is_file() {
        std::fs::read_to_string(&key_path)?
    } else {
        String::new()
    };
    let mut material = key_toml::parse_key_toml(&text)?;
    decode_material::apply_defaults(&mut material);
    Ok(ScenePckDecodeOptions {
        exe_angou_element: material.exe_key16.map(|key| key.to_vec()),
        easy_angou_code: material.scene_angou_code.clone(),
        string_encryption_override: material.override_string_encryption,
    })
}

fn read(path: &PathBuf) -> anyhow::Result<String> {
    let project = path
        .parent()
        .ok_or_else(|| anyhow::anyhow!("{} has no parent directory", path.display()))?;
    let options = decode_options(project)?;
    let bytes = std::fs::read(path)?;

    let header = PackScnHeader::read(&bytes, 0, bytes.starts_with(b"pack_scn"))?;
    anyhow::ensure!(
        header.scn_data_exe_angou_mod == 0 || options.exe_angou_element.is_some(),
        "scene pack requires executable decode material; no key.toml key present"
    );
    let compressed = header.original_source_header_size > 0;
    let pack = ScenePck::load_lazy_from_bytes(bytes, &options)?;

    let declared = pack.header.scn_data_cnt.max(0) as usize;
    let scene_count = if declared > 0 {
        declared
    } else {
        pack.header.scn_data_index_cnt.max(0) as usize
    };
    anyhow::ensure!(scene_count > 0, "scene pack declares no scenes");

    let mut scenes = Vec::new();
    let mut text_total = 0usize;
    for scene_no in 0..scene_count {
        let chunk = pack.scn_data_slice(scene_no)?;
        if chunk.is_empty() {
            continue;
        }
        let stream = SceneStream::new_with_string_codec(chunk.as_ref(), pack.string_codec)?;
        anyhow::ensure!(
            stream.header.scn_size > 0,
            "scene {scene_no} carries no bytecode"
        );
        let count = stream.header.str_cnt.max(0) as usize;
        let mut strings = Vec::with_capacity(count);
        for string_id in 0..count {
            strings.push(stream.get_string(string_id)?);
        }
        text_total += strings.len();
        scenes.push(serde_json::json!({
            "scene": scene_no,
            "name": pack.find_scene_name(scene_no),
            "strings": strings,
        }));
    }
    anyhow::ensure!(!scenes.is_empty(), "scene pack holds no scene chunks");
    anyhow::ensure!(text_total > 0, "scene pack holds no text units");

    Ok(serde_json::json!({
        "reader": "crysirror-siglus-vm",
        "path": path.display().to_string(),
        "compressed": compressed,
        "string_codec": format!("{:?}", pack.string_codec),
        "scenes": scenes,
    })
    .to_string())
}
