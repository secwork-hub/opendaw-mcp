"""
Playwright bridge to a headless openDAW instance.

Manages browser lifecycle, page navigation, and JS evaluation in the
DAW's V8 context where the project model lives.
"""

import asyncio
import logging
import os
import time
from collections import Counter, deque

from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

DAW_URL = os.environ.get("OPENDAW_URL", "http://localhost:5174")

# Chromium launch flags tuned for low-RAM / weak machines. openDAW renders
# audio via OfflineAudioContext, so --mute-audio and --disable-gpu do not
# affect exports.
_LOW_MEM_ARGS = [
    "--no-sandbox",
    "--use-fake-ui-for-media-stream",
    "--autoplay-policy=no-user-gesture-required",
    "--disable-dev-shm-usage",  # write to /tmp instead of /dev/shm (Docker default shm: 64 MB)
    "--disable-gpu",  # headless rendering needs no GPU
    "--mute-audio",  # no realtime audio output in headless mode
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-translate",
    "--disable-features=Translate,OptimizationHints",
    "--no-first-run",
    "--no-default-browser-check",
    "--js-flags=--max-old-space-size=512",  # cap V8 heap; override via OPENDAW_V8_HEAP_MB
]

# Playwright error markers meaning the browser/page is gone for good and the
# only recovery is a relaunch (e.g. V8 OOM kill on a low-RAM container).
_DEAD_TARGET_MARKERS = (
    "Target crashed",
    "Target closed",
    "browser has been closed",
    "Connection closed",
)


def _chromium_args() -> list[str]:
    """Build Chromium launch args, with environment overrides.

    OPENDAW_V8_HEAP_MB — V8 heap cap in MB (default: 512)
    OPENDAW_CHROMIUM_ARGS — extra args, space-separated, appended last
    """
    heap_mb = os.environ.get("OPENDAW_V8_HEAP_MB", "512")
    args = [
        a.replace("--max-old-space-size=512", f"--max-old-space-size={heap_mb}")
        for a in _LOW_MEM_ARGS
    ]
    extra = os.environ.get("OPENDAW_CHROMIUM_ARGS", "").split()
    return args + extra


# ponytail: что считать в консоли страницы. "render:"/"project.copy"/"encode" —
# console.timeEnd из render_full (единственный прибор стоимости рендера),
# "fallback scan" — провайдер не нашёл uuid и пошёл сканировать ВЕСЬ boxGraph
# (headless-daw/src/main.ts:119-133), то есть O(боксы) на каждый сэмпл.
_CONSOLE_KEYS = ("sampleProvider", "fallback scan", "exact UUID", "save sample",
                 "render:", "project.copy", "encode", "error", "Error")
# ponytail: 200 строк мало. Один DAW_startEngine логирует по строке на бокс
# (main.ts:327-331 = 2174 строки на проект такого размера) и вытесняет из кольца
# ВСЕ ошибки загрузки сэмплов (717 штук) ещё до того, как их кто-то прочитал. Счётчики этого
# не заменяют: по counts={'Error': 717} текст ошибки не восстановить, а без текста
# «квота OPFS» и «сэмпл не найден» неразличимы. 6000×~200 Б ≈ 1.2 МБ — не цена.
_CONSOLE_RING = 6000


