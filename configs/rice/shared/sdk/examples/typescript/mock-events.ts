// Consumidor de teste do modo simulado: assina eventos, emite um evento simulado e lê o estado.
// Uso: node --experimental-strip-types shared/sdk/examples/typescript/mock-events.ts
import { RiceClient, RiceError, type RiceEvent } from "../../typescript/src/client.ts";

const subscriber = new RiceClient({ mock: true });
const emitter = new RiceClient({ mock: true });
try {
  await subscriber.connect();
  await emitter.connect();
  const received: RiceEvent[] = [];
  const done = new Promise<void>((resolve) => {
    subscriber.onEvent((event) => {
      received.push(event);
      if (event.name === "media.track.changed") resolve();
    }, (gap) => console.error(JSON.stringify({ gap })));
  });
  await subscriber.subscribe(["media."]);
  await emitter.mockEmit("media.track.changed");
  await Promise.race([done, new Promise((_, reject) => setTimeout(() => reject(new Error("evento não recebido")), 5000))]);
  const media = await subscriber.state("media", { refresh: true });
  console.log(JSON.stringify({
    received: received.map((event) => ({ sequence: event.sequence, name: event.name, source: event.source, schema_version: event.schema_version })),
    media_state: { mode: media.mode, available: media.available, stale: media.stale, track: (media.data as any)?.track ?? null },
  }, null, 2));
} catch (error) {
  if (error instanceof RiceError) console.log(JSON.stringify({ error: error.code, message: error.message }));
  else console.log(JSON.stringify({ error: String(error) }));
  process.exitCode = 1;
} finally {
  subscriber.disconnect();
  emitter.disconnect();
}
