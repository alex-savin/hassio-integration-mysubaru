/*
 * Dashboard cards of the MySubaru integration.
 *
 * The integration loads this file by itself. It has no dependencies and no
 * build step. Entities are found by their translation key, which is the same
 * in every installation, so renamed entities work, too.
 */
{
  const PLATFORM = "mysubaru";
  const ARMED_MS = 4000;
  const REFRESH_MS = 15000;

  const PARTS = {
    door_front_left: "Front left door",
    door_front_right: "Front right door",
    door_rear_left: "Rear left door",
    door_rear_right: "Rear right door",
    door_boot: "Tailgate",
    door_enginehood: "Hood",
    window_front_left: "Front left window",
    window_front_right: "Front right window",
    window_rear_left: "Rear left window",
    window_rear_right: "Rear right window",
    window_sunroof: "Sunroof",
  };
  const TIRES = {
    tire_front_left: "Front left",
    tire_front_right: "Front right",
    tire_rear_left: "Rear left",
    tire_rear_right: "Rear right",
  };
  const NOT_OPEN = new Set(["", "CLOSED", "CLOSE", "UNKNOWN", "NOT_EQUIPPED"]);

  // entity: which one to use, busy: label while the car is asked, confirm: a
  // second tap is needed, because a stray one would open the car, panel: opens
  // a panel with choices first.
  const ACTIONS = {
    lock: { icon: "mdi:lock", label: "Lock", busy: "Locking", entity: "lock.lock", service: "lock" },
    unlock: { icon: "mdi:lock-open-variant", label: "Unlock", busy: "Unlocking", entity: "lock.lock", service: "unlock", confirm: true },
    start: { icon: "mdi:fan", label: "Start", busy: "Starting", entity: "button.remote_start", panel: true },
    stop: { icon: "mdi:stop-circle-outline", label: "Stop", busy: "Stopping", entity: "button.remote_stop", service: "press" },
    lights: { icon: "mdi:car-light-high", label: "Lights", busy: "Signaling", entity: "button.lights_start", panel: true },
    refresh: { icon: "mdi:refresh", label: "Ask the car for its current state", busy: "Asking the car", entity: "button.poll", service: "press" },
    locate: { icon: "mdi:crosshairs-gps", label: "Locate", entity: "device_tracker.location", local: true },
  };

  // What the car can do to be found. MySubaru has no other settings for it.
  const SIGNALS = {
    lights: { label: "Lights only", start: "button.lights_start", stop: "button.lights_stop" },
    horn: { label: "Horn and lights", start: "button.horn_start", stop: "button.horn_stop" },
  };
  const RUN_MINUTES = [5, 10];
  const SIGNAL_MS = 120000; // how long to offer to stop a signal; MySubaru doesn't tell when it ends

  const esc = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
    );
  const icon = (name) => `<ha-icon icon="${name}" aria-hidden="true"></ha-icon>`;
  const usable = (state) => state && !["unavailable", "unknown"].includes(state.state);
  const sentence = (text) => text.charAt(0).toUpperCase() + text.slice(1);
  const list = (names) =>
    names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;

  function duration(ms) {
    const minutes = Math.max(0, Math.floor(ms / 60000));
    if (minutes < 1) return "less than a minute";
    if (minutes < 60) return `${minutes} min`;
    const hours = Math.floor(minutes / 60);
    if (hours < 48) return `${hours} h`;
    return `${Math.floor(hours / 24)} days`;
  }

  /** Everything that the cards show about one car. */
  function readCar(hass, ids) {
    const get = (key) => hass.states[ids[key]];
    const number = (key) => {
      const state = get(key);
      if (!usable(state) || Number.isNaN(Number(state.state))) return null;
      return {
        value: Math.round(Number(state.state)),
        unit: state.attributes.unit_of_measurement || "",
        key,
      };
    };

    const lock = get("lock.lock");
    const doors = get("binary_sensor.doors_open")?.attributes.door_states || {};
    const windows = get("binary_sensor.windows_open")?.attributes.window_states || {};
    const parts = { ...doors, ...windows };
    const open = [...new Set([...Object.keys(PARTS), ...Object.keys(parts)])].filter(
      (part) => !NOT_OPEN.has(String(parts[part] ?? "").toUpperCase())
    );
    const locks = Object.entries(lock?.attributes || {}).filter(([key]) => key in PARTS);
    const unlocked = locks.filter(([, value]) => value === "UNLOCKED").map(([key]) => key);

    const tireAttributes = get("sensor.tires_status")?.attributes || {};
    const min = tireAttributes.recommended_min_psi;
    const max = tireAttributes.recommended_max_psi;
    const tires = {};
    for (const [key, psi] of Object.entries(tireAttributes.pressures || {})) {
      if (!(key in TIRES) || !psi) continue; // 0: not reported
      tires[key] = { psi: Math.round(psi), low: min != null && psi < min, high: max != null && psi > max };
    }

    const presets = get("select.climate_profile");
    const until = Date.parse(get("button.remote_start")?.attributes.running_until || "");
    const place = get("device_tracker.location");
    const reported = Date.parse(get("sensor.last_reported")?.state || "");
    return {
      connected: Boolean(lock) && lock.state !== "unavailable",
      vin: lock?.attributes.vin,
      command: lock?.attributes.last_command,
      commandStatus: lock?.attributes.last_command_status,
      commandTime: Date.parse(lock?.attributes.last_command_time || ""),
      lock: lock?.state,
      presets: usable(presets) ? presets.attributes.options || [] : [],
      preset: usable(presets) ? presets.state : undefined,
      presetMinutes: presets?.attributes.run_minutes || {},
      lockedSince: Date.parse(lock?.last_changed || ""),
      partlyUnlocked: unlocked.length < locks.length ? unlocked : [],
      open,
      tires,
      runningMs: until > Date.now() ? until - Date.now() : 0,
      place: !usable(place)
        ? ""
        : place.state === "home"
          ? "at home"
          : place.state === "not_home"
            ? "away"
            : `at ${place.state}`,
      reported: Number.isNaN(reported) ? null : reported,
      fuel: number("sensor.fuel_level"),
      range: number("sensor.range_km"),
      battery: number("sensor.ev_soc"),
      evRange: number("sensor.ev_range_miles"),
    };
  }

  /** What the car is doing after a command, and the entity that stops it. */
  function findActivity(car) {
    const recent = Date.now() - car.commandTime < SIGNAL_MS;
    if (recent && car.command === "remote_start" && car.commandStatus === "started") {
      return { icon: "mdi:fan", title: "Starting the engine", text: "Waiting for the car", stop: "button.engine_start_cancel", label: "Cancel" };
    }
    if (car.runningMs) {
      return { icon: "mdi:fan", title: "Engine running", text: `About ${duration(car.runningMs)} left`, stop: "button.remote_stop", label: "Stop" };
    }
    const signal = { lights_start: "lights", horn_start: "horn" }[car.command];
    if (recent && signal && car.commandStatus !== "error") {
      return {
        icon: signal === "horn" ? "mdi:bullhorn" : "mdi:car-light-high",
        title: signal === "horn" ? "Horn and lights on" : "Lights flashing",
        text: "Tap Stop to end it",
        stop: SIGNALS[signal].stop,
        label: "Stop",
      };
    }
    return undefined;
  }

  /** What matters most right now: icon, colour, title, explanation. */
  function summarize(car) {
    const names = car.open.map((part) => PARTS[part] || part.replaceAll("_", " "));
    const lowTires = Object.keys(car.tires).filter((key) => car.tires[key].low);

    if (!car.connected) {
      return {
        icon: "mdi:cloud-off-outline",
        tone: "warn",
        title: "No connection",
        text: "The MySubaru app isn't answering. This card updates itself when it is back.",
      };
    }
    if (names.length) {
      const door = car.open.some((part) => part.startsWith("door_"));
      const title =
        names.length === 1 ? `${names[0]} is open` : `${names.length} doors or windows are open`;
      const what = names.length > 1 ? `${sentence(list(names.map((name) => name.toLowerCase())))}. ` : "";
      const hint = car.lock === "locked" ? "The car is locked." : door ? "Close it before you lock the car." : "The car is unlocked.";
      return {
        icon: door ? "mdi:car-door" : "mdi:window-open-variant",
        tone: "warn",
        title,
        text: what + (names.length > 1 ? hint.replace("Close it", "Close them") : hint),
      };
    }
    if (car.lock === "unlocked") {
      const some = car.partlyUnlocked.map((part) => PARTS[part].toLowerCase());
      return {
        icon: "mdi:lock-open-variant",
        tone: "warn",
        title: Number.isNaN(car.lockedSince)
          ? "Unlocked"
          : `Unlocked for ${duration(Date.now() - car.lockedSince)}`,
        text: some.length ? `Not locked: ${list(some)}.` : "All doors and windows are closed.",
      };
    }
    if (lowTires.length) {
      const which = lowTires.map((key) => TIRES[key].toLowerCase());
      return {
        icon: "mdi:car-tire-alert",
        tone: "warn",
        title: which.length === 1 ? `${sentence(which[0])} tire is low` : `${which.length} tires are low`,
        text: `Check the pressure soon${which.length > 1 ? `: ${list(which)}` : ""}.`,
      };
    }
    if (car.lock === "locked") {
      return { icon: "mdi:lock", tone: "ok", title: "Locked", text: "All doors and windows are closed.", fine: true };
    }
    return {
      icon: "mdi:lock-question",
      tone: "ok",
      title: "Lock state unknown",
      text: "The car hasn't reported whether it is locked.",
    };
  }

  function drawCar(car) {
    const open = new Set(car.open);
    const mirror = 'transform="translate(200 0) scale(-1 1)"';
    const door = (part, y, side) =>
      open.has(part)
        ? `<g class="open" ${side}><path d="M36 ${y} L-12 ${y + 32} L-9 ${y + 38} L39 ${y + 10} Z"/></g>`
        : "";
    const pane = (part, y, height, side) =>
      open.has(part) ? `<rect class="open" x="42" y="${y}" width="13" height="${height}" rx="4" ${side}/>` : "";
    const names = car.open.map((part) => (PARTS[part] || part).toLowerCase());
    const label = names.length ? `Car from above, open: ${list(names)}` : "Car from above, everything closed";
    return `<svg viewBox="-16 0 232 404" preserveAspectRatio="none" role="img" aria-label="${esc(label)}">
      <defs><linearGradient id="paint" x1="0" x2="1" y1="0" y2="0"><stop offset=".5" class="paint"/><stop offset="1" class="shade"/></linearGradient></defs>
      <g class="tire"><rect x="27" y="66" width="18" height="50" rx="7"/><rect x="155" y="66" width="18" height="50" rx="7"/><rect x="27" y="290" width="18" height="50" rx="7"/><rect x="155" y="290" width="18" height="50" rx="7"/></g>
      <path class="shade" d="M36 142 L20 150 C17 158 22 163 28 162 L38 158 Z M164 142 L180 150 C183 158 178 163 172 162 L162 158 Z"/>
      <path class="edge" fill="url(#paint)" d="M62 20 C82 11 118 11 138 20 C155 28 162 46 163 72 L166 200 L165 336 C164 364 156 380 138 386 C118 392 82 392 62 386 C44 380 36 364 35 336 L34 200 L37 72 C38 46 45 28 62 20 Z"/>
      ${open.has("door_enginehood") ? '<path class="open" d="M60 34 C76 26 124 26 140 34 C146 62 148 92 145 116 C120 104 80 104 55 116 C52 92 54 62 60 34 Z"/>' : ""}
      <path class="edge" fill="none" d="M58 34 C52 62 50 92 54 118 M142 34 C148 62 150 92 146 118"/>
      <path class="lamp" d="M44 46 C48 34 54 28 64 24 L62 34 C56 38 50 44 46 56 Z M156 46 C152 34 146 28 136 24 L138 34 C144 38 150 44 154 56 Z"/>
      <path class="glass" d="M50 134 C78 114 122 114 150 134 L139 174 C114 165 86 165 61 174 Z M44 142 L56 180 L56 316 L45 338 C42 280 42 200 44 142 Z M156 142 L144 180 L144 316 L155 338 C158 280 158 200 156 142 Z"/>
      ${pane("window_front_left", 172, 60, "")}${pane("window_rear_left", 241, 66, "")}${pane("window_front_right", 172, 60, mirror)}${pane("window_rear_right", 241, 66, mirror)}
      <path class="pillar" d="M42 236 L56 236 M144 236 L158 236"/>
      <rect class="paint edge" x="60" y="172" width="80" height="146" rx="12"/>
      ${open.has("window_sunroof") ? '<rect class="open" x="78" y="184" width="44" height="58" rx="8"/>' : ""}
      <path class="rail" d="M68 184 L68 308 M132 184 L132 308"/>
      <path class="${open.has("door_boot") ? "open" : "glass"}" d="M62 322 C86 328 114 328 138 322 L148 350 C120 360 80 360 52 350 Z"/>
      <path class="brake" d="M40 362 C44 374 50 380 60 383 L62 375 C54 372 48 366 45 356 Z M160 362 C156 374 150 380 140 383 L138 375 C146 372 152 366 155 356 Z"/>
      ${door("door_front_left", 150, "")}${door("door_rear_left", 236, "")}${door("door_front_right", 150, mirror)}${door("door_rear_right", 236, mirror)}
    </svg>`;
  }

  const STYLE = `
    :host { display: block; --accent: var(--mysubaru-accent, #1d45cf); --soft: #e8edfc; --warn: #a84300; --warn-soft: #fdebdd;
      --track: #e6e8ec; --paint: #c9d6ea; --shade: #a9bbd6; --glass: #33415a; --edge: #7f93b3; --tire: #2a2f38; --open: #e8590c; }
    :host([dark]) { --accent: var(--mysubaru-accent, #8fb0ff); --soft: #27304a; --warn: #ffb27a; --warn-soft: #43291a;
      --track: #3a3d44; --paint: #6f86ab; --shade: #52678a; --glass: #182236; --edge: #9db2d4; --tire: #0a0b0d; --open: #ff8a3d; }
    * { box-sizing: border-box; }
    ha-card { height: 100%; color: var(--primary-text-color); font-size: 15px; line-height: 20px; }
    button { font: inherit; color: inherit; border: 0; background: none; padding: 0; margin: 0; text-align: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
    button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    button:disabled { cursor: default; opacity: .55; }
    button[aria-busy=true] { opacity: 1; }
    button[aria-busy=true] ha-icon { animation: pulse 1s ease-in-out infinite alternate; }
    @keyframes pulse { to { opacity: .25; } }
    @media (prefers-reduced-motion: reduce) { button[aria-busy=true] ha-icon { animation: none; } }
    .sub { font-size: 14px; color: var(--secondary-text-color); }
    .warn { color: var(--warn); }
    .message { padding: 20px; }

    .car { padding: 20px; display: flex; flex-direction: column; gap: 18px; }
    .head { display: flex; justify-content: space-between; gap: 12px; }
    .head > div { min-width: 0; overflow-wrap: anywhere; }
    .title { font-size: 20px; line-height: 26px; font-weight: 500; }
    .round { width: 44px; height: 44px; margin: -6px -10px 0 0; flex: none; border-radius: 22px; display: grid; place-items: center; color: var(--secondary-text-color); }
    .status { display: flex; gap: 12px; align-items: center; width: 100%; background: var(--soft); border-radius: 12px; padding: 12px 14px; }
    .status ha-icon, .status b { color: var(--accent); }
    .status b { display: block; font-weight: 500; }
    .status span { font-size: 14px; }
    .status.warn { background: var(--warn-soft); color: inherit; }
    .status.warn ha-icon, .status.warn b { color: var(--warn); }
    .view { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 192px) minmax(0, 1fr); }
    .view svg { width: 100%; height: 312px; display: block; overflow: visible; }
    .side { display: flex; flex-direction: column; justify-content: space-between; align-items: flex-start; padding: 48px 0 40px; }
    .side:last-child { align-items: flex-end; text-align: right; }
    .side b { font-size: 20px; line-height: 24px; font-weight: 500; }
    .side small { display: block; font-size: 13px; line-height: 18px; white-space: nowrap; color: var(--secondary-text-color); }
    ::slotted([slot=map]) { display: block; }
    .side .warn small { color: inherit; }
    .level { display: grid; gap: 8px; width: 100%; }
    .level div { display: flex; justify-content: space-between; gap: 12px; }
    .level div span { display: flex; align-items: center; gap: 6px; }
    .level ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); }
    .level b { font-weight: 500; }
    .bar { height: 8px; border-radius: 4px; background: var(--track); overflow: hidden; }
    .bar i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
    .actions { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
    .action { min-height: 68px; padding: 10px 2px; border-radius: 12px; background: var(--soft); color: var(--accent); font-weight: 500; font-size: 14px; line-height: 18px;
      display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; text-align: center; }
    .armed { background: var(--accent); color: var(--card-background-color, #fff); }
    ha-card { container-type: inline-size; }
    .activity { display: flex; align-items: center; gap: 12px; border-radius: 12px; padding: 10px 10px 10px 14px; background: var(--accent); color: var(--card-background-color, #fff); }
    .activity > span { flex: 1; min-width: 0; font-size: 14px; line-height: 18px; }
    .activity b { display: block; font-size: 16px; line-height: 20px; font-weight: 500; }
    .activity button { flex: none; min-width: 96px; min-height: 48px; padding: 0 16px; border-radius: 10px; font-size: 16px; font-weight: 500; display: flex; align-items: center; justify-content: center; gap: 6px;
      background: var(--card-background-color, #fff); color: var(--accent); }
    .compact + .activity { margin: 0 14px 14px; }
    .activity + .panel { margin: 0 14px 14px; }
    .panel { border-radius: 12px; background: var(--soft); padding: 14px; display: grid; gap: 10px; }
    .panel .head { align-items: center; font-weight: 500; font-size: 16px; }
    .panel .round { margin: -10px -10px -10px 0; }
    .choices { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
    .choice { min-height: 48px; padding: 6px 12px; border-radius: 10px; border: 2px solid transparent; background: var(--card-background-color, #fff); overflow-wrap: anywhere; }
    .choice small { display: block; font-size: 13px; line-height: 16px; color: var(--secondary-text-color); }
    .choice[aria-pressed=true] { border-color: var(--accent); color: var(--accent); font-weight: 500; }
    .run { display: flex; gap: 8px; margin-top: 4px; }
    .run button { flex: 1; min-height: 48px; padding: 6px 10px; border-radius: 10px; font-weight: 500; display: flex; align-items: center; justify-content: center; gap: 8px; text-align: center; color: var(--accent); background: var(--card-background-color, #fff); }
    .run .go { flex: 2; background: var(--accent); color: var(--card-background-color, #fff); }
    .compact + .panel { margin: 0 14px 14px; }
    .compact:not(:last-child) { height: auto; }
    @container (max-width: 419px) {
      .actions { grid-auto-flow: row; grid-template-columns: repeat(6, minmax(0, 1fr)); }
      .action { grid-column: span 2; }
      .action[data-focus=lock], .action[data-focus=unlock] { grid-column: span 3; }
      .compact .badge { display: none; }
    }

    .compact { padding: 14px; display: flex; align-items: center; gap: 12px; height: 100%; }
    .compact .main { flex: 1; min-width: 0; display: flex; align-items: center; gap: 12px; }
    .badge { width: 44px; height: 44px; flex: none; border-radius: 22px; display: grid; place-items: center; background: var(--soft); color: var(--accent); }
    .badge.warn { background: var(--warn-soft); color: var(--warn); }
    .compact b { display: block; font-size: 16px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .compact .sub { display: block; }
    .compact .sub.warn { color: var(--warn); }
    .square { width: 48px; height: 48px; flex: none; border-radius: 12px; display: grid; place-items: center; background: var(--soft); color: var(--accent); }
    .square.armed { background: var(--accent); color: var(--card-background-color, #fff); }

    .paint { fill: var(--paint); stop-color: var(--paint); } .shade { fill: var(--shade); stop-color: var(--shade); }
    .edge { stroke: var(--edge); stroke-width: 1.5; } .glass { fill: var(--glass); } .tire { fill: var(--tire); }
    .pillar { stroke: var(--paint); stroke-width: 5; } .rail { stroke: var(--tire); stroke-width: 4; stroke-linecap: round; }
    .lamp { fill: #fff8dc; } .brake { fill: #d92d20; } .open { fill: var(--open); }
  `;

  class MySubaruCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
      this._card = this.shadowRoot.querySelector("ha-card");
      this._card.addEventListener("click", (event) => {
        const target = event.target.closest("button");
        if (!target || target.disabled) return;
        if (target.dataset.info) this._moreInfo(target.dataset.info);
        else if (target.dataset.action) this._act(target.dataset.action);
        else if (target.dataset.choice) this._choose(target.dataset.choice, target.dataset.value);
        else if (target.dataset.run) this._run(target.dataset.run);
        else if (target.dataset.stop) this._stop(target.dataset.stop);
        else if (target.dataset.close) this._togglePanel(this._panel);
      });
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "device_id", selector: { device: { integration: PLATFORM } } },
          { name: "name", selector: { text: {} } },
        ],
        computeLabel: ({ name }) => ({ device_id: "Car", name: "Name (optional)" })[name],
      };
    }

    static getStubConfig(hass) {
      const device = Object.values(hass?.entities || {}).find((e) => e.platform === PLATFORM)?.device_id;
      return device ? { device_id: device } : {};
    }

    setConfig(config) {
      this._config = config || {};
      this._registry = undefined;
      this._panel = undefined;
      this._closeMap();
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      if (this._map) this._map.hass = hass;
      this._render();
    }

    connectedCallback() {
      this._timer = setInterval(() => this._render(), REFRESH_MS); // "5 min ago"
      this._render();
    }

    disconnectedCallback() {
      clearInterval(this._timer);
      clearTimeout(this._armedTimer);
      this._armed = undefined;
      this._panel = undefined;
    }

    _findEntities() {
      const { entities } = this._hass;
      if (this._registry === entities) return;
      this._registry = entities;
      const own = Object.values(entities || {}).filter((entity) => entity.platform === PLATFORM);
      this._device = this._config.device_id || own.find((entity) => entity.device_id)?.device_id;
      this._ids = {};
      for (const entity of own) {
        if (entity.device_id !== this._device || !entity.translation_key) continue;
        this._ids[`${entity.entity_id.split(".")[0]}.${entity.translation_key}`] = entity.entity_id;
      }
    }

    _render() {
      if (!this._hass || !this._config) return;
      this._findEntities();
      this.toggleAttribute("dark", Boolean(this._hass.themes?.darkMode));
      let html;
      if (!this._ids["lock.lock"]) {
        html = `<div class="message">${
          this._config.device_id
            ? "This car wasn't found. Choose it again in the settings of this card."
            : "No car found. Set up the MySubaru integration first."
        }</div>`;
      } else {
        html = this._content(readCar(this._hass, this._ids));
      }
      if (html === this._html) return;
      this._html = html;
      const focused = this.shadowRoot.activeElement?.dataset.focus;
      this._card.innerHTML = html;
      if (focused) this._card.querySelector(`[data-focus="${focused}"]`)?.focus();
    }

    get _name() {
      const device = this._hass.devices?.[this._device];
      return this._config.name || device?.name_by_user || device?.name || "My Subaru";
    }

    _has(action) {
      return this._ids[ACTIONS[action].entity] in this._hass.states;
    }

    _button(action, car, { label = true, style = "action" } = {}) {
      if (!this._has(action)) return "";
      const { icon: name, label: text, busy, local } = ACTIONS[action];
      const pending = this._pending === action;
      const armed = this._armed === action;
      const back = action === "locate" && this._map;
      const shown = pending ? this._busy || busy : armed ? "Tap again" : back ? "Show car" : text;
      const disabled = !car.connected || (local ? !car.place : this._pending);
      // Buttons that take each other's place keep the focus.
      const slot = action === "stop" ? "start" : action;
      return `<button type="button" class="${style}${armed ? " armed" : ""}" data-action="${action}" data-focus="${slot}"
        ${disabled ? "disabled" : ""} ${pending ? 'aria-busy="true"' : ""}
        ${label ? "" : `aria-label="${armed ? `Tap again: ${text}` : shown}" title="${armed ? `Tap again: ${text}` : shown}"`}>${icon(back ? "mdi:car" : name)}${
          label ? `<span>${shown}</span>` : ""
        }</button>`;
    }

    /** Always both, as the car may have been locked or unlocked with the key since it reported. */
    _lockButtons(car, options) {
      return this._button("lock", car, options) + this._button("unlock", car, options);
    }

    _activityContent(car) {
      const now = car.connected && findActivity(car);
      if (!now) return "";
      const stopping = this._pending === "stop";
      const button =
        this._ids[now.stop] in this._hass.states
          ? `<button type="button" data-stop="${now.stop}" data-focus="stop-activity" ${stopping ? 'disabled aria-busy="true"' : ""}>${icon(
              "mdi:stop-circle-outline"
            )}${stopping ? "Stopping" : now.label}</button>`
          : "";
      return `<div class="activity" role="status">${icon(now.icon)}<span><b>${now.title}</b>${now.text}</span>${button}</div>`;
    }

    /** Works at any time, also while the car hasn't confirmed the start yet. */
    _stop(key) {
      if (this._pending === "stop") return;
      return this._send("stop", ["button", "press", { entity_id: this._ids[key] }]);
    }

    /** The choices for a remote start or a signal, in place of the buttons. */
    _panelContent(car) {
      if (!this._panel || !car.connected) return "";
      const start = this._panel === "start";
      const choices = (name, title, options, chosen) =>
        options.length
          ? `<div class="sub">${title}</div><div class="choices" role="group" aria-label="${title}">${options
              .map(
                ([value, label, note]) =>
                  `<button type="button" class="choice" data-choice="${name}" data-value="${esc(value)}" data-focus="${name}-${esc(value)}"
                    aria-pressed="${String(value) === String(chosen)}">${esc(label)}${note ? `<small>${esc(note)}</small>` : ""}</button>`
              )
              .join("")}</div>`
          : "";
      let title, body, run;
      if (start) {
        const { preset, minutes } = this._startChoice(car);
        const presets = car.presets.map((option) => {
          const [, name, kind] = option.match(/^(.*) \(([^()]*)\)$/) || [undefined, option];
          return [option, name, kind];
        });
        const times = [...new Set([...RUN_MINUTES, minutes])].sort((a, b) => a - b);
        title = "Start the engine";
        body =
          choices("preset", "Climate", presets, preset) +
          choices("minutes", "Run for", times.map((time) => [time, `${time} min`]), minutes);
        run = `<button type="button" class="go" data-run="start" data-focus="go">${icon("mdi:fan")}Start for ${minutes} min</button>`;
      } else {
        const signals = Object.entries(SIGNALS).filter(([, { start: key }]) => this._ids[key] in this._hass.states);
        const signal = this._choice.signal || "lights";
        title = "Find the car";
        body = choices("signal", "Signal", signals.map(([key, { label }]) => [key, label]), signal);
        run = `<button type="button" data-run="stop" data-focus="stop-signal">Stop</button>
          <button type="button" class="go" data-run="signal" data-focus="go">${icon(signal === "horn" ? "mdi:bullhorn" : "mdi:car-light-high")}${
            signal === "horn" ? "Sound the horn" : "Flash the lights"
          }</button>`;
      }
      return `<div class="panel" role="group" aria-label="${title}"><div class="head">${title}
        <button type="button" class="round" data-close="1" data-focus="close" aria-label="Close" title="Close">${icon("mdi:close")}</button></div>
        ${body}<div class="run">${run}</div></div>`;
    }

    /** What was chosen, or else the selected preset and its time. */
    _startChoice(car) {
      const chosen = this._choice.preset;
      const preset = car.presets.includes(chosen) ? chosen : car.preset;
      return { preset, minutes: Number(this._choice.minutes || car.presetMinutes[preset] || 10) };
    }

    _togglePanel(panel) {
      const open = this._panel !== panel;
      this._panel = open ? panel : undefined;
      this._choice = {};
      this._render();
      const focus = open ? '.choice[aria-pressed="true"]' : `[data-action="${panel}"]`;
      this._card.querySelector(focus)?.focus({ preventScroll: true });
    }

    _choose(name, value) {
      this._choice[name] = value;
      this._render();
    }

    _run(what) {
      if (this._pending) return;
      const panel = this._panel;
      const signal = SIGNALS[this._choice.signal || "lights"];
      let call;
      if (what === "start") {
        const car = readCar(this._hass, this._ids);
        const { preset, minutes } = this._startChoice(car);
        call = [PLATFORM, "remote_start", { vin: car.vin, run_time: minutes, ...(preset ? { climate_profile: preset } : {}) }];
      } else {
        call = ["button", "press", { entity_id: this._ids[what === "stop" ? signal.stop : signal.start] }];
      }
      this._togglePanel(panel);
      return this._send(panel, call, what === "stop" ? "Stopping" : undefined);
    }

    _info(key) {
      return `type="button" data-info="${esc(this._ids[key] || "")}" data-focus="${key}"`;
    }

    _moreInfo(entityId) {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true })
      );
    }

    /** Shows Home Assistant's own map card in place of the car. */
    async _toggleMap(entityId) {
      if (this._map) {
        this._closeMap();
        return this._render();
      }
      if (!window.loadCardHelpers) return this._moreInfo(entityId);
      const helpers = await window.loadCardHelpers();
      if (this._map) return; // tapped twice
      this._map = helpers.createCardElement({ type: "map", entities: [entityId], aspect_ratio: "1:1", default_zoom: 15 });
      this._map.slot = "map"; // stays in place while the card is redrawn
      this._map.hass = this._hass;
      this.append(this._map);
      this._render();
    }

    _closeMap() {
      this._map?.remove();
      this._map = undefined;
    }

    async _act(action) {
      const { entity, service, confirm, panel } = ACTIONS[action];
      const entityId = this._ids[entity];
      if (action === "locate") return this._toggleMap(entityId);
      if (this._pending) return;
      clearTimeout(this._armedTimer);
      if (confirm && this._armed !== action) {
        this._armed = action;
        this._armedTimer = setTimeout(() => {
          this._armed = undefined;
          this._render();
        }, ARMED_MS);
        return this._render();
      }
      this._armed = undefined;
      if (panel) return this._togglePanel(action);
      return this._send(action, [entity.split(".")[0], service, { entity_id: entityId }]);
    }

    async _send(action, call, busy) {
      const sent = (this._sent = {}); // a stop can overtake the command that it stops
      this._pending = action;
      this._busy = busy;
      this._render();
      try {
        // Takes until the car has confirmed it, which can be a minute.
        await this._hass.callService(...call);
      } catch {
        // Home Assistant shows the reason.
      } finally {
        if (this._sent === sent) this._pending = undefined;
        this._render();
      }
    }
  }

  class MySubaruCarCard extends MySubaruCard {
    getCardSize() {
      return 11;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 9, rows: "auto" };
    }

    _tire(car, key) {
      const tire = car.tires[key];
      if (!tire) return "<div></div>";
      return `<button class="${tire.low || tire.high ? "warn" : ""}" ${this._info("sensor.tires_status").replace(/data-focus="[^"]*"/, `data-focus="${key}"`)}>
        <b>${tire.psi}</b> psi<small>${TIRES[key]}</small>${tire.low || tire.high ? `<small>Too ${tire.low ? "low" : "high"}</small>` : ""}</button>`;
    }

    _level(name, symbol, level, range) {
      if (!level) return "";
      const percent = Math.min(100, Math.max(0, level.value));
      const left = range ? `<b>${range.value.toLocaleString("en-US")} ${esc(range.unit)} left</b>` : "";
      return `<button class="level" ${this._info(level.key)}><div><span>${icon(symbol)}${name} ${percent}%</span>${left}</div>
        <div class="bar"><i style="width: ${percent}%"></i></div></button>`;
    }

    _content(car) {
      const now = summarize(car);
      const reported = car.reported ? `car reported ${duration(Date.now() - car.reported)} ago` : "";
      const where = sentence([car.place, reported].filter(Boolean).join(", "));
      return `<div class="car">
        <div class="head"><div><div class="title">${esc(this._name)}</div><div class="sub">${esc(where)}</div></div>
          ${this._button("refresh", car, { label: false, style: "round" })}</div>
        <button class="status ${now.tone}" aria-live="polite" ${this._info("lock.lock")}>${icon(now.icon)}<span><b>${esc(now.title)}</b>${esc(now.text)}</span></button>
        ${this._activityContent(car)}
        ${
          car.connected
            ? `${
                this._map
                  ? '<slot name="map"></slot>'
                  : `<div class="view">
          <div class="side">${this._tire(car, "tire_front_left")}${this._tire(car, "tire_rear_left")}</div>
          ${drawCar(car)}
          <div class="side">${this._tire(car, "tire_front_right")}${this._tire(car, "tire_rear_right")}</div></div>`
              }
        ${this._level("Battery", "mdi:battery", car.battery, car.evRange)}
        ${this._level("Fuel", "mdi:gas-station", car.fuel, car.range)}`
            : ""
        }
        ${this._panelContent(car) || `<div class="actions">${this._lockButtons(car)}${this._button(car.runningMs ? "stop" : "start", car)}${this._button("locate", car)}${this._button("lights", car)}</div>`}
      </div>`;
    }
  }

  class MySubaruCompactCard extends MySubaruCard {
    getCardSize() {
      return 2;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 9, rows: "auto" };
    }

    _content(car) {
      const now = summarize(car);
      const busy = this._pending || this._armed;
      let text = now.title;
      if (now.fine) {
        text = `Locked${car.place ? ` ${car.place}` : ""}`;
        const level = car.battery || car.fuel;
        if (level) text += `, ${level.value}% ${car.battery ? "battery" : "fuel"}`;
      }
      if (busy) {
        text = this._pending
          ? `${this._busy || ACTIONS[busy].busy}, waiting for the car`
          : `Tap again to ${ACTIONS[busy].label.toLowerCase()}`;
      }
      const tone = busy ? "ok" : now.tone;
      return `<div class="compact">
        <button class="main" ${this._info("lock.lock")}><span class="badge ${tone}">${icon(now.fine ? "mdi:car" : now.icon)}</span>
          <span style="min-width: 0"><b>${esc(this._name)}</b><span class="sub ${tone}" aria-live="polite">${esc(text)}</span></span></button>
        ${this._lockButtons(car, { label: false, style: "square" })}
        ${car.runningMs ? "" : this._button("start", car, { label: false, style: "square" })}</div>${this._activityContent(car)}${this._panelContent(car)}`;
    }
  }

  const CARDS = [
    ["mysubaru-car-card", MySubaruCarCard, "MySubaru car", "Your car from above, with doors, locks, tires, fuel and remote control"],
    ["mysubaru-compact-card", MySubaruCompactCard, "MySubaru compact", "The state of your car in one row, with buttons for the locks and remote start"],
  ];
  window.customCards = window.customCards || [];
  for (const [type, card, name, description] of CARDS) {
    if (customElements.get(type)) continue;
    customElements.define(type, card);
    window.customCards.push({
      type,
      name,
      description,
      preview: true,
      documentationURL: "https://github.com/alex-savin/hassio-integration-mysubaru#dashboard-cards",
    });
  }
}