class HeadlessDawBridge:
    """Playwright bridge to headless openDAW."""

    def __init__(self):
        self.page = None
        self.playwright = None
        self.browser = None
        self._start_lock = asyncio.Lock()
        self._console = deque(maxlen=_CONSOLE_RING)
        self._console_n = Counter()
        self._console_t0 = time.monotonic()

    def console_tail(self, n=40, only=None):
        """Последние сообщения консоли страницы (см. page.on("console") в start).

        only — подстрока-фильтр (например "save sample" или "render:").
        """
        rows = [r for r in self._console if not only or only in r]
        return rows[-n:]

    def console_counts(self):
        """Точные счётчики по ключевым подстрокам консоли (см. _CONSOLE_KEYS).

        Кольцо на 200 строк не годится для счёта: sample-провайдер логирует КАЖДЫЙ
        fetch, то есть сотни-тысячи строк на рендер. Счётчик даёт цену рендера
        (сколько резолвов ушло в O(боксы) fallback-скан) без хранения лога.
        """
        return dict(self._console_n)

    async def start(self):
        # Guard against concurrent tool calls racing to launch the browser:
        # a double Chromium launch on a weak machine is an OOM, not an
        # inconvenience.
        async with self._start_lock:
            if self.page is not None and not self.page.is_closed():
                return  # another call won the race and started us up
            try:
                await self._launch()
            except Exception:
                # Never leave a half-started browser behind: without cleanup a
                # failing host would leak one Chromium per tool call until OOM.
                await self._teardown()
                raise

    async def _launch(self):
        node_dir = os.environ.get("NODE_BIN_DIR", "")
        if node_dir:
            # The Playwright driver is spawned as a child process and inherits
            # this process's env — so mutate it for real. (The previous version
            # built a copied `env` dict and never passed it anywhere, which made
            # NODE_BIN_DIR a silent no-op.)
            os.environ["PATH"] = node_dir + os.pathsep + os.environ.get("PATH", "")
        self.playwright = await async_playwright().start()
        cdp_url = os.environ.get("OPENDAW_CDP_URL", "")
        if cdp_url:
            # Remote Chromium (all-in-one Docker deploy, SSH-tunnelled CDP).
            # connect_over_cdp + browser.close() only disconnects, never
            # kills the remote browser, so _teardown stays unchanged.
            self.browser = await self.playwright.chromium.connect_over_cdp(cdp_url)
            ctx = self.browser.contexts[0] if self.browser.contexts else (
                await self.browser.new_context())
            self.page = await ctx.new_page()
        else:
            launch_opts = dict(
                headless=True,
                args=_chromium_args(),
            )
            # Allow system chromium via env var
            chrome_path = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH", "")
            if chrome_path and os.path.exists(chrome_path):
                launch_opts["executable_path"] = chrome_path
            self.browser = await self.playwright.chromium.launch(**launch_opts)
            self.page = await self.browser.new_page(ignore_https_errors=True)
        await self.page.goto(DAW_URL, timeout=15000)
        # ponytail: консоль страницы — единственный прибор рендера (console.time
        # «project.copy»/«render»/«encode» в render_full и логи sample-провайдера).
        # Без неё «рендер идёт 20 минут» неотличим от «рендер завис», а хукать
        # console из JS нельзя (Object.keys(console) === [] в Chromium).
        # Гейт DAW_CONSOLE_HOOK=0 для A/B: слушатель консоли стоит дорого —
        # sample-провайдер логирует console.debug на каждый fetch, а каждое
        # сообщение уезжает в Python через CDP (сериализация + IPC в renderer).
        self._console = deque(maxlen=_CONSOLE_RING)
        self._console_n = Counter()
        self._console_t0 = time.monotonic()

        def _on_console(m):
            # Относительное время в каждой строке: без него кольцо — свалка, а с ним
            # — таймлайн. Только он отличает «движок 200 с молча считает» (последняя
            # строка свежая) от «загрузка встала и дальше тишина» (последняя строка
            # на 30-й секунде, таймаут на 240-й).
            text = f"{time.monotonic() - self._console_t0:7.1f}s {m.type}:{m.text}"
            self._console.append(text[:300])
            for key in _CONSOLE_KEYS:
                if key in text:
                    self._console_n[key] += 1

        if os.environ.get("DAW_CONSOLE_HOOK", "1") != "0":
            self.page.on("console", _on_console)
        # Wait until a Project is reachable via any supported host surface and the
        # box/factory/enum globals used by the helper are present. Two hosts are
        # supported: creative-studio headless-daw (window.DAW + deferred
        # DAW_startEngine) and the repo tests/e2e test_host
        # (window.opendaw.service.project + an auto-started engine). We therefore do
        # not hard-require window.DAW or DAW_startEngine here.
        try:
            await self.page.wait_for_function(
                "(typeof window.DAW !== 'undefined'"
                " || (window.opendaw && window.opendaw.service && window.opendaw.service.project)"
                " || typeof window.DAW_project !== 'undefined')"
                " && typeof window.DAW_NoteEventBox !== 'undefined'"
                " && typeof window.DAW_InstrumentFactories !== 'undefined'"
                " && typeof window.DAW_UUID !== 'undefined'"
                " && typeof window.DAW_PPQN !== 'undefined'",
                timeout=30000,
            )
        except Exception as exc:
            # A bare timeout names the symptom (globals absent) and hides the
            # cause. Ask the page what actually went wrong. See issue #57.
            details = await self._describe_boot_failure()
            raise RuntimeError(
                f"openDAW host at {DAW_URL} never became ready: {details}"
            ) from exc
        # Inject helper functions into DAW context — eliminates boilerplate in every tool.
        # The Project is exposed differently per host: creative-studio headless-daw
        # publishes it as window.DAW (+ DAW_* globals, engine deferred via
        # DAW_startEngine), while the repo test_host publishes it as
        # window.opendaw.service.project / window.DAW_project (engine auto-started).
        # Render/export tools use OfflineEngineRenderer, so the live engine is not
        # required here.
        await self.page.evaluate(
            """async () => {
            if (window.DAW_HELPERS) return;  // already injected

            // Locate the Project across supported hosts. Read opendaw.service.project
            // before DAW_project, since this bridge overwrites window.DAW_project with
            // the helper object below.
            const bootProject = window.DAW
                || (window.opendaw && window.opendaw.service && window.opendaw.service.project)
                || window.DAW_project;
            if (!bootProject) throw new Error('openDAW project not available (window.DAW / window.opendaw.service.project / window.DAW_project)');
            // Resolve the live project on every access: DAW_loadProject replaces
            // window.DAW with the loaded project, so helpers injected once per page
            // must follow it instead of staying bound to the boot-time project.
            // bootProject is captured BEFORE window.DAW_project is aliased to H
            // below, so the fallback can never recurse into the helper itself.
            const cur = () => window.DAW
                || (window.opendaw && window.opendaw.service && window.opendaw.service.project)
                || bootProject;
            // ponytail: корень «рендер идёт 15+ минут» И «один сэмпл на все
            // размещения». render_full и шесть его братьев делают h.project.copy() и
            // стартуют OfflineEngineRenderer на копии. Провайдер сэмплов
            // (headless-daw/src/main.ts:92-139) сначала смотрит localAudioBuffers по
            // uuid и только при промахе идёт в поиск по графам. Карты привязаны к
            // uuid ОРИГИНАЛА (server.py _SAMPLE_BIND_JS), а у копии адреса свои —
            // поэтому без обёртки каждый из 717 fetch промахивается и fallback
            // (main.ts:119-133) отдаёт ПЕРВЫЙ резолвимый fileName: быстро, но
            // материально неверно (один сэмпл на все размещения).
            // Одно лишь переключение renderBoxGraphRef на копию даёт правильный
            // сэмпл, но оставляет поиск: 717 fetch × boxes() копии. Замер
            // 2026-09-03 (run #10, heal ON, только setRenderBoxGraph): рендер
            // >4.5 мин, renderer-child 859 MB, WAV нет — убит. Поэтому здесь же
            // один проход заполняет localAudioBuffers адресами копии: line 92
            // попадает сразу, поиск не запускается вовсе — O(боксы) один раз
            // вместо O(боксы²) на рендер.
            // Обёртка над copy() чинит все 7 путей одним местом. main.ts не правим:
            // страница живёт на vite dev (:5174), правка = HMR-перезагрузка и потеря
            // несохранённого проекта у живой сессии.
            const bindCopy = (p) => {
                if (!p || typeof p.copy !== 'function' || p.__dawCopyBound) return p;
                const orig = p.copy.bind(p);
                p.copy = () => {
                    const c = orig();
                    try {
                        if (c && c.boxGraph) {
                            if (typeof window.DAW_setRenderBoxGraph === 'function')
                                window.DAW_setRenderBoxGraph(c.boxGraph);
                            const loc = window.DAW_localAudioBuffers;
                            const byName = window.DAW_fileNameToAudioBuffer;
                            let n = 0;
                            if (loc && byName) {
                                for (const b of c.boxGraph.boxes()) {
                                    if (!b || b.constructor?.name !== 'AudioFileBox') continue;
                                    const fn = b.fileName?.getValue?.();
                                    const buf = fn ? byName.get(fn) : null;
                                    if (!buf) continue;
                                    loc.set(String(b.address), buf);
                                    n++;
                                }
                            }
                            // прибор: сколько адресов копии привязано (0 = карты пусты)
                            window.__dawCopyBind = n;
                        }
                    } catch (e) { /* рендер важнее бинда: останется поиск по графу */ }
                    return c;
                };
                try { Object.defineProperty(p, '__dawCopyBound', { value: true }); }
                catch (e) { p.__dawCopyBound = true; }
                return p;
            };
            const InstrumentFactories = window.DAW_InstrumentFactories;
            // @opendaw >= 0.2.4/0.3.2: chain/collection fields became lib-std
            // Options or wrappers (AudioUnitTracks) and collections lost
            // .pointerHub entirely. boxesOf normalizes any field shape to
            // plain boxes; returns [] when the field is neither.
            const boxesOf = (f) => {
                let c = f;
                if (c && typeof c.unwrapOrNull === 'function' && typeof c.adapters !== 'function') c = c.unwrapOrNull();
                if (c && !c.adapters && c.collection) c = c.collection;
                if (c && typeof c.adapters === 'function') return c.adapters().map(a => a.box);
                // box-side fields (TrackBox.regions/.clips, collection .events)
                // are plain Fields — their pointerHub.incoming() still works.
                if (c && c.pointerHub && typeof c.pointerHub.incoming === 'function')
                    return [...c.pointerHub.incoming()].map(({box}) => box);
                return [];
            };
            // AudioUnitBoxAdapter.audioEffects/midiEffects are Options now —
            // unwrap at the prototype so every consumer (server tools calling
            // .adapters(), api.insertEffect expecting a Field) keeps seeing the
            // raw collection. Idempotent via the __fxUnwrap marker.
            // ponytail: a None (empty) Option unwraps to null — inserting into a
            // None chain would fail loudly; re-visit if a project ever hits that.
            (() => {
                const AUC = window.DAW_AudioUnitBoxAdapter;
                if (!AUC) return;
                for (const field of ['audioEffects', 'midiEffects']) {
                    const d = Object.getOwnPropertyDescriptor(AUC.prototype, field);
                    if (!d || !d.get || d.get.__fxUnwrap) continue;
                    const orig = d.get;
                    const patched = function () {
                        const v = orig.call(this);
                        return (v && typeof v.unwrapOrNull === 'function' && typeof v.adapters !== 'function')
                            ? v.unwrapOrNull() : v;
                    };
                    patched.__fxUnwrap = true;
                    Object.defineProperty(AUC.prototype, field, {get: patched, configurable: true});
                }
            })();
            const H = {
                // Get AU adapter by index (sorted by index field)
                au: (i) => {
                    const p = cur();
                    const aus = p.rootBoxAdapter.audioUnits.adapters();
                    if (i >= aus.length) throw new Error('No AU at ' + i);
                    return aus[i];
                },
                // Get track adapter by AU index + track index
                track: (auIdx, trackIdx) => {
                    const au = H.au(auIdx);
                    const tracks = au.tracks.collection.adapters();
                    if (trackIdx >= tracks.length) throw new Error('No track ' + trackIdx + ' on AU ' + auIdx);
                    return tracks[trackIdx];
                },
                // Get region adapter by AU/track/region index
                region: (auIdx, trackIdx, regIdx) => {
                    const track = H.track(auIdx, trackIdx);
                    const regions = track.regions.collection.asArray();
                    if (regIdx >= regions.length) throw new Error('No region ' + regIdx);
                    return regions[regIdx];
                },
                // Get AU box by index (sorted by index field) — for box-level access
                auBox: (i) => {
                    const p = cur();
                    const aus = boxesOf(p.rootBox.audioUnits)
                        .sort((a, b) => (a.index?.getValue?.() ?? 0) - (b.index?.getValue?.() ?? 0));
                    if (i >= aus.length) throw new Error('No AU at ' + i);
                    return aus[i];
                },
                // Get all AU boxes sorted
                allAUBoxes: () => boxesOf(cur().rootBox.audioUnits)
                    .sort((a, b) => (a.index?.getValue?.() ?? 0) - (b.index?.getValue?.() ?? 0)),
                // Get effect boxes for an AU (sorted by index)
                effectBoxes: (au) => boxesOf(au.audioEffects)
                    .sort((a, b) => a.index.getValue() - b.index.getValue()),
                // Get MIDI effect boxes for an AU (sorted by index)
                midiEffectBoxes: (au) => boxesOf(au.midiEffects)
                    .sort((a, b) => a.index.getValue() - b.index.getValue()),
                // Get track boxes for an AU (sorted by index)
                trackBoxes: (au) => boxesOf(au.tracks)
                    .sort((a, b) => a.index.getValue() - b.index.getValue()),
                // Get region boxes for a track (unsorted, insertion order)
                regionBoxes: (track) => boxesOf(track.regions),
                // Get event boxes from a collection (note events, signature events)
                eventBoxes: (coll) => boxesOf(coll.events),
                // Get input device boxes for an AU (instruments, effects)
                inputBoxes: (au) => boxesOf(au.input),
                // Get marker boxes from a marker track
                markerBoxes: (mt) => boxesOf(mt.markers),
                // Get aux send boxes for an AU (sorted by index)
                sendBoxes: (au) => boxesOf(au.auxSends)
                    .sort((a, b) => (a.index?.getValue?.() ?? 0) - (b.index?.getValue?.() ?? 0)),
                // Get all audio bus boxes
                busBoxes: () => boxesOf(cur().rootBox.audioBusses),
                // Get sample boxes from a Playfield instrument
                sampleBoxes: (pf) => boxesOf(pf.samples),
                // Get note track boxes for an AU (type === 1, sorted by index)
                noteTrackBoxes: (au) => boxesOf(au.tracks)
                    .sort((a, b) => a.index.getValue() - b.index.getValue())
                    .filter(box => box.type?.getValue?.() === 1),
                // Get clip boxes from a track
                clipBoxes: (track) => boxesOf(track.clips),
                // Get all clips from rootBox
                rootClipBoxes: () => boxesOf(cur().rootBox.clips),
                // Get script device parameters
                scriptParams: (device) => boxesOf(device.parameters),
                // Get script device samples
                scriptSamples: (device) => boxesOf(device.samples),
                // Get effect boxes from a chain field (audio or midi)
                chainBoxes: (field) => boxesOf(field),
                // Get all AU adapters sorted
                allAUs: () => cur().rootBoxAdapter.audioUnits.adapters(),
                // Find instrument AU (first non-output, non-bus)
                instrumentAU: () => {
                    const p = cur();
                    const aus = p.rootBoxAdapter.audioUnits.adapters();
                    const inst = aus.find(a => a.isInstrument);
                    if (!inst) throw new Error('No instrument AU found');
                    return inst;
                },
                // Safe evaluate — wraps in editing.modify
                modify: (fn) => cur().editing.modify(fn),
                // Instrument factories for api.createInstrument()
                factories: InstrumentFactories,
                // Project shortcuts
                // Project shortcuts — getters so they track the live project
                // (window.DAW) instead of the boot-time capture.
                get project() { return bindCopy(cur()); },
                get api() { return cur().api; },
                get boxGraph() { return cur().boxGraph; },
                get editing() { return cur().editing; },
                get tempoMap() { return cur().tempoMap; },
                get audioUnitFreeze() { return cur().audioUnitFreeze; },
                get rootBoxAdapter() { return cur().rootBoxAdapter; },
                get rootBox() { return cur().rootBox; },
                get timelineBox() { return cur().timelineBox; },
                get engine() { return cur().engine; },
                get primaryAudioUnitBox() { return cur().primaryAudioUnitBox; },
                get primaryAudioBusBox() { return cur().primaryAudioBusBox; },
                uuid: window.DAW_UUID,
                ppqn: window.DAW_PPQN,
                // Box factory classes (exposed by headless-daw from studio-boxes)
                NoteEventBox: window.DAW_NoteEventBox,
                NoteRegionBox: window.DAW_NoteRegionBox,
                TrackBox: window.DAW_TrackBox,
                // All note-track boxes across every AU (flat, index-sorted per AU)
                noteTracks: () => H.allAUBoxes().flatMap(au => H.noteTrackBoxes(au)),
                // Alias for allAUBoxes (AU boxes sorted by index)
                audioUnitBoxes: () => H.allAUBoxes(),
                // Audio region boxes for an AU (across all its tracks)
                audioRegionBoxes: (au) => H.trackBoxes(au)
                    .flatMap(t => H.regionBoxes(t))
                    .filter(r => r && r.constructor && r.constructor.name === 'AudioRegionBox'),
                // Create a note event in a collection (positional args)
                createNote: (coll, pos, dur, pitch, vel) =>
                    window.DAW_NoteEventBox.create(cur().boxGraph, window.DAW_UUID.generate(), (box) => {
                        box.position.setValue(pos);
                        box.duration.setValue(dur);
                        box.pitch.setValue(pitch);
                        box.velocity.setValue(vel);
                        if (coll && coll.events) box.events.refer(coll.events);
                    }),
                // Create a note event from options ({pitch, position, duration, velocity, cent?, chance?})
                createNoteEvent: (coll, opts) =>
                    window.DAW_NoteEventBox.create(cur().boxGraph, window.DAW_UUID.generate(), (box) => {
                        box.position.setValue(opts.position);
                        box.duration.setValue(opts.duration);
                        box.pitch.setValue(opts.pitch);
                        box.velocity.setValue(opts.velocity);
                        if (opts.cent !== undefined && box.cent) box.cent.setValue(opts.cent);
                        if (opts.chance !== undefined && box.chance) box.chance.setValue(opts.chance);
                        if (coll && coll.events) box.events.refer(coll.events);
                    }),
            };

            // headless-daw tool code references the helper under four alias names —
            // point them all at the single rich helper object.
            window.DAW_HELPERS = H;
            window.DAW_HeadlessBridgeHelper = H;
            window.DAW_HeadlessBridge = H;
            window.DAW_project = H;
        }"""
        )
        logger.info("DAW helpers injected — engine deferred (DAW_startEngine on demand)")

    async def _describe_boot_failure(self) -> str:
        """Ask the page why it never finished booting.

        The test host records its first failure on window.DAW_BOOT_ERROR
        (see tests/e2e/test_host/main.ts). Read that when available; otherwise
        report enough page state to tell "boot threw" apart from "the module
        never loaded at all".
        """
        try:
            info = await self.page.evaluate(
                """() => {
                    const el = document.getElementById('status');
                    return {
                        bootError: window.DAW_BOOT_ERROR || null,
                        status: el ? el.textContent : null,
                        hasOpendaw: typeof window.opendaw !== 'undefined',
                        hasProject: !!(window.DAW || window.DAW_project),
                        globals: Object.keys(window).filter(k => k.indexOf('DAW_') === 0).length,
                    };
                }"""
            )
        except Exception as exc:
            return f"the page could not be queried for diagnostics ({exc})"

        boot_error = info.get("bootError")
        if boot_error:
            phase = boot_error.get("phase", "boot")
            message = boot_error.get("message")
            stack = boot_error.get("stack")
            described = f"the host raised during {phase}: {message}"
            if stack:
                described = f"{described}\n{stack}"
            return described

        if not info.get("status"):
            return (
                "the host reported no error and its status line is empty, so the "
                "page script never ran. Check the Vite server log for a resolve "
                "or transform error."
            )

        return (
            "the host reported no error, so boot is still in progress. "
            f"status={info.get('status')!r}, opendaw={info.get('hasOpendaw')}, "
            f"project={info.get('hasProject')}, DAW_* globals={info.get('globals')}"
        )

    async def evaluate(self, script, timeout=30000):
        """Execute JS in the DAW context. All errors caught and returned."""
        if self.page is None or self.page.is_closed():
            await self.start()
        wrapped = f"""async () => {{ try {{ return await ({script})(); }} catch (e) {{ return {{ __error: e.message, __stack: e.stack }}; }} }}"""
        self.page.set_default_timeout(timeout)
        try:
            result = await self.page.evaluate(wrapped)
        except Exception as e:
            if not any(m in str(e) for m in _DEAD_TARGET_MARKERS):
                raise
            # A crashed target (e.g. V8 OOM kill on a weak machine) used to kill
            # every subsequent tool call too. Relaunch the browser and retry once.
            logger.warning("Browser target died (%s) — relaunching and retrying once", e)
            await self.stop()
            await self.start()
            self.page.set_default_timeout(timeout)
            result = await self.page.evaluate(wrapped)
        if isinstance(result, dict) and "__error" in result:
            return {"error": result["__error"], "stack": result.get("__stack", "")}
        return result

    async def stop(self):
        await self._teardown()

    async def _teardown(self):
        # Detach first so a failing close can't be retried into a second one.
        browser, self.browser = self.browser, None
        playwright, self.playwright = self.playwright, None
        self.page = None
        if browser:
            try:
                await browser.close()
            except Exception:
                pass
        if playwright:
            try:
                await playwright.stop()
            except Exception:
                pass
