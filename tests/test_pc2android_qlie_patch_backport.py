"""QLIE pipeline hardening patch backport anchors (D6 frozen names).

The five patch stages reproduce the QLIE pipeline hardening (presentation ->
save_restore -> pacing -> determinism -> final_sync) on a clean CrySirror tree
that already carries the eight legacy QLIE patches. The fixture below is that
tree's patch surface: the upstream target strings each replacement matches.
TestEquivalence pins the stronger property: the full chain on a real clean
upstream is byte-identical to the tested tree (CRYSIRROR_CLONE).
"""
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills/pc2android/scripts/pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)

FUNCTIONS = (
    'patch_crysirror_qlie_presentation',
    'patch_crysirror_qlie_save_restore',
    'patch_crysirror_qlie_pacing',
    'patch_crysirror_qlie_determinism',
)
MARKERS = (
    'CRYSIRROR_QLIE_PRESENTATION_MARKER',
    'CRYSIRROR_QLIE_SAVE_RESTORE_MARKER',
    'CRYSIRROR_QLIE_PACING_MARKER',
    'CRYSIRROR_QLIE_DETERMINISM_MARKER',
)

_ADAPTER = r'''
    hit_bounds: Option<[f32; 4]>,
    hit_world_space: bool,
    hit_mask: Option<crysirror_scene::ui::WidgetHitMask>,

    hit_mask_key: Option<String>,
    hit_mask_plane_key: Option<String>,
    hit_mask_sources: BTreeMap<String, crysirror_scene::ui::WidgetHitMask>,
    hit_mask_bounds: Option<[f32; 4]>,
    draw_images: BTreeMap<(usize, usize, usize), render::DrawImage>,

    system_root: bool,
    system_input_active: bool,
    game_pause_ms: Option<u64>,
    paused_random: Option<animation_clock::RandomTable>,
    client: ClientId,

            system_root: false,
            system_input_active: false,
            game_pause_ms: None,
            paused_random: None,

        bail!("QLIE movie resource absent: {name} relative to {}", m.frame.path)
    }

                    }
                    return Ok(VmYield::Halted);

        if self.halt_requested {
            return Ok(VmYield::Halted);

    registry.register("qlie", Arc::new(Factory))
}
'''
_ANIMATED_TRANSITION = r'''
            if !self.capture_scene(h, commands, priority)? {
'''
_ANIMATION_CLOCK = r'''
    cursor: usize,
}
impl RandomTable {
    pub(super) fn new(mut seed: u32) -> Self {
        let mut words = Box::new([0; 1024]);
        for word in words.iter_mut() {
            seed = seed.wrapping_mul(134775813).wrapping_add(1);
            *word = ((u64::from(seed) * 0x7fffffff) >> 32) as u32;
        }
        Self { words, cursor: 0 }
    }
    pub(super) fn sample(&mut self, range: i64) -> i64 {
        self.cursor = (self.cursor + 1) & 1023;

        let value = i64::from(self.words[self.cursor]) % range.abs();

                    self.tracks[index].delay = random.sample(value(53)?.saturating_mul(scale));
'''
_CAPTURE = r'''
impl QlieVm {

    ) -> Result<bool> {

            .filter(|o| o.thread == self.host_thread && o.visible && o.position[2] <= priority)

            o.created && o.thread == self.host_thread && o.visible && o.position[2] <= priority

        let mut ids = vec![self.root_layer_for(self.host_thread)];

            .filter(|o| o.thread == self.host_thread && o.created)

            o.thread == self.host_thread
'''
_OBJECTS = r'''
        super::render::release_draw_images(h, self.client, &o)?;
        if o.kind == "bar" {

                // rotation x/y/z in degrees, priority), sampled from the layer.
                "?p4" if kind != "snd" => {
                    let o = &self.objects[&id];
                    let mut pose = [o.position[0], o.position[1], 0, 100, 100, 100, 0, 0, 0, o.position[2]];
                    if o.created {
                        let layer: serde_json::Value = serde_json::from_slice(
                            &h.query_engine(self.client, EngineQuery::Layer(o.layer))?,
                        )?;
                        let f = |v: &serde_json::Value, d: f64| v.as_f64().unwrap_or(d);
                        let t = &layer["transform"];
                        pose[0] = f(&layer["rect"][0], pose[0] as f64).round() as i32;
                        pose[1] = f(&layer["rect"][1], pose[1] as f64).round() as i32;
                        pose[2] = f(&t["z"], 0.).round() as i32;
                        pose[3] = (f(&t["scale_x"], 1.) * 100.).round() as i32;
                        pose[4] = (f(&t["scale_y"], 1.) * 100.).round() as i32;
                        pose[5] = (f(&t["scale_z"], 1.) * 100.).round() as i32;
                        pose[6] = f(&t["rotate_x"], 0.).to_degrees().round() as i32;
                        pose[7] = f(&t["rotate_y"], 0.).to_degrees().round() as i32;
                        pose[8] = f(&t["rotate"], 0.).to_degrees().round() as i32;
                    }
                    for (i, v) in pose.into_iter().enumerate() {

                    for (i, value) in self.objects[&id].position.into_iter().enumerate() {
'''
_BAR = r'''
                let o = &self.objects[id];
                let mut position = o.position;
                if o.created {
                    let layer: serde_json::Value = serde_json::from_slice(
                        &h.query_engine(self.client, EngineQuery::Layer(o.layer))?,
                    )?;
                    position[0] =
                        layer["rect"][0].as_f64().context("QLIE position query X")? as i32;
                    position[1] =
                        layer["rect"][1].as_f64().context("QLIE position query Y")? as i32;
                }
                for (i, value) in position.into_iter().enumerate() {
'''
_POINTER_PICK = r'''
        let rect = if o.hit_world_space {
            bounds
        } else {
            let origin = self.layer_point(h, id, [0., 0.])?;
            [bounds[0] + origin[0], bounds[1] + origin[1], bounds[2], bounds[3]]
        };
        Ok(match &o.hit_mask {
            Some(mask) => mask.hit(x, y, rect),
            None => {
                let (x, y) = (x as f32, y as f32);
                x >= rect[0] && y >= rect[1] && x < rect[0] + rect[2] && y < rect[1] + rect[3]
'''
_RENDER = r'''
};


}
struct Traversal<'a> {

    client: ClientId,
    object: &'a mut Object,

            let node=if let Some(node)=self.object.published_children.iter()
                .find(|node|node["id"].as_u64()==Some(u64::from(id))) {node.clone()}
            else {serde_json::from_slice(&self.host.query_engine(self.client,EngineQuery::Layer(id))?)?};

        let transform=crysirror_scene::layer::SpriteTransform{
            scale_x:scale[0],scale_y:scale[1],scale_z:sample.scale_z/100.,
            pivot_x:pivot[0],pivot_y:pivot[1],pivot_z:pivot[2],z:sample.z-pivot[2],
            rotate:sample.rotation.to_radians(),rotate_x:-sample.rotation_xy[0].to_radians(),
            rotate_y:-sample.rotation_xy[1].to_radians(),..Default::default()
        };
        Ok(frame.quad(&transform,[sample.position[0]-pivot[0],sample.position[1]-pivot[1]],
            [0.,0.,size[0],size[1]],self.canvas.map(|value|value as f32)))
    }
    fn collision_placeholder(&mut self, quad:[[f32;2];4]) -> Result<()> {
        let plane=crysirror_scene::ui::WidgetHitMask {
            size:[1,1],coverage:Arc::from([255u8]),threshold:1,
            strict_bounds:false,source_from_local:None,regions:Vec::new(),
        };
        if let Some((bounds,mask))=plane.projected_source(quad,[0.,0.,self.canvas[0]as f32,self.canvas[1]as f32])? {
            ensure!(self.collision_regions.len()<256,"QLIE collision region budget");
            self.collision_regions.push((bounds,mask));
        }
        Ok(())

                    let Some(mask) = self.object.hit_mask_job.as_mut().unwrap().1.try_take()? else {
                        self.collision_pending = true;
                        self.collision_placeholder(quad)?;
                        continue;

                    let bytes=self.object.hit_mask_sources.values().map(|plane|plane.coverage.len()).sum::<usize>();
                    ensure!(bytes.checked_add(mask.coverage.len()).is_some_and(|bytes|bytes<=128*1024*1024),"QLIE source coverage budget");

                        //coverage as this draw's successful collision result.
                        self.collision_pending = true;
                        self.collision_placeholder(quad)?;
                        continue;
                    }

        Ok(())
    }
}
fn member_message_surface(member:&resources::Member)->bool {

        let mut thumb_position = [
            ((track[0] - thumb[0]) as i32 / 2) as f32,
            ((track[1] - thumb[1]) as i32 / 2) as f32,
        ];
        thumb_position[axis] = center - minimum;
        let native_layer: serde_json::Value =
            serde_json::from_slice(&h.query_engine(vm.client, EngineQuery::Layer(layer))?)?;
        let x = native_layer["rect"][0]
            .as_f64()
            .context("QLIE scrollbar x")? as f32;
        let y = native_layer["rect"][1]
            .as_f64()
            .context("QLIE scrollbar y")? as f32;

        for (child_id, position, z, is_fill) in [
            (Some(track_id), [0., 0.], 0, false),
            (fill_id, [0., 0.], 5, true),
            (thumb_id, thumb_position, 10, false),

                .get_mut(&child_id)
                .context("QLIE scrollbar image child")?;
            object.position[2]=bar_priority.checked_add(z).context("QLIE scrollbar priority overflow")?;
            if !object.created {
                commands.push(json!({"op":"put","layer":{"id":object.layer,"parent":layer,"rect":[position[0],position[1],vm.config.canvas[0],vm.config.canvas[1]],"order":[z,0],"paint":{"kind":"group"}}}));
                commands.push(json!({"op":"set_depth","id":object.layer,"depth":null}));
                object.created = true;
            } else {
                commands.push(json!({"op":"set_parent","id":object.layer,"parent":layer}));
                commands.push(json!({"op":"set_rect","id":object.layer,"rect":[position[0],position[1],vm.config.canvas[0],vm.config.canvas[1]]}));
                commands.push(json!({"op":"set_order","id":object.layer,"order":[z,0]}));
                commands.push(json!({"op":"set_visible","id":object.layer,"visible":true}));
            }
            object.visible = true;
            if is_fill {
                let duration = object
                    .bundle
                    .as_ref()
                    .and_then(|b| b.animation.motions.get(object.motion))
                    .map(|m| m.duration_ms)
                    .unwrap_or(0);
                object.started = now;
                object.offset = (duration as f32 * normalized) as u64;
            }

        if !o.created || !o.visible || o.preparing {
            continue;

        let previous_hit = (o.hit_bounds, o.hit_mask.clone(), o.hit_world_space);
        let image_paths=o.images.iter().filter_map(|image|image.as_ref().map(|image|image.path.relative().to_owned())).collect::<BTreeSet<_>>();
        o.hit_mask_sources.retain(|path,_|image_paths.contains(path));

        let mut collision_sources = Vec::new();
        let collision_pass = o.bundle.is_some();
        if collision_pass {
            o.hit_bounds = None;
            o.hit_world_space = false;
        }
        let active = if let Some(bundle) = o.bundle.take() {

                client: vm.client,
                object: o,

                    client: vm.client,
                    object: o,

        if collision_pending {
            //A native collision pass publishes one complete table. A subset
            //whose sibling source is pending cannot replace a live gesture.
            if previous_hit.0.is_some() {
                o.hit_bounds = previous_hit.0;
                o.hit_mask = previous_hit.1;
                o.hit_world_space = previous_hit.2;
            } else if let Some((bounds,mask))=crysirror_scene::ui::WidgetHitMask::union(&collision_regions,
                [0.,0.,vm.config.canvas[0]as f32,vm.config.canvas[1]as f32])? {
                o.hit_bounds=Some(bounds);o.hit_mask=Some(mask);o.hit_world_space=true;
            }
        } else if collision_pass {
            o.hit_mask_job=None;
            let mask=crysirror_scene::ui::WidgetHitMask::union(&collision_regions,
                [0.,0.,vm.config.canvas[0]as f32,vm.config.canvas[1]as f32])?;
            if let Some((bounds,mask))=mask {
                o.hit_bounds=Some(bounds);o.hit_mask=Some(mask);o.hit_world_space=true;
                let key=serde_json::to_string(&collision_keys)?;
                if o.hit_mask_key.as_deref()!=Some(key.as_str()) {
                    o.hit_mask_key=Some(key);
                    let sources=serde_json::to_string(&collision_sources)?;
                    let property=if o.hit_mask_plane_key.as_deref()==Some(sources.as_str()) {
                        "prepared_hit_geometry_changed"
                    } else { "prepared_hit_mask_changed" };
                    o.hit_mask_plane_key=Some(sources);
                    o.properties.insert(property.into(),vec![Value::Int(1)]);
                }
            } else {
                o.hit_bounds=None;o.hit_mask=None;o.hit_mask_key=None;o.hit_mask_plane_key=None;

            let Some(bounds) = o.hit_bounds else {

            let layer: serde_json::Value =
                serde_json::from_slice(&h.query_engine(vm.client, EngineQuery::Layer(o.layer))?)?;
            let x = layer["rect"][0].as_f64().context("QLIE UI position X")?;
            let y = layer["rect"][1].as_f64().context("QLIE UI position Y")?;
            let rect = [
                bounds[0] + if o.hit_world_space {0.}else{x as f32},
                bounds[1] + if o.hit_world_space {0.}else{y as f32},
                bounds[2],
                bounds[3],
            ];

            o.ui_rect = Some(rect);
        }
    }
    if !commands.is_empty() || !ui.is_empty() {
        vm.submit(h, json!({"layers":commands,"ui":ui}))?;
    }
    Ok(())
}

                    }
                    let media = self.object.embedded_media.get_mut(&member.slot).unwrap();

pub(super) fn update(vm: &mut QlieVm, h: &mut dyn HostServices) -> Result<()> {
    let host_now = h.now_ms();

    let host_now = h.now_ms();
    let frozen_game_ms = vm.game_pause_ms;
    let mut frozen_random = vm.paused_random.clone();
    let input_thread = vm.input_thread();
    let widget_roots = [vm.root_layer_for(ThreadKind::Game), vm.root_layer_for(ThreadKind::System)];
    let mut commands = Vec::new();
    let mut ui = Vec::new();
    update_bars(vm, h, &mut commands, &mut ui)?;
    // Scrollbar part roots must exist before parts query their hierarchy.
    if !commands.is_empty() || !ui.is_empty() {
        vm.submit(
            h,
            json!({"layers":std::mem::take(&mut commands),"ui":std::mem::take(&mut ui)}),
        )?;
    }
    let channels: BTreeMap<u32, u32> = vm

        .collect();
    let message_alpha = vm
'''
_SAVE_METADATA = r'''
            if !self.install_save(h, m, bytes)? {
                self.save_job = None;
                m.result(0, Value::Int(0));
                return Ok(true);
            }
        }
        if !self.poll_rebuild(h)? {
            return Ok(false);
        }
        self.save_job = None;
        m.result(0, Value::Int(1));
        Ok(true)

enum SavePhase {
    Prepare(Box<Prepare>),

    Rebuild,
}

            let body = self.capture_state(h, m, flags)?;
            self.save_job = Some(SaveJob {
                owner: owner.clone(),
                phase: SavePhase::Prepare(Box::new(Prepare {
                    body,
                    mode: mode as u8,
                    clock: Some(h.begin_civil_time(self.client)?),
                    date: None,
                    want_thumbnail: flags & 8 == 0,
                    thumbnail_job: None,
                    thumbnail: None,
                })),

        );
        if let SavePhase::Prepare(_) = &self.save_job.as_ref().unwrap().phase {

                        storage.write_atomic(&path, &envelope)?;

            cancel.check()?;
            // 6E22A0 -> 560720 reduces the capture to ThumWidth/ThumHeight;

            Envelope::create(strings, date, jpeg, &body, key, mode)?.encode()

    /// every restored object's resources are reinstated; 0 if absent/invalid.
    pub(super) fn load_reader(

                    self.save_job = Some(SaveJob {
                        owner: owner.clone(),
                        phase: SavePhase::Rebuild,
                    });
                    if !self.install_save(h, m, bytes)? {
                        self.save_job = None;
                        m.result(0, Value::Int(0));
                        return Ok(true);

    /// False reports the native failed load (ResultInt 0) with a log entry.
    fn install_save(
        &mut self,
        h: &mut dyn HostServices,
        m: &mut Machine,
        bytes: Option<Vec<u8>>,
    ) -> Result<bool> {
        let Some(bytes) = bytes else {
            return Ok(false);
        };
        let key = self.save_key();
        let body = match Envelope::parse(&bytes, key).and_then(|e| e.decode_body(key)) {
            Ok(body) => body,
            Err(error) => {
                h.append_log(self.client, &format!("QLIE save load: {error:#}"))?;
                return Ok(false);
            }
        };
        if !body.starts_with(super::save_state::BODY_TAG) {
            let message =
                "QLIE save load: original-engine 6D5218 save body import is not implemented";
            h.append_log(self.client, message)?;
            eprintln!("CrySirror: {message}");
            return Ok(false);
        }
        self.begin_restore(h, m, &body)?;
        Ok(true)
'''
_SAVE_STATE = r'''
    overlay: Option<serde_json::Value>,
}

use crysirror_core::service::{AudioPreparePhase, AudioRequest};

    objects: BTreeMap<String, SavedObject>,

    memory: Option<Vec<StackEntry>>,
}
/// Objects whose resources and engine layers are being rebuilt after load.

    layers: BTreeMap<String, (Option<serde_json::Value>, Option<serde_json::Value>)>,
}

    colour: Option<[u8; 3]>,
}

    Sound,

}
impl QlieVm {

            }
            objects.insert(

                    },
                },

        }
        let memory = (flags & 1 != 0)

        body: &[u8],
    ) -> Result<()> {
        ensure!(body.len() <= BODY_LIMIT, "QLIE reader save body budget");
        let Some(json) = body.strip_prefix(BODY_TAG.as_slice()) else {
            bail!("QLIE original-engine 6D5218 save body import is not implemented");
        };
        let mut state: SavedState = serde_json::from_slice(json)?;

        ensure!(state.version == VERSION, "unsupported QLIE reader save version");
        ensure!(state.objects.len() <= 4096, "QLIE reader save object budget");
        // Logical identities are monotonic per session. Rename every saved
        // object/N so that it can never alias a live System object.

        // object/N so that it can never alias a live System object.
        let mut names = BTreeMap::new();
        for id in state.objects.keys().cloned().collect::<Vec<_>>() {
            if id.starts_with("object/") {

        let mut objects = BTreeMap::new();
        for (id, mut saved) in std::mem::take(&mut state.objects) {

            objects.insert(names.get(&id).cloned().unwrap_or(id), saved);

        m.restore_game_checkpoint(&serde_json::to_vec(&state.machine)?)?;
        // Retire the current game instance's objects and their device state.

        // Layer removal takes a whole subtree. Engine commands are batched,
        // so nested object roots are found from the pre-removal hierarchy.
        let removed: BTreeSet<u32> = current
            .iter()
            .filter_map(|id| self.objects.get(id))
            .filter(|o| o.created)
            .map(|o| o.layer)
            .collect();
        let mut nested = BTreeSet::new();
        for &layer in &removed {
            let mut cursor = layer;
            for _ in 0..64 {
                let Ok(bytes) = h.query_engine(
                    self.client,
                    crysirror_core::service::EngineQuery::Layer(cursor),
                ) else {
                    break;
                };
                let info: serde_json::Value = serde_json::from_slice(&bytes)?;
                let Some(parent) = info["parent"].as_u64().map(|p| p as u32) else {
                    break;
                };
                if removed.contains(&parent) {
                    nested.insert(layer);
                    break;
                }
                cursor = parent;
            }
        }

        let mut cameras = Vec::new();
        let mut layer_states = BTreeMap::new();
        for (id, saved) in objects {
            let layer = self.allocate_layer()?;

                group.layer = layer;

            }
            let has_asset = saved.asset.is_some() && !matches!(saved.kind.as_str(), "snd" | "theora");
            // Saves before positions were recorded re-arm only looped voices.
            let loops = saved
                .properties
                .get("save/sound_loops")
                .and_then(|v| v.first())
                .and_then(|v| v.integer().ok())
                .filter(|loops| *loops != 0 || saved.properties.contains_key("save/sound_position"));
            let present = saved.properties.contains_key("save/created")

            layer_states.insert(id.clone(), (saved.layer, saved.overlay));
            let o = Object {

                motion: saved.motion,
                started: game_now.saturating_sub(saved.age),
                offset: saved.offset,

                ..Default::default()
            };
            let kind = o.kind.clone();

            if has_asset {
                rebuild.push_back((id.clone(), Phase::Asset));
            } else if present {
                rebuild.push_back((id.clone(), Phase::Present));
            }
            if kind == "snd" && loops.is_some() {
                rebuild.push_back((id, Phase::Sound));
            }
        }

            layers: layer_states,
        });

    /// their native methods use. True once every object is presented.
    pub(super) fn poll_rebuild(&mut self, h: &mut dyn HostServices) -> Result<bool> {
        loop {
            let Some(rebuild) = self.rebuild.as_mut() else {
                return Ok(true);
            };
            let Some((id, phase)) = rebuild.pending.front().cloned() else {
                self.rebuild = None;
                return Ok(true);

            }
            let thread = self.host_thread;

            let step = self.rebuild_step(h, &id, phase);
            self.host_thread = thread;
            let Some(next) = step? else {
                return Ok(false);

            }
        }
    }
    /// None: still pending. Some(next): this phase completed.

        let o = &self.objects[id];
        let present = o.created_before_restore();

                        colour: o.colour,
                    };

                o.colour = stash.colour;
                Ok(Some(Some(Phase::Replacements)))

                    self.put_parent(h, id)?;

        }
    }
    /// camera_method's root layer, generator child and colour overlay.

    /// Capture the GameThread composition below `priority` for a thumbnail.
    /// The pixels stay engine-owned until the shared canvas image job ends.

            json!({"op":"copy_subtree","source":self.root_layer_for(ThreadKind::Game),"destination":canvas,"rect":[0,0,self.config.canvas[0],self.config.canvas[1]],"position":[0,0]}),
        ];

        let ready = self.capture_scene(h, commands, priority);

}
impl Object {
    fn created_before_restore(&self) -> bool {
        self.properties.contains_key("save/created")
            || self.properties.contains_key("save/message_created")
    }
}

    /// the GameThread resumes after the saving instruction.
    pub(super) fn capture_state(

    ) -> Result<Vec<u8>> {

        let machine: serde_json::Value = serde_json::from_slice(&m.game_checkpoint(on_game)?)?;

        let state = SavedState {
            version: VERSION,
            machine,
            host,
            objects,
            memory,
        };
        let mut out = BODY_TAG.to_vec();
        out.extend_from_slice(&serde_json::to_vec(&state)?);
        ensure!(out.len() <= BODY_LIMIT, "QLIE reader save body budget");
        Ok(out)

        self.entries.iter().find(|e| e.name == name)
    }
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SavedState {
'''
_SDAT = r'''
                    let bytes = self.system_data_bytes(m)?;
                    self.pool.spawn(move |cancel| {
                        cancel.check()?;
'''
_SYSTEM_DATA = r'''
    foreign: bool,
    write: Option<Task<()>>,

    read_lines: Vec<(String, usize)>,
}

    pub(super) fn system_data_bytes(&self, m: &Machine) -> Result<Vec<u8>> {

        let body = Body {
            version: VERSION,
            shared: m.shared_bank_state()?,

        };
        let mut out = TAG.to_vec();
        out.extend_from_slice(&serde_json::to_vec(&body)?);
        ensure!(out.len() as u64 <= LIMIT, "QLIE SystemData byte budget");
        Ok(out)
    }
    /// Native save/load points (6D5ABC) force a write; otherwise a changed
    /// state is written periodically. Writes are ordered on one worker slot.

        if !self.system_data.loaded || self.system_data.foreign {
            return Ok(());
        }
        if let Some(task) = self.system_data.write.as_mut() {

        let bytes = self.system_data_bytes(m)?;
        let hash = digest(&bytes);
        if self.system_data.written == Some(hash) {
            return Ok(());
        }
        self.system_data.written = Some(hash);
        let storage = h.storage(self.client)?;
        self.system_data.write = Some(self.pool.spawn(move |cancel| {
            cancel.check()?;
            storage.write_atomic(&VfsPath::new(Mount::Save, FILE)?, &bytes)?;
            Ok(())
        })?);
'''
_VISUAL = r'''
            let ready = self.capture_scene(h, commands, priority);

            }
            commands.push(json!({"op":"set_rect","id":proxy,"rect":spec["rect"]}));

                if !self.capture_scene(h, commands, priority)? {
'''
_MACHINE = r'''
mod context;
pub use context::{ExecutionContext, ThreadKind};
'''
_CHECKPOINT = r'''
}
#[derive(Serialize, Deserialize)]

    array_shapes: BTreeMap<String, Vec<usize>>,
}

    pub(crate) fn shared_bank_state(&self) -> Result<serde_json::Value> {
        Ok(serde_json::to_value(SharedBank {

            array_shapes: self.shared_bank.array_shapes.clone(),
        })?)
    }

    pub(crate) fn game_checkpoint(&self, advance: bool) -> Result<Vec<u8>> {

        let bytes = serde_json::to_vec(&checkpoint)?;
        ensure!(
            bytes.len() <= 32 * 1024 * 1024,
            "QLIE logical checkpoint byte budget"
        );
        Ok(bytes)
'''

