// Everything the dashboard knows, keyed by phone id. Views read; main.js writes.

export const state = {
  phones: [], // summaries from the hub ({id, name, stats, status_age_s, recording})
  selected: null, // phone id this tab watches
  status: {}, // phone id -> latest status event
  history: {}, // phone id -> battery points
  settings: {}, // hub settings: preview_fps, bindings {gesture: action}
  gestures: [], // [{group, items: [{key, label, basic, seen}]}] from the hub's catalog
  actions: [], // what a gesture can be bound to
  names: {}, // phone id -> last known name, to label a phone while it is offline
  photos: 0,
};

export const selectedStatus = () => state.status[state.selected] ?? {};
export const selectedPhone = () => state.phones.find((p) => p.id === state.selected);
