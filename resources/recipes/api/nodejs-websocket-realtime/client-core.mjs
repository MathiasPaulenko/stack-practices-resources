import { io } from "socket.io-client";

const url = process.env.SERVER_URL || "http://localhost:3000";
const room = process.env.ROOM || "demo";
const client = process.env.CLIENT || `client-${process.pid}`;

const socket = io(url, {
  auth: { client },
  forceNew: true,
  reconnection: true,
  reconnectionDelay: 200,
  reconnectionDelayMax: 1000
});

socket.on("connect", () => {
  console.log(`connected id=${socket.id} recovered=${socket.recovered === true}`);
});

socket.on("server-info", (info) => {
  console.log(`server node=${info.node} recovered=${info.recovered} client=${info.client}`);
});

socket.on("room-message", (message) => {
  console.log(`room-message id=${message.id} from=${message.from} node=${message.node} text=${message.text}`);
});

socket.on("disconnect", (reason) => {
  console.log(`disconnected reason=${reason}`);
});

socket.on("connect_error", (error) => {
  console.error(`connect_error ${error.message}`);
});

try {
  const joined = await socket.emitWithAck("join-room", { room });
  console.log(`join-room ok=${joined.ok} room=${joined.room}`);

  if (process.env.SEND_MESSAGE !== "false") {
    const response = await socket.emitWithAck("room-message", {
      room,
      text: process.env.MESSAGE || `hello from ${client}`,
      messageId: `hello-${client}-${Date.now()}`
    });
    console.log(`room-message ack ok=${response.ok}`);
  }
} catch (error) {
  console.error(`client failed: ${error.message}`);
  process.exitCode = 1;
}