FIXTURE = {
    'crates/crysirror-qlie/src/adapter.rs': _ADAPTER,
    'crates/crysirror-qlie/src/adapter/animated_transition.rs': _ANIMATED_TRANSITION,
    'crates/crysirror-qlie/src/adapter/animation_clock.rs': _ANIMATION_CLOCK,
    'crates/crysirror-qlie/src/adapter/capture.rs': _CAPTURE,
    'crates/crysirror-qlie/src/adapter/objects.rs': _OBJECTS,
    'crates/crysirror-qlie/src/adapter/objects/bar.rs': _BAR,
    'crates/crysirror-qlie/src/adapter/pointer_pick.rs': _POINTER_PICK,
    'crates/crysirror-qlie/src/adapter/render.rs': _RENDER,
    'crates/crysirror-qlie/src/adapter/save_metadata.rs': _SAVE_METADATA,
    'crates/crysirror-qlie/src/adapter/save_state.rs': _SAVE_STATE,
    'crates/crysirror-qlie/src/adapter/sdat.rs': _SDAT,
    'crates/crysirror-qlie/src/adapter/system_data.rs': _SYSTEM_DATA,
    'crates/crysirror-qlie/src/adapter/visual.rs': _VISUAL,
    'crates/crysirror-qlie/src/machine.rs': _MACHINE,
    'crates/crysirror-qlie/src/machine/checkpoint.rs': _CHECKPOINT,
}


