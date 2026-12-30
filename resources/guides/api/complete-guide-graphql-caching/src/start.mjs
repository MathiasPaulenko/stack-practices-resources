import { createLabServer, createNodeRedisClient } from './server.mjs';

const port = Number(process.env.PORT ?? 4000);
const cacheMode = process.env.CACHE_MODE ?? 'dataloader';
const redisUrl = process.env.REDIS_URL;

const redisClient = redisUrl ? await createNodeRedisClient(redisUrl) : undefined;
const lab = await createLabServer({ port, cacheMode, redisClient });

console.log(`graphql-cache-lab ready at ${lab.url} cacheMode=${cacheMode}`);
