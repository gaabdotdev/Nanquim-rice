// Consulta status, rede, música, estado e jobs pela API local.
// Uso: node --experimental-strip-types shared/sdk/examples/typescript/status.ts
// Modo simulado: RICE_MOCK=1 node --experimental-strip-types shared/sdk/examples/typescript/status.ts
import { RiceClient, RiceError } from "../../typescript/src/client.ts";

const client = new RiceClient({ mock: process.env.RICE_MOCK === "1" });
try {
  await client.connect();
  const info = await client.hello();
  const network = await client.networkStatus();
  const media = await client.mediaStatus();
  const system = await client.systemStatus();
  const snapshot = await client.state("network");
  const jobs = await client.jobs(undefined, 5);
  console.log(JSON.stringify({
    mode: info.mode,
    backend_version: info.backend_version,
    system: system.data,
    network: network.data,
    media: media.data,
    state_network: {
      source: snapshot.source,
      timestamp: snapshot.timestamp,
      available: snapshot.available,
      age_seconds: snapshot.age_seconds,
      stale: snapshot.stale,
      mode: snapshot.mode,
    },
    jobs: jobs.map((job) => ({ id: job.id, type: job.type, state: job.state })),
  }, null, 2));
} catch (error) {
  if (error instanceof RiceError) {
    console.log(JSON.stringify({ error: error.code, message: error.message }));
    process.exitCode = 3;
  } else {
    throw error;
  }
} finally {
  client.disconnect();
}
