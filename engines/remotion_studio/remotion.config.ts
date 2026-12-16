import { Config } from "@remotion/cli/config";

// 8GB RAM + 12-core optimal default: 3 workers prevents memory swapping while avoiding 1-core bottleneck
Config.setConcurrency(1);
Config.setCodec("h264");
Config.setPixelFormat("yuv420p");
Config.setCrf(22);
Config.setOverwriteOutput(true);
// Windows WebGL safety for @remotion/three & Cobe 3D Globe (avoids blank canvas in headless Chrome)
Config.setChromiumOpenGlRenderer("angle");
Config.setChromiumFlags({
  "ignore-gpu-blocklist": true,
  "enable-webgl": true,
});
Config.setDelayRenderTimeoutInMilliseconds(120000);
