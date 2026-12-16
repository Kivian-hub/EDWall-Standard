import {startPortal} from './server.mjs';
import {installLocalSockets} from './local-sockets.mjs';
import {resolve} from 'node:path';

installLocalSockets();
const portal=await startPortal({port:0,dbPath:resolve('tags.sqlite')});
if (portal.lanUrl || new URL(portal.url).hostname!=='127.0.0.1') {
  await portal.close();
  throw new Error('Local lab only');
}
console.log(portal.url);
process.stdin.once('data',async()=>{
  await portal.close();
  process.stdin.unref();
});