class Fixture:
    def __init__(self, root):
        self.source = Path(root) / 'crysirror'
        for relative, text in FIXTURE.items():
            path = self.source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
        self.render = self.source / 'crates/crysirror-qlie/src/adapter/render.rs'
        self.save_state = self.source / 'crates/crysirror-qlie/src/adapter/save_state.rs'


class TestApply(unittest.TestCase):
    def test_patch_backport_applies_all(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            for patch in (pc2android.patch_crysirror_qlie_presentation,
                          pc2android.patch_crysirror_qlie_save_restore,
                          pc2android.patch_crysirror_qlie_pacing,
                          pc2android.patch_crysirror_qlie_determinism):
                patch(fixture.source)
            text = ''.join(path.read_text(encoding='utf-8')
                           for path in fixture.source.rglob('*.rs'))
            for marker in MARKERS:
                self.assertIn(getattr(pc2android, marker), text)


class TestIdempotent(unittest.TestCase):
    def test_patch_backport_idempotent_apply(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            for patch in (pc2android.patch_crysirror_qlie_presentation,
                          pc2android.patch_crysirror_qlie_save_restore,
                          pc2android.patch_crysirror_qlie_pacing,
                          pc2android.patch_crysirror_qlie_determinism):
                patch(fixture.source)
            before = {path: path.read_text(encoding='utf-8')
                      for path in fixture.source.rglob('*.rs')}
            for patch in (pc2android.patch_crysirror_qlie_presentation,
                          pc2android.patch_crysirror_qlie_save_restore,
                          pc2android.patch_crysirror_qlie_pacing,
                          pc2android.patch_crysirror_qlie_determinism):
                patch(fixture.source)
            after = {path: path.read_text(encoding='utf-8')
                     for path in fixture.source.rglob('*.rs')}
            self.assertEqual(before, after)

    def test_patch_backport_marker_collision_detected(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            fixture.render.write_text('drifted source\n', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, r'patch_crysirror_qlie_presentation.*render\.rs'):
                pc2android.patch_crysirror_qlie_presentation(fixture.source)


def tree_bytes(source):
    return {path.relative_to(source).as_posix(): path.read_bytes()
            for path in source.rglob('*.rs')}


class TestEquivalence(unittest.TestCase):
    """Clean upstream plus the whole chain is byte-identical to the tested tree.

    The reference tree is the CrySirror checkout the acceptance build used
    (CRYSIRROR_CLONE). Scope is the submission whitelist: the QLIE crate and the
    two scene files the PR touches. Audio/desktop files stay out of scope: they
    carry pre-change work this change does not submit.
    """

    SCOPE_FILES = (
        'crates/crysirror-scene/src/ui.rs',
        'crates/crysirror-scene/src/layer.rs',
    )

    @staticmethod
    def _chain(source):
        # Mirrors ensure_crysirror_source: the superseded legacy patches apply
        # only on a clean tree; hardened trees skip them (their targets were
        # reworked away by the presentation stage).
        pc2android.remove_legacy_translation_patch(source)
        hardened = all(
            state == 'patched'
            for state in pc2android._crysirror_patch_states(
                source, 'patch_crysirror_qlie_presentation',
                pc2android.CRYSIRROR_QLIE_PRESENTATION_ANCHORS,
            ).values()
        )
        if not hardened:
            pc2android.patch_crysirror_qlie_config(source)
            pc2android.patch_crysirror_qlie_position_semantics(source)
        pc2android.patch_crysirror_qlie_button_dispatch(source)
        pc2android.patch_crysirror_qlie_input_thread(source)
        pc2android.patch_crysirror_qlie_system_cleanup(source)
        pc2android.patch_crysirror_qlie_sound_fallback(source)
        if not hardened:
            pc2android.patch_crysirror_qlie_collision_placeholder(source)
        pc2android.patch_crysirror_qlie_external_values(source)
        pc2android.patch_crysirror_snapshot_nesting(source)
        pc2android.patch_crysirror_audio(source)
        pc2android.patch_crysirror_qlie_presentation(source)
        pc2android.patch_crysirror_qlie_save_restore(source)
        pc2android.patch_crysirror_qlie_pacing(source)
        pc2android.patch_crysirror_qlie_determinism(source)
        pc2android.patch_crysirror_qlie_final_sync(source)

    def _scope(self, root):
        paths = [path for path in (root / 'crates/crysirror-qlie').rglob('*.rs')]
        paths += [root / relative for relative in self.SCOPE_FILES]
        return sorted(path.relative_to(root).as_posix() for path in paths
                      if path.is_file())

    def test_clean_upstream_patch_matches_tree(self):
        clone = os.environ.get('CRYSIRROR_CLONE')
        if not clone:
            self.skipTest('CRYSIRROR_CLONE not set')
        clone = Path(clone)
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            subprocess.run(
                f'git -C {clone} archive HEAD | tar -x -C {source}',
                shell=True, check=True,
            )
            self._chain(source)
            scope = self._scope(clone)
            self.assertTrue(scope, 'scope scan found no files')
            for relative in scope:
                self.assertEqual(
                    (source / relative).read_bytes(),
                    (clone / relative).read_bytes(),
                    f'patched clean upstream differs from the tested tree: {relative}',
                )
            before = {relative: (source / relative).read_bytes() for relative in scope}
            self._chain(source)
            after = {relative: (source / relative).read_bytes() for relative in scope}
            self.assertEqual(before, after, 'chain is not idempotent')
            self.assertIn(
                pc2android.CRYSIRROR_QLIE_FINAL_SYNC_MARKER,
                (source / 'crates/crysirror-qlie/src/adapter/save_state.rs').read_text(encoding='utf-8'),
            )


def apply_all(source):
    for patch in (pc2android.patch_crysirror_qlie_presentation,
                  pc2android.patch_crysirror_qlie_save_restore,
                  pc2android.patch_crysirror_qlie_pacing,
                  pc2android.patch_crysirror_qlie_determinism):
        patch(source)


class TestDrift(unittest.TestCase):
    """A marker in place is not a patch: the inserted lines must still be there."""

    def test_marker_with_drifted_patch_body_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            apply_all(fixture.source)
            anchor = pc2android.CRYSIRROR_QLIE_PRESENTATION_ANCHORS[
                'crates/crysirror-qlie/src/adapter/render.rs'][2]
            drifted = fixture.render.read_text(encoding='utf-8').replace(anchor, 'const HIT_COVERAGE_BYTES_BUDGET: u64 = 1;')
            fixture.render.write_text(drifted, encoding='utf-8')
            with self.assertRaises(RuntimeError) as caught:
                pc2android.patch_crysirror_qlie_presentation(fixture.source)
            message = str(caught.exception)
            self.assertIn('patch_crysirror_qlie_presentation', message)
            self.assertIn('render.rs', message)
            self.assertIn('drifted', message)
            self.assertIn(anchor, message)
            self.assertEqual(fixture.render.read_text(encoding='utf-8'), drifted)

    def test_marker_with_missing_patch_line_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            apply_all(fixture.source)
            anchor = pc2android.CRYSIRROR_QLIE_SAVE_RESTORE_ANCHORS[
                'crates/crysirror-qlie/src/adapter/capture.rs'][1]
            capture = fixture.source / 'crates/crysirror-qlie/src/adapter/capture.rs'
            capture.write_text(capture.read_text(encoding='utf-8').replace(anchor, ''), encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, r'patch_crysirror_qlie_save_restore.*drifted.*capture\.rs'):
                pc2android.patch_crysirror_qlie_save_restore(fixture.source)


class TestHalfApplied(unittest.TestCase):
    """One file of a patch left behind must fail, never complete silently."""

    def test_half_applied_tree_fails_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            pristine_bar = (fixture.source / 'crates/crysirror-qlie/src/adapter/objects/bar.rs').read_bytes()
            apply_all(fixture.source)
            bar = fixture.source / 'crates/crysirror-qlie/src/adapter/objects/bar.rs'
            bar.write_bytes(pristine_bar)
            before = tree_bytes(fixture.source)
            with self.assertRaises(RuntimeError) as caught:
                pc2android.patch_crysirror_qlie_presentation(fixture.source)
            message = str(caught.exception)
            self.assertIn('half-applied', message)
            self.assertIn('objects/bar.rs', message)
            self.assertEqual(tree_bytes(fixture.source), before)

    def test_missing_anchor_names_file_and_anchor(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            pristine = tree_bytes(fixture.source)
            bar = fixture.source / 'crates/crysirror-qlie/src/adapter/objects/bar.rs'
            bar.write_text('unrelated source\n', encoding='utf-8')
            with self.assertRaises(RuntimeError) as caught:
                pc2android.patch_crysirror_qlie_presentation(fixture.source)
            message = str(caught.exception)
            self.assertIn('objects/bar.rs', message)
            self.assertIn('let o = &self.objects[id];', message)
            self.assertEqual(fixture.render.read_bytes(), pristine['crates/crysirror-qlie/src/adapter/render.rs'])
            self.assertEqual(bar.read_text(encoding='utf-8'), 'unrelated source\n')

    def test_failed_apply_restores_written_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            pristine = tree_bytes(fixture.source)
            replace = pc2android._replace_patch
            bar = 'crates/crysirror-qlie/src/adapter/objects/bar.rs'

            def failing(text, old, new, path):
                if path.relative_to(fixture.source).as_posix() == bar:
                    raise RuntimeError(f'CrySirror source patch does not match {path}')
                return replace(text, old, new, path)

            with mock.patch.object(pc2android, '_replace_patch', side_effect=failing):
                with self.assertRaisesRegex(RuntimeError, r'patch_crysirror_qlie_presentation.*objects/bar\.rs'):
                    pc2android.patch_crysirror_qlie_presentation(fixture.source)
            self.assertEqual(tree_bytes(fixture.source), pristine)


class TestAnchors(unittest.TestCase):
    def test_anchor_table_present_once_after_apply(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            apply_all(fixture.source)
            for anchors in (pc2android.CRYSIRROR_QLIE_PRESENTATION_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_SAVE_RESTORE_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_PACING_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_DETERMINISM_ANCHORS):
                for relative, inserted in anchors.items():
                    text = (fixture.source / relative).read_text(encoding='utf-8')
                    for anchor in inserted:
                        self.assertEqual(text.count(anchor), 1, (relative, anchor))

    def test_anchor_table_absent_before_apply(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            for anchors in (pc2android.CRYSIRROR_QLIE_PRESENTATION_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_SAVE_RESTORE_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_PACING_ANCHORS,
                            pc2android.CRYSIRROR_QLIE_DETERMINISM_ANCHORS):
                for relative, inserted in anchors.items():
                    text = (fixture.source / relative).read_text(encoding='utf-8')
                    for anchor in inserted:
                        self.assertNotIn(anchor, text, (relative, anchor))


class TestEnsure(unittest.TestCase):
    FUNCTIONS = (
        'patch_crysirror_qlie_config',
        'patch_crysirror_qlie_position_semantics',
        'patch_crysirror_qlie_button_dispatch',
        'patch_crysirror_qlie_input_thread',
        'patch_crysirror_qlie_system_cleanup',
        'patch_crysirror_qlie_sound_fallback',
        'patch_crysirror_qlie_collision_placeholder',
        'patch_crysirror_qlie_external_values',
        'patch_crysirror_snapshot_nesting',
        'patch_crysirror_audio',
        'patch_crysirror_qlie_presentation',
        'patch_crysirror_qlie_save_restore',
        'patch_crysirror_qlie_pacing',
        'patch_crysirror_qlie_determinism',
        'patch_crysirror_qlie_final_sync',
    )
    SUPERSEDED = ('patch_crysirror_qlie_config',
                  'patch_crysirror_qlie_position_semantics',
                  'patch_crysirror_qlie_collision_placeholder')
    # Once the saved pipeline marker is present (the patch product, also kept
    # by the merged save-pipeline work), re-issuing these is meaningless.
    SAVE_PIPELINE = ('patch_crysirror_qlie_save_restore',
                     'patch_crysirror_qlie_pacing',
                     'patch_crysirror_qlie_final_sync')
    BACKPORT = ('patch_crysirror_qlie_presentation',
                'patch_crysirror_qlie_save_restore',
                'patch_crysirror_qlie_pacing',
                'patch_crysirror_qlie_determinism',
                'patch_crysirror_qlie_final_sync')

    def run_ensure(self, source):
        calls = []

        def record(name):
            def call(*arguments, **keywords):
                calls.append(name)
            return call

        patches = [mock.patch.object(pc2android, 'find_crysirror_source', return_value=source),
                   mock.patch.object(pc2android, 'remove_legacy_translation_patch')]
        patches.extend(mock.patch.object(pc2android, name, side_effect=record(name))
                       for name in self.FUNCTIONS)
        for patch in reversed(patches):
            patch.start()
            self.addCleanup(patch.stop)
        self.assertEqual(pc2android.ensure_crysirror_source(), source)
        return calls

    def test_hardened_tree_skips_superseded_legacy_patches(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            apply_all(fixture.source)
            calls = self.run_ensure(fixture.source)
            for name in self.SUPERSEDED + self.SAVE_PIPELINE:
                self.assertNotIn(name, calls)
            for name in self.FUNCTIONS:
                if name not in self.SUPERSEDED + self.SAVE_PIPELINE:
                    self.assertEqual(calls.count(name), 1, name)

    def test_clean_tree_applies_superseded_legacy_patches(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            calls = self.run_ensure(fixture.source)
            for name in self.SUPERSEDED:
                self.assertEqual(calls.count(name), 1, name)

    def test_backport_patches_run_in_frozen_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            calls = self.run_ensure(fixture.source)
            order = [name for name in calls if name in self.BACKPORT]
            self.assertEqual(order, list(self.BACKPORT))

    def test_marker_in_first_file_alone_does_not_harden(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            fixture.render.write_text(
                fixture.render.read_text(encoding='utf-8')
                + pc2android.CRYSIRROR_QLIE_PRESENTATION_MARKER + '\n',
                encoding='utf-8')
            calls = self.run_ensure(fixture.source)
            for name in self.SUPERSEDED:
                self.assertEqual(calls.count(name), 1, name)


class TestNotice(unittest.TestCase):
    def test_source_notice_lists_hardening_patches(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = Fixture(temporary)
            apply_all(fixture.source)
            licenses = Path(temporary) / 'licenses'
            licenses.mkdir()

            def fake_git(command, **kwargs):
                args = tuple(command[3:])
                values = {
                    ('remote', 'get-url', 'fork'): '',
                    ('remote', 'get-url', 'origin'): 'https://github.com/xmoezzz/CrySirror.git',
                    ('rev-parse', 'HEAD'): 'a' * 40,
                    ('branch', '--show-current'): 'main',
                    ('log', '-1', '--format=%s'): 'upstream',
                    ('status', '--porcelain'): '',
                }
                return values[args]

            with mock.patch.object(pc2android.subprocess, 'check_output', side_effect=fake_git):
                pc2android.write_crysirror_source_notice(fixture.source, licenses)
            notice = (licenses / 'CRYIRROR-SOURCE.txt').read_text(encoding='utf-8')
            self.assertIn('QLIE presentation hardening', notice)
            self.assertIn('QLIE save/restore hardening', notice)
            self.assertIn('QLIE save/load pacing', notice)
            self.assertIn('QLIE determinism', notice)


class TestDocs(unittest.TestCase):
    def test_patch_backport_docs(self):
        skill = (ROOT / 'skills/pc2android/SKILL.md').read_text(encoding='utf-8')
        for name in FUNCTIONS:
            self.assertIn(name, skill)


if __name__ == '__main__':
    unittest.main()
