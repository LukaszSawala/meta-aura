// The dashboard's single connection to the hub. Reconnects automatically.

const handlers = { json: [], binary: [], open: [], close: [] };
let socket = null;

export function on(event, handler) {
  handlers[event].push(handler);
}

export function send(message) {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

export function connect() {
  socket = new WebSocket(`ws://${location.host}/ui`);
  socket.binaryType = "arraybuffer";
  socket.onopen = () => handlers.open.forEach((h) => h());
  socket.onclose = () => {
    handlers.close.forEach((h) => h());
    setTimeout(connect, 1500);
  };
  socket.onmessage = (event) => {
    if (typeof event.data === "string") {
      const message = JSON.parse(event.data);
      handlers.json.forEach((h) => h(message));
    } else {
      handlers.binary.forEach((h) => h(event.data));
    }
  };
}
